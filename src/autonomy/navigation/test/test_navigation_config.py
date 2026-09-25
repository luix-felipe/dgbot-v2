"""Lightweight contracts; Gazebo acceptance is a separate opt-in gate."""
import ast
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import pytest
import yaml

ROOT = Path(__file__).parents[1]
CONFIG = yaml.safe_load((ROOT / 'config/nav2_sim.yaml').read_text())


def test_holonomic_estimation_and_control():
    amcl = CONFIG['amcl']['ros__parameters']
    assert amcl['robot_model_type'] == 'nav2_amcl::OmniMotionModel'
    assert amcl['scan_topic'] == '/scan/slam' and amcl['base_frame_id'] == 'base_footprint'
    controller = CONFIG['controller_server']['ros__parameters']
    assert controller['odom_topic'] == '/odometry/filtered'
    assert controller['min_y_velocity_threshold'] < 0.01
    dwb = controller['FollowPath']
    assert dwb['min_vel_y'] < 0 < dwb['max_vel_y']
    assert dwb['min_vel_x'] < 0 < dwb['max_vel_x']
    assert dwb['vy_samples'] > 1
    assert 'ObstacleFootprint' in dwb['critics']
    assert 'PreferForward' not in dwb['critics']


def test_same_footprint_covers_reduced_contact_and_centered_load():
    footprints = [yaml.safe_load(CONFIG[name][name]['ros__parameters']['footprint'])
                  for name in ('local_costmap', 'global_costmap')]
    assert footprints[0] == footprints[1]
    assert max(abs(p[0]) for p in footprints[0]) >= 0.30003
    assert max(abs(p[1]) for p in footprints[0]) >= 0.274051 + 0.0475
    for name in ('local_costmap', 'global_costmap'):
        params = CONFIG[name][name]['ros__parameters']
        assert params['robot_base_frame'] == 'base_footprint'
        assert params['obstacle_layer']['laser']['topic'] == '/scan/slam'
        assert params['obstacle_layer']['laser']['marking'] and params['obstacle_layer']['laser']['clearing']
    assert CONFIG['planner_server']['ros__parameters']['GridBased']['allow_unknown'] is False


def test_stamped_bounded_command_chain_and_collision_monitor():
    for name in ('controller_server', 'behavior_server', 'velocity_smoother', 'collision_monitor'):
        assert CONFIG[name]['ros__parameters']['enable_stamped_cmd_vel'] is True
    smoother = CONFIG['velocity_smoother']['ros__parameters']
    assert smoother['max_velocity'][1] > 0 and smoother['min_velocity'][1] < 0
    assert smoother['max_accel'][1] > 0 and smoother['max_decel'][1] < 0
    monitor = CONFIG['collision_monitor']['ros__parameters']
    assert monitor['cmd_vel_in_topic'] == '/cmd_vel/nav_smoothed'
    assert monitor['cmd_vel_out_topic'] == '/cmd_vel/nav_candidate'
    assert monitor['source_timeout'] <= 0.3 and monitor['StopZone']['action_type'] == 'stop'
    gate = (ROOT / 'src/sim_command_gate.cpp').read_text()
    assert 'backend=sim' in gate and 'Simulation-only' in gate
    for topic in ('/localization/healthy', '/amcl_pose', '/navigation/set_enabled',
                  '/cmd_vel/nav_candidate', '/cmd_vel/nav'):
        assert topic in gate
    assert 'create_publisher<geometry_msgs::msg::TwistStamped>("/cmd_vel/safe"' not in gate
    assert 'result.header.stamp = command_.header.stamp' in gate


def test_launches_construct_without_starting_processes(tmp_path, monkeypatch):
    import importlib.util
    import launch.logging
    from launch import LaunchDescription
    monkeypatch.setattr(launch.logging.launch_config, '_log_dir', str(tmp_path))
    for path in (ROOT / 'launch').glob('*.launch.py'):
        ast.parse(path.read_text())
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        assert isinstance(module.generate_launch_description(), LaunchDescription)
    source = (ROOT / 'launch/navigation_sim.launch.py').read_text()
    assert source.count('localization_sim.launch.py') == 1
    assert "'allow_test_source': 'false'" in source
    assert 'mapping_sim.launch.py' not in source and 'slam_toolbox' not in source
    assert "'run_mission': 'false'" in source


