"""Isolated GenericSystem gates; no real backend, transport or actuator access."""

import json
import math
import os
from pathlib import Path
import signal
import subprocess
import time
import xml.etree.ElementTree as ET

from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import TwistStamped
from nav_msgs.msg import Odometry
import pytest
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
import yaml


WHEELS = [f'{side}_wheel_joint' for side in
          ('front_left', 'front_right', 'rear_left', 'rear_right')]


class Probe(Node):
    def __init__(self):
        super().__init__('mecanum_regression_probe')
        self.joints = self.odom = self.safe = None
        self.joint_wall = self.odom_wall = 0.
        self.command = self.create_publisher(TwistStamped, '/cmd_vel/test', 10)
        self.create_subscription(JointState, '/joint_states', self.on_joints, 10)
        self.create_subscription(Odometry, '/odom/raw', self.on_odom, 10)
        self.create_subscription(TwistStamped, '/cmd_vel/safe',
                                 lambda msg: setattr(self, 'safe', msg), 10)

    def on_joints(self, msg):
        self.joints, self.joint_wall = msg, time.monotonic()

    def on_odom(self, msg):
        self.odom, self.odom_wall = msg, time.monotonic()

    def publish(self, twist):
        msg = TwistStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'base_footprint'
        msg.twist.linear.x, msg.twist.linear.y, msg.twist.angular.z = twist
        self.command.publish(msg)

    def wait(self, condition, timeout=15., twist=None):
        end, next_send = time.monotonic()+timeout, 0.
        while time.monotonic() < end:
            if twist is not None and time.monotonic() >= next_send:
                self.publish(twist)
                next_send = time.monotonic()+0.025
            rclpy.spin_once(self, timeout_sec=0.01)
            if condition():
                return
        raise AssertionError('Mecanum gate timeout; see process logs')

    def stream(self, duration, twist):
        end = time.monotonic()+duration
        self.wait(lambda: time.monotonic() >= end, duration+1., twist)

    def velocities(self):
        if self.joints is None:
            return None
        by_name = dict(zip(self.joints.name, self.joints.velocity))
        if not set(WHEELS) <= by_name.keys():
            return None
        return [by_name[name] for name in WHEELS]

    def matches(self, expected):
        wheels = self.velocities()
        return wheels is not None and time.monotonic()-self.joint_wall < .2 and \
            time.monotonic()-self.odom_wall < .2 and \
            all(math.isfinite(v) and abs(v-e) < .03 for v, e in zip(wheels, expected))


class Rig:
    def __init__(self, path):
        path.mkdir(parents=True, exist_ok=False)
        self.path, self.processes, self.logs = path, [], []
        self.report = {'result': 'FAIL', 'backend': 'mock', 'cases': []}
        self.env = os.environ.copy()
        self.env.update(ROS_DOMAIN_ID=str(30+(os.getpid()+time.monotonic_ns()) % 150),
                        ROS_AUTOMATIC_DISCOVERY_RANGE='LOCALHOST',
                        ROS_LOG_DIR=str(path/'ros'))
        self.env.pop('ROS_LOCALHOST_ONLY', None)
        os.environ.update(self.env)
        rclpy.init()
        self.probe = Probe()
        self.share = Path(get_package_share_directory('dgbot_hardware'))
        controller = yaml.safe_load((self.share/'config/controllers.yaml').read_text())
        geometry = controller['mecanum_drive_controller']['ros__parameters']['kinematics']
        self.radius = geometry['wheels_radius']
        self.projection = geometry['sum_of_robot_center_projection_on_X_Y_axis']

    def start(self, label, command):
        log = (self.path/f'{label}.log').open('w')
        self.logs.append(log)
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   env=self.env, start_new_session=True)
        self.processes.append(process)
        return process

    def start_mock(self, saturated):
        xml = subprocess.run(['xacro', str(self.share/'urdf/dgbot_mock.urdf.xacro')],
                             check=True, capture_output=True, text=True, env=self.env)
        robot = ET.fromstring(xml.stdout)
        assert robot.find('ros2_control/hardware/plugin').text == 'mock_components/GenericSystem'
        assert robot.find('gazebo') is None
        self.limit = float(robot.find("joint[@name='front_left_wheel_joint']/limit").get('velocity'))
        if saturated:
            # Low limits exist ONLY in this temporary GenericSystem fixture.
            # Neither production YAML nor safety bounds are relaxed.
            self.limit = 2.0
            for joint in robot.findall('ros2_control/joint'):
                joint.find("command_interface/param[@name='min']").text = str(-self.limit)
                joint.find("command_interface/param[@name='max']").text = str(self.limit)
            for name in WHEELS:
                robot.find(f"joint[@name='{name}']/limit").set('velocity', str(self.limit))
        model = self.path/'mock_fixture.urdf'
        model.write_text(ET.tostring(robot, encoding='unicode'))
        self.start('mock', ['ros2', 'launch', 'dgbot_hardware', 'mock_control.launch.py',
                            f'model:={model}'])
        self.start('safety', ['ros2', 'run', 'dgbot_safety', 'command_safety', '--ros-args',
                              '-p', 'allow_test_source:=true'])

    def inverse(self, twist):
        x, y, z = twist
        k, r = self.projection, self.radius
        return [(x-y-k*z)/r, (x+y+k*z)/r, (x+y-k*z)/r, (x-y+k*z)/r]

    def forward(self, wheels):
        fl, fr, rl, rr = wheels
        r, k = self.radius, self.projection
        return [(fl+fr+rl+rr)*r/4, (-fl+fr+rl-rr)*r/4, (-fl+fr-rl+rr)*r/(4*k)]

    def close(self):
        for process in reversed(self.processes):
            for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
                if process.poll() is not None:
                    break
                os.killpg(process.pid, sig)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    continue
        for log in self.logs:
            log.close()
        (self.path/'summary.json').write_text(json.dumps(self.report, indent=2)+'\n')
        self.probe.destroy_node()
        rclpy.try_shutdown()


