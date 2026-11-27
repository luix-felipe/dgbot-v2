"""Finite isolated Sprint 9 acceptance. Commands target Gazebo only, never real I/O."""
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[4]/'scripts'))
from timing_capture import start_capture, note_capture_state, summarize_capture

from ament_index_python.packages import get_package_share_directory
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import PoseWithCovarianceStamped, TwistStamped
from geometry_msgs.msg import TransformStamped
from lifecycle_msgs.srv import GetState
from nav2_msgs.action import NavigateToPose
from nav2_msgs.srv import ManageLifecycleNodes
from nav_msgs.msg import OccupancyGrid, Odometry
import numpy as np
import pytest
import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile, qos_profile_sensor_data
from rclpy.time import Time
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String
from std_srvs.srv import SetBool, Trigger
from tf2_ros import Buffer, TransformException, TransformListener
from tf2_msgs.msg import TFMessage
import yaml


def yaw(q):
    return math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))


def wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


class Probe(Node):
    def __init__(self):
        super().__init__('sprint9_probe', parameter_overrides=[Parameter('use_sim_time', value=True)])
        self.ready = False
        self.system_ready = False
        self.safety_history = []
        self.clock_gaps = []
        self.clock_last = None
        self.system_history = []
        self.truth = self.raw_scan = self.pose = self.command = self.grid = self.local = None
        self.relay = True
        self.status = []
        self.nonzero = self.lateral = 0
        self.intentions = {}
        self.buffer = Buffer(node=self)
        self.listener = TransformListener(self.buffer, self)
        self.scan_out = self.create_publisher(LaserScan, '/scan/navigation', 10)
        self.create_subscription(LaserScan, '/scan/slam', self.on_scan, qos_profile_sensor_data)
        self.create_subscription(Odometry, '/ground_truth/odom', self.on_truth, 10)
        self.create_subscription(TwistStamped, '/cmd_vel/safe', self.on_command, 10)
        for topic in ('/cmd_vel/nav_raw', '/cmd_vel/nav_smoothed',
                      '/cmd_vel/nav_candidate', '/cmd_vel/nav'):
            self.create_subscription(TwistStamped, topic,
                                     lambda msg, name=topic: self.intentions.update({name: msg}), 10)
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)
        self.create_subscription(Bool, '/navigation/ready', self.on_ready, latched)
        self.create_subscription(Bool, '/system/ready',
                                 lambda msg: setattr(self, 'system_ready', msg.data), latched)
        self.create_subscription(DiagnosticArray, '/safety/status', self.on_safety, 10)
        self.create_subscription(DiagnosticArray, '/system/diagnostics', self.on_system, latched)
        self.create_subscription(Clock, '/clock', self.on_clock, qos_profile_sensor_data)
        self.create_subscription(String, '/navigation/mission_status', self.on_status, latched)
        self.create_subscription(PoseWithCovarianceStamped, '/amcl_pose', self.on_pose, latched)
        self.create_subscription(OccupancyGrid, '/map', self.on_map, latched)
        self.create_subscription(OccupancyGrid, '/local_costmap/costmap', self.on_local, latched)
        self.enable = self.create_client(SetBool, '/navigation/set_enabled')
        self.shutdown_system = self.create_client(Trigger, '/system/shutdown')
        self.shutdown_navigation = self.create_client(
            ManageLifecycleNodes, '/lifecycle_manager_navigation/manage_nodes')
        self.arm_system = self.create_client(Trigger, '/system/arm')
        self.action = ActionClient(self, NavigateToPose, '/navigate_to_pose')

    def on_scan(self, msg):
        for i, distance in enumerate(msg.ranges):
            if not math.isfinite(distance):
                continue
            angle = msg.angle_min+i*msg.angle_increment
            x, y = 0.270+distance*math.cos(angle), distance*math.sin(angle)
            assert not (-0.35 < x < 0.35 and -0.35 < y < 0.35), 'Unmasked robot self-return'
        self.raw_scan = msg
        if self.relay:
            self.scan_out.publish(msg)

    def on_truth(self, msg):
        self.truth = msg

    def on_command(self, msg):
        assert msg.header.frame_id == 'base_footprint'
        assert math.hypot(msg.twist.linear.x, msg.twist.linear.y) <= 0.211
        assert abs(msg.twist.angular.z) <= 0.511
        self.command = msg
        if math.hypot(msg.twist.linear.x, msg.twist.linear.y) > 0.01:
            self.nonzero += 1
        if abs(msg.twist.linear.y) > 0.02:
            self.lateral += 1

    def on_ready(self, msg):
        self.ready = msg.data

    def on_safety(self, message):
        for status in message.status:
            values = {entry.key: entry.value for entry in status.values}
            level = int.from_bytes(status.level, 'little') if isinstance(status.level, bytes) else int(status.level)
            entry = dict(reason=status.message, level=level,
                         enabled=values.get('enabled'), clock_stalled=values.get('clock_stalled'))
            if not self.safety_history or self.safety_history[-1] != entry:
                self.safety_history.append(entry)

    def on_system(self, message):
        for status in message.status:
            if not self.system_history or self.system_history[-1] != status.message:
                self.system_history.append(status.message)

    def on_clock(self, message):
        received = time.monotonic()
        stamp = message.clock.sec + message.clock.nanosec*1e-9
        if self.clock_last is not None:
            elapsed = received-self.clock_last[0]
            if elapsed > 0.20:
                self.clock_gaps.append(dict(wall_s=elapsed, sim_s=stamp-self.clock_last[1],
                                            system_ready=self.system_ready))
        self.clock_last = received, stamp

    def on_pose(self, msg):
        self.pose = msg

    def on_map(self, msg):
        self.grid = msg

    def on_local(self, msg):
        self.local = msg

    def transform(self):
        try:
            return self.buffer.lookup_transform('map', 'base_footprint', Time())
        except TransformException:
            return None

    def on_status(self, msg):
        tf = self.transform()
        gt = self.truth.pose.pose if self.truth else None
        record = dict(status=msg.data, sim_time=self.get_clock().now().nanoseconds*1e-9)
        if tf:
            record['map'] = [tf.transform.translation.x, tf.transform.translation.y, yaw(tf.transform.rotation)]
        if gt:
            record['world'] = [gt.position.x, gt.position.y, yaw(gt.orientation)]
        self.status.append(record)
        print(msg.data, flush=True)

    def wait(self, predicate, timeout=30):
        deadline = time.monotonic() + timeout
        next_debug = time.monotonic() + 10
        while time.monotonic() < deadline:
            rclpy.spin_once(self, timeout_sec=0.02)
            if predicate():
                return
            if time.monotonic() > next_debug:
                print(f'Waiting: ready={self.ready}, truth={self.truth is not None}, '
                      f'map={self.grid is not None}, local={self.local is not None}, '
                      f'pose_cov={None if self.pose is None else [self.pose.pose.covariance[i] for i in (0,7,35)]}, '
                      f'TF={self.transform() is not None}', flush=True)
                print({name: (msg.header.frame_id, msg.twist.linear.x, msg.twist.linear.y,
                              self.get_clock().now().nanoseconds*1e-9 -
                              msg.header.stamp.sec-msg.header.stamp.nanosec*1e-9)
                       for name, msg in self.intentions.items()}, flush=True)
                next_debug += 10
        raise AssertionError(f'Timeout: ready={self.ready}, pose={self.pose}, TF={self.transform()}')

    def stopped(self):
        if self.truth is None or self.command is None:
            return False
        t, c = self.truth.twist.twist, self.command.twist
        return (math.hypot(t.linear.x, t.linear.y) < 0.02 and abs(t.angular.z) < 0.02
                and math.hypot(c.linear.x, c.linear.y) < 1e-6 and abs(c.angular.z) < 1e-6)

    def set_enabled(self, value):
        req = SetBool.Request()
        req.data = value
        future = self.enable.call_async(req)
        self.wait(future.done)
        assert future.result().success

    def goal(self, x=-0.5, y=1.5):
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = 'map'
        goal.pose.header.stamp = self.get_clock().now().to_msg()
        goal.pose.pose.position.x, goal.pose.pose.position.y = float(x), float(y)
        goal.pose.pose.orientation.w = 1.0
        future = self.action.send_goal_async(goal)
        self.wait(future.done)
        handle = future.result()
        assert handle.accepted
        return handle