def test_mission_is_explicit_aba_and_goals_are_known_free_with_clearance():
    params = yaml.safe_load((ROOT / 'config/mission.yaml').read_text())['mission_runner']['ros__parameters']
    assert params['waypoint_names'] == ['A', 'B', 'A']
    assert params['goal_timeout'] > 0 and params['mission_timeout'] > params['goal_timeout']
    bundle = ROOT.parents[2] / 'maps/factory_floor/sim-v001'
    metadata = yaml.safe_load((bundle / 'map.yaml').read_text())
    tokens = (bundle / 'map.pgm').read_bytes()
    # The promoted P5 header is commented; raster size is fixed by its manifest.
    import json
    manifest = json.loads((bundle / 'manifest.json').read_text())
    w, h = manifest['grid']['width'], manifest['grid']['height']
    pixels = np.flipud(np.frombuffer(tokens[-w*h:], dtype=np.uint8).reshape(h, w))
    for x, y in zip(params['waypoint_x'], params['waypoint_y']):
        ix = int((x - metadata['origin'][0]) / metadata['resolution'])
        iy = int((y - metadata['origin'][1]) / metadata['resolution'])
        radius = 10  # 0.50 m, larger than the simulated circumscribed footprint.
        assert radius <= ix < w-radius and radius <= iy < h-radius
        assert np.all(pixels[iy-radius:iy+radius+1, ix-radius:ix+radius+1] >= 250)


def test_bt_and_dependencies_are_explicit():
    tree = ET.parse(ROOT / 'behavior_trees/navigate.xml')
    for tag in ('ComputePathToPose', 'FollowPath', 'Wait', 'Spin', 'BackUp', 'ClearEntireCostmap'):
        assert tree.find('.//' + tag) is not None
    deps = {entry.text for entry in ET.parse(ROOT / 'package.xml').getroot().findall('exec_depend')}
    assert {'nav2_amcl', 'nav2_controller', 'laser_filters', 'nav2_collision_monitor',
            'dgbot_safety'} <= deps
    mission = (ROOT / 'src/mission_runner.cpp').read_text()
    assert 'async_cancel_goal' in mission and 'Goal timeout' in mission
    assert 'req->data = false' in mission


@pytest.mark.parametrize('payload', ['-1', '21', 'nan', 'inf'])
def test_launch_rejects_unvalidated_payload(payload):
    import importlib.util
    from launch import LaunchContext
    spec = importlib.util.spec_from_file_location('navigation', ROOT / 'launch/navigation_sim.launch.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    context = LaunchContext()
    bundle = ROOT.parents[2] / 'maps/factory_floor/sim-v001'
    context.launch_configurations.update(params_file=str(ROOT/'config/nav2_sim.yaml'),
                                         mission_file=str(ROOT/'config/mission.yaml'),
                                         map=str(bundle/'map.yaml'), payload_mass=payload)
    with pytest.raises(RuntimeError, match='payload_mass'):
        module._check_inputs(context)


def test_launch_refuses_missing_yaml_instead_of_using_defaults(tmp_path):
    import importlib.util
    from launch import LaunchContext
    spec = importlib.util.spec_from_file_location('navigation', ROOT / 'launch/navigation_sim.launch.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    context = LaunchContext()
    context.launch_configurations.update(params_file=str(tmp_path/'missing.yaml'),
                                         mission_file=str(ROOT/'config/mission.yaml'),
                                         map=str(ROOT.parents[2]/'maps/factory_floor/sim-v001/map.yaml'),
                                         payload_mass='0.0')
    with pytest.raises(RuntimeError, match='Required navigation resource missing'):
        module._check_inputs(context)