@pytest.fixture
def rig(tmp_path, request):
    path = Path(os.environ.get('DGBOT_VALIDATION_DIR', str(tmp_path)))/request.node.name
    instance = Rig(path)
    try:
        discovery_end = time.monotonic()+1.
        instance.probe.wait(lambda: time.monotonic() >= discovery_end, timeout=2.)
        assert instance.probe.get_node_names() == ['mecanum_regression_probe'], \
            'Refuse an occupied DDS domain'
        yield instance
    finally:
        instance.close()


def yaw(odom):
    q = odom.pose.pose.orientation
    return math.atan2(2*(q.w*q.z+q.x*q.y), 1-2*(q.y*q.y+q.z*q.z))


@pytest.mark.parametrize('saturated', [False, True], ids=['combined', 'low-limit-saturation'])
def test_combined_reversal_saturation_odometry_and_stop(rig, saturated):
    rig.start_mock(saturated)
    probe = rig.probe
    commands = [(.12, .09, .3), (-.12, -.09, -.3), (-.07, .12, -.2)]
    for command in commands:
        requested = rig.inverse(command)
        # The installed controller manager clamps individual velocity
        # interfaces. Do NOT assert ideal requested odometry after clipping.
        expected = [max(-rig.limit, min(rig.limit, v)) for v in requested]
        probe.wait(lambda: probe.matches(expected) and probe.odom is not None, twist=command)
        assert probe.safe is not None and probe.safe.header.frame_id == 'base_footprint'
        safe = probe.safe.twist
        assert [safe.linear.x, safe.linear.y, safe.angular.z] == pytest.approx(command)
        publishers = probe.get_publishers_info_by_topic('/cmd_vel/safe')
        assert len(publishers) == 1 and publishers[0].node_name == 'command_safety'
        observed = probe.velocities()
        vx, vy, wz = rig.forward(expected)
        start = probe.odom
        probe.stream(.4, command)
        assert probe.matches(expected)
        finish = probe.odom
        dt = (finish.header.stamp.sec-start.header.stamp.sec)+1e-9*(
            finish.header.stamp.nanosec-start.header.stamp.nanosec)
        assert .25 < dt < .8
        angle = wz*dt
        a = math.sin(angle)/wz if abs(wz) > 1e-8 else dt
        b = (1-math.cos(angle))/wz if abs(wz) > 1e-8 else 0.
        dx, dy = finish.pose.pose.position.x-start.pose.pose.position.x, \
            finish.pose.pose.position.y-start.pose.pose.position.y
        heading = yaw(start)
        actual = [math.cos(heading)*dx+math.sin(heading)*dy,
                  -math.sin(heading)*dx+math.cos(heading)*dy,
                  math.atan2(math.sin(yaw(finish)-heading), math.cos(yaw(finish)-heading))]
        assert actual == pytest.approx([a*vx-b*vy, b*vx+a*vy, angle], abs=.01)
        twist = finish.twist.twist
        assert [twist.linear.x, twist.linear.y, twist.angular.z] == pytest.approx([vx, vy, wz], abs=.002)
        assert all(abs(v) <= rig.limit+.001 for v in observed)
        if saturated:
            assert any(abs(v) > rig.limit for v in requested)
            assert rig.forward(expected) != pytest.approx(command, abs=.01)
        rig.report['cases'].append(dict(command=command, expected=expected, measured=observed,
                                       measured_displacement=actual, duration=dt,
                                       clipped=saturated, resulting_twist=[vx, vy, wz]))
    stopped_at = time.monotonic()
    # Source loss, not a competing zero publisher, must stop all three axes.
    probe.wait(lambda: probe.matches([0.]*4) and probe.odom is not None and
               all(abs(v) < .02 for v in (probe.odom.twist.twist.linear.x,
                                          probe.odom.twist.twist.linear.y,
                                          probe.odom.twist.twist.angular.z)), timeout=1.)
    stop_time = time.monotonic()-stopped_at
    assert stop_time <= .5
    rig.report.update(result='PASS', stop_time=stop_time, wheel_limit=rig.limit)


def test_automatic_validator_combined_and_diagonal_cases(rig):
    process = rig.start('validator', ['ros2', 'launch', 'dgbot_hardware',
                                     'validate_motion.launch.py', 'backend:=mock',
                                     'include_diagonals:=true', 'include_combined:=true'])
    rig.probe.wait(lambda: process.poll() is not None, timeout=90.)
    assert process.returncode == 0
    log = (rig.path/'validator.log').read_text()
    for name in ('combined_forward', 'combined_reverse', 'combined_lateral',
                 'diagonal_left', 'diagonal_right'):
        assert log.count(f'PASS {name}:') == 2
    assert 'VALIDATION PASS' in log and 'VALIDATION FAIL' not in log
    rig.report.update(result='PASS', cases=22)