class Rig:
    counter = 0

    def __init__(self, path):
        self.path, self.processes, self.logs = path, [], []
        self.report = {'result': 'FAIL'}
        self.env = os.environ.copy()
        self.env.pop('ROS_LOCALHOST_ONLY', None)
        # Use a different domain per case: DDS disposal can outlive teardown.
        Rig.counter += 1
        self.env.update(ROS_DOMAIN_ID=str(30+(os.getpid()+17*Rig.counter)%150),
                        ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
                        GZ_PARTITION=f'dgbot_sprint9_{os.getpid()}_{path.name}',
                        ROS_LOG_DIR=str(path/'ros'), XDG_CACHE_HOME=str(path/'cache'))
        self.report['ros_domain_id'] = self.env['ROS_DOMAIN_ID']
        os.environ.pop('ROS_LOCALHOST_ONLY', None)
        os.environ.update(self.env)
        rclpy.init()
        self.probe = Probe()

    def start(self, label, command):
        log = (self.path/(label+'.log')).open('w')
        self.logs.append(log)
        proc = subprocess.Popen(command, env=self.env, stdout=log,
                                stderr=subprocess.STDOUT, start_new_session=True)
        self.processes.append(proc)
        return proc

    @staticmethod
    def stop(proc):
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                return
            try:
                proc.wait(timeout=5)
                # The launch parent may exit before all its own children.
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                return
            except subprocess.TimeoutExpired:
                pass

    def launch(self, payload=0.0):
        bringup = os.environ.get('DGBOT_USE_BRINGUP') == 'true'
        package, launch_file = ('dgbot_bringup', 'navigation.launch.py') if bringup else (
            'dgbot_navigation', 'navigation_sim.launch.py')
        self.sim = self.start('navigation', ['ros2', 'launch', package, launch_file,
                              'gui:=false', 'headless:=true', 'launch_rviz:=false',
                              'scan_topic:=/scan/navigation', f'payload_mass:={payload}'])
        self.probe.wait(lambda: self.probe.ready and self.probe.truth and self.probe.grid
                        and self.probe.local and self.probe.action.server_is_ready(), 90)
        assert self.sim.poll() is None
        if bringup:
            self.probe.wait(lambda: self.probe.system_ready, 30)
            self.report['entrypoint'] = 'dgbot_bringup/navigation.launch.py'
        names = ['map_server', 'amcl', 'controller_server', 'planner_server', 'behavior_server',
                 'bt_navigator', 'waypoint_follower', 'velocity_smoother', 'collision_monitor']
        for name in names:
            client = self.probe.create_client(GetState, f'/{name}/get_state')
            self.probe.wait(client.service_is_ready)
            future = client.call_async(GetState.Request())
            self.probe.wait(future.done)
            assert future.result().current_state.id == 3, f'{name} not ACTIVE'
            self.probe.destroy_client(client)
        publishers = self.probe.get_publishers_info_by_topic('/cmd_vel/safe')
        assert [p.node_name for p in publishers] == ['command_safety']
        self.report['lifecycle_active'] = names

    def close(self):
        note_capture_state(self)
        try:
            if rclpy.ok() and self.probe.enable.service_is_ready():
                self.probe.set_enabled(False)
            bringup = os.environ.get('DGBOT_USE_BRINGUP') == 'true'
            if bringup and \
                    hasattr(self, 'sim') and self.sim.poll() is None and \
                    self.probe.shutdown_system.service_is_ready():
                future = self.probe.shutdown_system.call_async(Trigger.Request())
                try:
                    self.probe.wait(future.done, 5)
                    self.probe.wait(lambda: self.sim.poll() is not None, 25)
                    self.report['coordinated_shutdown'] = self.sim.returncode == 0
                except AssertionError:
                    self.report['coordinated_shutdown'] = False
            elif not bringup and \
                    hasattr(self, 'sim') and self.sim.poll() is None and \
                    self.probe.shutdown_navigation.service_is_ready():
                # Transition Nav2 in its executor before signalling the launch process.
                # A process-wide SIGINT can otherwise race lifecycle cleanup against a
                # queued velocity callback in collision_monitor.
                request = ManageLifecycleNodes.Request()
                request.command = ManageLifecycleNodes.Request.SHUTDOWN
                future = self.probe.shutdown_navigation.call_async(request)
                try:
                    self.probe.wait(future.done, 15)
                    response = future.result()
                    self.report['nav2_lifecycle_shutdown'] = bool(
                        response is not None and response.success)
                except AssertionError:
                    self.report['nav2_lifecycle_shutdown'] = False
        except Exception as error:
            self.report['cleanup_error'] = str(error)
        finally:
            for proc in reversed(self.processes):
                self.stop(proc)
            summarize_capture(self)
            self.report['status'] = self.probe.status
            self.report['safety_history'] = self.probe.safety_history
            self.report['system_history'] = self.probe.system_history
            self.report['clock_gaps_over_200ms'] = self.probe.clock_gaps
            (self.path/'summary.json').write_text(json.dumps(self.report, indent=2)+'\n')
            self.probe.listener.unregister()
            self.probe.destroy_node()
            rclpy.try_shutdown()
            for log in self.logs:
                log.close()


