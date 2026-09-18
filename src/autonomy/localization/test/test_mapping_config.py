"""Structural contracts of the Sprint 8 simulated mapping profile."""

import ast
import importlib.util
from pathlib import Path
import xml.etree.ElementTree as ET

import yaml


ROOT = Path(__file__).parents[1]


def test_mapper_uses_the_existing_frame_and_sensor_contract():
    config = yaml.safe_load((ROOT / 'config/slam_mapping.yaml').read_text())
    p = config['slam_toolbox']['ros__parameters']
    assert p['use_sim_time'] is True and p['mode'] == 'mapping'
    assert (p['map_frame'], p['odom_frame'], p['base_frame']) == ('map', 'odom', 'base_footprint')
    assert p['scan_topic'] == '/scan/slam' and p['map_name'] == '/map'
    assert p['resolution'] == 0.05 and p['transform_publish_period'] == 0.05
    assert 'min_laser_range' not in p and p['max_laser_range'] == 25.0
    assert p['do_loop_closing'] is True and p['scan_queue_size'] == 1
    assert p['throttle_scans'] == 1
    assert p['use_map_saver'] is False and p['enable_interactive_mode'] is False
    assert 'map_file_name' not in p and 'map_start_pose' not in p


def test_mapping_composes_local_state_once_without_navigation_or_commands():
    source = (ROOT / 'launch/mapping_sim.launch.py').read_text()
    ast.parse(source)
    assert source.count('localization_sim.launch.py') == 1
    assert source.count('online_async_launch.py') == 1
    assert "'launch_ekf': 'true'" in source
    assert "'autostart': 'true'" in source
    assert "'use_lifecycle_manager': 'false'" in source
    assert "'use_sim_time': 'true'" in source
    assert 'TimerAction' not in source and 'cmd_vel' not in source
    assert 'nav2_bringup' not in source
    assert "package='laser_filters'" in source
    assert "('scan', '/scan')" in source and "('scan_filtered', '/scan/slam')" in source


def test_official_filter_masks_only_the_simulated_robot_envelope():
    p = yaml.safe_load((ROOT / 'config/slam_scan_filter.yaml').read_text())[
        'scan_to_scan_filter_chain']['ros__parameters']
    assert p['use_sim_time'] is True
    assert p['tf_message_filter_target_frame'] == ''
    assert p['filter1']['type'] == 'laser_filters/LaserScanBoxFilter'
    box = p['filter1']['params']
    assert box['box_frame'] == 'base_footprint' and box['invert'] is False
    assert (box['min_x'], box['max_x'], box['min_y'], box['max_y']) == (-0.35, 0.35, -0.35, 0.35)


def test_saved_map_is_isolated_and_lifecycle_driven():
    source = (ROOT / 'launch/saved_map.launch.py').read_text()
    ast.parse(source)
    assert "package='nav2_map_server'" in source
    assert 'LifecycleNode' in source and 'OnStateTransition' in source
    assert 'TRANSITION_CONFIGURE' in source and 'TRANSITION_ACTIVATE' in source
    assert "DeclareLaunchArgument('map', description=" in source
    assert "default_value='false'" in source
    assert "value_type=bool" in source
    assert 'slam_toolbox' not in source and 'cmd_vel' not in source
    assert 'TimerAction' not in source


def test_rviz_observes_map_and_scan_with_compatible_qos():
    config = yaml.safe_load((ROOT / 'rviz/mapping.rviz').read_text())['Visualization Manager']
    assert config['Global Options']['Fixed Frame'] == 'map'
    topics = {d['Topic']['Value']: d['Topic'] for d in config['Displays'] if 'Topic' in d}
    assert topics['/map']['Durability Policy'] == 'Transient Local'
    assert topics['/map']['Reliability Policy'] == 'Reliable'
    assert topics['/scan']['Reliability Policy'] == 'Best Effort'
    assert topics['/scan/slam']['Reliability Policy'] == 'Reliable'


def test_mapping_dependencies_and_export_are_declared_and_installed():
    package = ET.parse(ROOT / 'package.xml').getroot()
    deps = {e.text for e in package.findall('exec_depend')}
    assert {'slam_toolbox', 'laser_filters', 'nav2_map_server', 'lifecycle_msgs', 'rclpy', 'python3-yaml'} <= deps
    cmake = (ROOT / 'CMakeLists.txt').read_text()
    assert 'scripts/save_mapping_bundle.py' in cmake
    assert 'RENAME save_mapping_bundle' in cmake
    assert 'DGBOT_ENABLE_MAPPING_TESTS' in cmake


def test_mapping_and_reload_launch_descriptions_can_be_constructed(tmp_path, monkeypatch):
    import launch.logging
    from launch import LaunchDescription

    monkeypatch.setattr(launch.logging.launch_config, '_log_dir', str(tmp_path))
    for name in ('mapping_sim', 'saved_map'):
        spec = importlib.util.spec_from_file_location(name, ROOT / f'launch/{name}.launch.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        description = module.generate_launch_description()
        assert isinstance(description, LaunchDescription)
        assert description.entities