@pytest.fixture
def rig(tmp_path, request):
    path = Path(os.environ.get('DGBOT_VALIDATION_DIR', str(tmp_path)))/request.node.name
    path.mkdir(parents=True, exist_ok=False)
    instance = Rig(path)
    try:
        end = time.monotonic()+1.5
        while time.monotonic() < end:
            rclpy.spin_once(instance.probe, timeout_sec=0.02)
        assert instance.probe.get_node_names() == ['sprint9_probe'], 'Refuse occupied DDS domain'
        start_capture(instance, scan='/scan/navigation')
        yield instance
    finally:
        instance.close()
        if os.environ.get('DGBOT_USE_BRINGUP') == 'true' and \
                instance.report['result'] == 'PASS' and hasattr(instance, 'sim'):
            assert instance.report.get('coordinated_shutdown'), 'Bringup did not finish its shutdown sequence'
        elif instance.report['result'] == 'PASS' and hasattr(instance, 'sim'):
            assert instance.report.get('nav2_lifecycle_shutdown'), \
                'Standalone Nav2 did not complete its lifecycle shutdown sequence'


@pytest.mark.parametrize('payload', [0.0, 20.0])
def test_aba_mission(rig, payload):
    rig.launch(payload)
    authority = rig.start('tf_authority', ['ros2', 'run', 'dgbot_localization', 'tf_authority_probe'])
    share = Path(get_package_share_directory('dgbot_navigation'))
    mission = rig.start('mission', ['ros2', 'run', 'dgbot_navigation', 'mission_runner',
                                  '--ros-args', '--params-file', str(share/'config/mission.yaml')])
    inhibited_since = [None]
    def mission_done():
        if mission.poll() is not None:
            return True
        terminal = any(entry['status'].startswith(('SUCCEEDED', 'FAILED')) for entry in rig.probe.status)
        if os.environ.get('DGBOT_USE_BRINGUP') == 'true' and not rig.probe.system_ready and not terminal:
            if inhibited_since[0] is None:
                inhibited_since[0] = time.monotonic()
            assert time.monotonic()-inhibited_since[0] < 2.0, \
                f'Bringup inhibited during mission: {rig.probe.safety_history[-10:]}'
        else:
            inhibited_since[0] = None
        return False
    rig.probe.wait(mission_done, 260)
    assert mission.returncode == 0
    reached = [entry for entry in rig.probe.status if entry['status'].startswith('REACHED')]
    assert len(reached) == 3
    params = yaml.safe_load((share/'config/mission.yaml').read_text())['mission_runner']['ros__parameters']
    errors = []
    for entry, x, y, theta in zip(reached, params['waypoint_x'], params['waypoint_y'], params['waypoint_yaw']):
        mx, my, ma = entry['map']
        wx, wy, wa = entry['world']
        metric = dict(map_position_error=math.hypot(mx-x, my-y), map_yaw_error=abs(wrap(ma-theta)),
                      world_position_error=math.hypot(wx-(4-x), wy-(2-y)),
                      world_yaw_error=abs(wrap(wa-math.pi-theta)))
        assert metric['map_position_error'] <= 0.15 and metric['map_yaw_error'] <= 0.15
        assert metric['world_position_error'] <= 0.25 and metric['world_yaw_error'] <= 0.15
        errors.append(metric)
    rig.probe.wait(rig.probe.stopped, 5)
    assert rig.probe.lateral > 0, 'No lateral holonomic command observed'
    assert authority.poll() is None
    rig.stop(authority)
    assert 'TF_AUTHORITY_PASS' in (rig.path/'tf_authority.log').read_text()
    rig.report.update(result='PASS', payload_kg=payload, errors=errors,
                      lateral_commands=rig.probe.lateral, tf_unique=True, stopped_at_end=True)


def test_cancel_scan_loss_obstacle_and_mission_timeout(rig):
    rig.launch()
    probe = rig.probe
    handle = probe.goal()
    probe.wait(lambda: probe.nonzero > 5)
    canceled = handle.cancel_goal_async()
    probe.wait(canceled.done)
    assert canceled.result().goals_canceling
    end = handle.get_result_async()
    probe.wait(end.done)
    assert end.result().status == 5  # action_msgs CANCELED
    probe.wait(probe.stopped, 5)
    # Start another genuine Nav2 goal, then cut the scan relay only in our domain.
    before = probe.nonzero
    handle = probe.goal()
    probe.wait(lambda: probe.nonzero > before+5)
    loss = probe.get_clock().now().nanoseconds*1e-9
    probe.relay = False
    probe.wait(lambda: not probe.ready and probe.stopped(), 5)
    stop_time = probe.get_clock().now().nanoseconds*1e-9-loss
    assert stop_time <= 0.65
    cancel = handle.cancel_goal_async()
    probe.wait(cancel.done)
    probe.relay = True
    probe.wait(lambda: probe.ready, 15)
    probe.wait(probe.stopped, 5)
    if os.environ.get('DGBOT_USE_BRINGUP') == 'true':
        assert not probe.system_ready, 'Bringup silently rearmed after scan loss'
        future = probe.arm_system.call_async(Trigger.Request())
        probe.wait(future.done)
        assert future.result().success, future.result().message
        probe.wait(lambda: probe.system_ready, 5)
        rig.report['explicit_rearm_after_scan_loss'] = True
    gt = probe.truth.pose.pose.position
    heading = yaw(probe.truth.pose.pose.orientation)
    # Place ahead of the laser in body coordinates, outside the footprint.
    # A side placement can be occluded by the robot itself; the body mask
    # removes those returns but cannot recover rays blocked by the chassis.
    obstacle_x = gt.x+math.cos(heading)*0.55-math.sin(heading)*0.10
    obstacle_y = gt.y+math.sin(heading)*0.55+math.cos(heading)*0.10
    obstacle = (f'<sdf version="1.8"><model name="sprint9_obstacle"><static>true</static>'
                '<pose>0 0 0 0 0 0</pose><link name="box">'
                '<collision name="box"><geometry><box><size>0.15 0.15 1.0</size></box></geometry></collision>'
                '<visual name="box"><geometry><box><size>0.15 0.15 1.0</size></box></geometry></visual>'
                '</link></model></sdf>')
    spawn = rig.start('obstacle_spawn', ['ros2', 'run', 'ros_gz_sim', 'create', '-world',
                                       'factory_floor', '-name', 'sprint9_obstacle', '-string', obstacle,
                                       '-x', str(obstacle_x), '-y', str(obstacle_y), '-z', '0.5'])
    probe.wait(lambda: spawn.poll() is not None)
    assert spawn.returncode == 0
    rig.report['obstacle_world_request'] = [obstacle_x, obstacle_y, 0.5]
    inspect = rig.start('obstacle_pose', ['gz', 'model', '-m', 'sprint9_obstacle', '-p'])
    probe.wait(lambda: inspect.poll() is not None)
    sensor = rig.start('lidar_pose', ['gz', 'model', '-m', 'dgbot', '-l', 'base_footprint', '-s', 'lidar'])
    probe.wait(lambda: sensor.poll() is not None)
    # Require the obstacle in the *actual* Gazebo scan before testing its stop.
    def obstacle_seen():
        if not probe.raw_scan:
            return False
        return sum(math.isfinite(v) and 0.10 < v < 0.8 for v in probe.raw_scan.ranges) >= 3
    try:
        probe.wait(obstacle_seen)
    finally:
        scan = probe.raw_scan
        rig.report['scan_nearest'] = sorted(
            [float(distance), scan.angle_min+i*scan.angle_increment]
            for i, distance in enumerate(scan.ranges) if math.isfinite(distance))[:20]
        gt = probe.truth.pose.pose
        rig.report['robot_world'] = [gt.position.x, gt.position.y, gt.position.z, yaw(gt.orientation)]
    initial = (probe.truth.pose.pose.position.x, probe.truth.pose.pose.position.y)
    handle = probe.goal()
    start = probe.get_clock().now().nanoseconds*1e-9
    probe.wait(lambda: probe.get_clock().now().nanoseconds*1e-9-start >= 3.0)
    assert probe.stopped(), 'Collision monitor did not stop at the simulated obstacle'
    assert math.hypot(probe.truth.pose.pose.position.x-initial[0],
                      probe.truth.pose.pose.position.y-initial[1]) <= 0.03
    # Verify costmap marking near the obstacle, using the current SE(2) alignment.
    tf = probe.buffer.lookup_transform('odom', 'base_footprint', Time())
    base = tf.transform.translation
    heading = yaw(tf.transform.rotation)
    world_heading = yaw(probe.truth.pose.pose.orientation)
    dx, dy = obstacle_x-probe.truth.pose.pose.position.x, obstacle_y-probe.truth.pose.pose.position.y
    relative_x = math.cos(world_heading)*dx+math.sin(world_heading)*dy
    relative_y = -math.sin(world_heading)*dx+math.cos(world_heading)*dy
    ox = base.x+math.cos(heading)*relative_x-math.sin(heading)*relative_y
    oy = base.y+math.sin(heading)*relative_x+math.cos(heading)*relative_y
    def marked():
        grid = probe.local
        ix = int((ox-grid.info.origin.position.x)/grid.info.resolution)
        iy = int((oy-grid.info.origin.position.y)/grid.info.resolution)
        values = np.asarray(grid.data).reshape(grid.info.height, grid.info.width)
        return np.max(values[max(0,iy-3):iy+4, max(0,ix-3):ix+4]) >= 99
    probe.wait(marked)
    cancel = handle.cancel_goal_async()
    probe.wait(cancel.done)
    remove = rig.start('obstacle_remove', ['gz', 'service', '-s', '/world/factory_floor/remove',
                     '--reqtype', 'gz.msgs.Entity', '--reptype', 'gz.msgs.Boolean', '--timeout', '5000',
                     '--req', 'name: "sprint9_obstacle" type: MODEL'])
    probe.wait(lambda: remove.poll() is not None)
    assert remove.returncode == 0
    # Force a finite mission timeout on a real accepted Nav2 goal.
    mission_params = {'mission_runner': {'ros__parameters': dict(
        use_sim_time=True, waypoint_names=['B'], waypoint_x=[-0.5], waypoint_y=[1.5],
        waypoint_yaw=[0.0], goal_timeout=0.6, mission_timeout=20.0, startup_timeout=30.0)}}
    path = rig.path/'timeout_mission.yaml'
    path.write_text(yaml.safe_dump(mission_params))
    mission = rig.start('mission_timeout', ['ros2', 'run', 'dgbot_navigation', 'mission_runner',
                                          '--ros-args', '--params-file', str(path)])
    probe.wait(lambda: mission.poll() is not None, 35)
    assert mission.returncode == 1
    assert any('FAILED: Goal timeout' in entry['status'] for entry in probe.status)
    probe.wait(lambda: not probe.ready and probe.stopped(), 5)
    rig.report.update(result='PASS', cancel_pass=True, scan_loss_stop_s=stop_time,
                      recovered=True, actual_gazebo_obstacle_stop=True,
                      costmap_obstacle_marked=True, mission_timeout_disabled=True)


def test_gate_invalid_intentions_and_watchdog(rig):
    """DDS integration with synthetic inputs, no Gazebo and no physical driver."""
    probe = rig.probe
    gate = rig.start('gate', ['ros2', 'run', 'dgbot_navigation', 'sim_command_gate',
                             '--ros-args', '-p', 'backend:=sim', '-p', 'use_sim_time:=true',
                             '-p', 'scan_topic:=/scan/navigation'])
    safety_share = Path(get_package_share_directory('dgbot_safety'))
    safety = rig.start('safety', [
        'ros2', 'run', 'dgbot_safety', 'command_safety', '--ros-args',
        '--params-file', str(safety_share/'config/safety.yaml'),
        '-p', 'use_sim_time:=true'])
    clock = probe.create_publisher(Clock, '/clock', 10)
    health = probe.create_publisher(Bool, '/localization/healthy',
                                   QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    poses = probe.create_publisher(PoseWithCovarianceStamped, '/amcl_pose',
                                  QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
    transforms = probe.create_publisher(TFMessage, '/tf', 10)
    commands = probe.create_publisher(TwistStamped, '/cmd_vel/nav_candidate', 10)
    lifecycle_state = {'active': True}
    def active_state(_request, response):
        response.current_state.id = 3 if lifecycle_state['active'] else 2
        response.current_state.label = 'active' if lifecycle_state['active'] else 'inactive'
        return response
    services = [probe.create_service(GetState, f'/{name}/get_state', active_state)
                for name in ('map_server', 'amcl', 'controller_server', 'planner_server',
                             'behavior_server', 'bt_navigator', 'waypoint_follower',
                             'velocity_smoother', 'collision_monitor')]
    sim = [10.0]

    def pump(duration, kind=None, healthy=True, live=True):
        end = time.monotonic()+duration
        while time.monotonic() < end:
            if live:
                sim[0] += 0.02
                stamp = Time(seconds=sim[0]).to_msg()
                msg = Clock()
                msg.clock = stamp
                clock.publish(msg)
                scan = LaserScan()
                scan.header.frame_id, scan.header.stamp = 'laser_frame', stamp
                scan.range_min, scan.range_max, scan.angle_increment = 0.05, 25.0, 0.01
                scan.ranges = [5.0]*100
                probe.scan_out.publish(scan)
                state = Bool()
                state.data = healthy
                health.publish(state)
                pose = PoseWithCovarianceStamped()
                pose.header.frame_id, pose.header.stamp = 'map', stamp
                pose.pose.pose.orientation.w = 1.0
                for i in (0, 7, 35):
                    pose.pose.covariance[i] = 0.001
                poses.publish(pose)
                edges = []
                for parent, child in (('map','odom'), ('odom','base_footprint')):
                    tf = TransformStamped()
                    tf.header.frame_id, tf.header.stamp, tf.child_frame_id = parent, stamp, child
                    tf.transform.rotation.w = 1.0
                    edges.append(tf)
                transforms.publish(TFMessage(transforms=edges))
                if kind:
                    intent = TwistStamped()
                    intent.header.frame_id, intent.header.stamp = 'base_footprint', stamp
                    intent.twist.linear.x = 0.1
                    if kind == 'frame':
                        intent.header.frame_id = 'odom'
                    if kind == 'nan':
                        intent.twist.linear.x = float('nan')
                    if kind == 'overspeed':
                        intent.twist.linear.x = 0.3
                    if kind == 'old':
                        intent.header.stamp = Time(seconds=sim[0]-0.4).to_msg()
                    if kind == 'future':
                        intent.header.stamp = Time(seconds=sim[0]+0.2).to_msg()
                    commands.publish(intent)
            for _ in range(12):
                rclpy.spin_once(probe, timeout_sec=0)
            time.sleep(0.02)

    # DDS endpoint discovery is asynchronous. Start timing fault assertions
    # only after receiving the gate output, not after an arbitrary sleep.
    deadline = time.monotonic()+10.0
    while probe.command is None and time.monotonic() < deadline:
        pump(0.1, 'valid', healthy=False)
    assert probe.command and probe.command.twist.linear.x == 0 and not probe.ready
    deadline = time.monotonic()+10.0
    while not probe.ready and time.monotonic() < deadline:
        pump(0.1, 'valid')
    pump(0.2, 'valid')
    assert probe.ready and probe.command.twist.linear.x == pytest.approx(0.1)
    lifecycle_state['active'] = False
    pump(0.7, 'valid')
    assert not probe.ready and probe.command.twist.linear.x == 0
    lifecycle_state['active'] = True
    pump(0.7, 'valid')
    assert probe.ready and probe.command.twist.linear.x > 0
    for invalid in ('frame', 'nan', 'overspeed', 'old', 'future'):
        pump(0.4, invalid)
        assert probe.command.twist.linear.x == 0, invalid
    pump(0.4, 'valid')
    assert probe.command.twist.linear.x > 0
    start = sim[0]
    # Keep clock/scan/TF/health alive while only the intention expires.
    while probe.command.twist.linear.x != 0 and sim[0]-start < 0.4:
        pump(0.04)
    watchdog = sim[0]-start
    assert probe.command.twist.linear.x == 0 and watchdog <= 0.35
    pump(0.3, 'valid')
    probe.set_enabled(False)
    pump(0.3, 'valid')
    assert not probe.ready and probe.command.twist.linear.x == 0
    probe.set_enabled(True)
    pump(0.3)
    assert probe.command.twist.linear.x == 0, 'Re-enabled an old intention'
    pump(0.3, 'valid')
    assert probe.command.twist.linear.x > 0
    pump(1.3, live=False)
    assert probe.command.twist.linear.x == 0 and not probe.ready
    assert gate.poll() is None
    assert safety.poll() is None
    rig.report.update(result='PASS', invalid_frames_nan_speed_old_future=True,
                      command_watchdog_s=watchdog, frozen_clock_stop=True,
                      disabled_latched=True, backend='synthetic-DDS-only')
