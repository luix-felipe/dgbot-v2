"""Structural tests for the complete simulated-sensor model."""

import math
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET


PACKAGE_ROOT = Path(__file__).parents[1]
XACRO_FILE = PACKAGE_ROOT / 'urdf' / 'dgbot_sim_sensors.urdf.xacro'
WORLD_FILE = PACKAGE_ROOT / 'worlds' / 'sensor_world.sdf'


def _expanded_robot():
    result = subprocess.run(
        ['xacro', str(XACRO_FILE)],
        check=True,
        capture_output=True,
        text=True,
    )
    return ET.fromstring(result.stdout), result.stdout


def test_full_profile_has_one_sensor_of_each_required_type():
    """The profile must provide LiDAR, IMU and RGB-D exactly once."""
    robot, _ = _expanded_robot()
    sensors = robot.findall('.//sensor')

    assert {(item.attrib['name'], item.attrib['type']) for item in sensors} == {
        ('lidar', 'gpu_lidar'),
        ('imu', 'imu'),
        ('rgbd_camera', 'rgbd_camera'),
    }


def test_sensor_topics_rates_and_frames_match_the_contract():
    """Gazebo-side sources must be deterministic before ROS remapping."""
    robot, _ = _expanded_robot()
    sensors = {item.attrib['name']: item for item in robot.findall('.//sensor')}

    expected = {
        'lidar': ('scan', 'laser_frame', 15.0),
        'imu': ('imu/data', 'imu_link', 50.0),
        'rgbd_camera': ('camera', None, 30.0),
    }
    for name, (topic, frame, rate) in expected.items():
        sensor = sensors[name]
        assert sensor.findtext('topic') == topic
        assert sensor.findtext('gz_frame_id') == frame
        assert math.isclose(float(sensor.findtext('update_rate')), rate)
        assert sensor.findtext('always_on') == 'true'

    lidar_wrapper = next(
        item for item in robot.findall('gazebo')
        if item.attrib.get('reference') == 'laser_frame'
    )
    assert lidar_wrapper.find("sensor[@name='lidar']") is not None


def test_lidar_and_camera_keep_the_reviewed_baseline_explicit():
    """Reviewed settings must not drift silently during reorganization."""
    robot, _ = _expanded_robot()
    sensors = {item.attrib['name']: item for item in robot.findall('.//sensor')}
    lidar = sensors['lidar']
    camera = sensors['rgbd_camera']

    assert lidar.findtext('lidar/scan/horizontal/samples') == '819'
    assert math.isclose(float(lidar.findtext('lidar/scan/horizontal/min_angle')), -2.35619)
    assert math.isclose(float(lidar.findtext('lidar/scan/horizontal/max_angle')), 2.35619)
    assert math.isclose(float(lidar.findtext('lidar/range/min')), 0.05)
    assert math.isclose(float(lidar.findtext('lidar/range/max')), 25.0)

    assert camera.findtext('camera/image/width') == '640'
    assert camera.findtext('camera/image/height') == '480'
    assert camera.findtext('camera/image/format') == 'R8G8B8'
    assert camera.findtext('gz_frame_id') is None
    assert camera.findtext('camera/optical_frame_id') == (
        'camera_color_optical_frame'
    )
    assert math.isclose(float(camera.findtext('camera/horizontal_fov')), 1.518)
    assert math.isclose(float(camera.findtext('camera/clip/near')), 0.10)
    assert math.isclose(float(camera.findtext('camera/clip/far')), 10.0)


def test_simulated_imu_has_explicit_repeatable_noise():
    """The EKF input must not depend on an implicit perfect-sensor model."""
    robot, _ = _expanded_robot()
    imu = next(
        item for item in robot.findall('.//sensor')
        if item.attrib['name'] == 'imu'
    )

    angular_noise = imu.findall('imu/angular_velocity/*/noise')
    acceleration_noise = imu.findall('imu/linear_acceleration/*/noise')
    assert len(angular_noise) == 3
    assert len(acceleration_noise) == 3
    assert {
        float(noise.findtext('stddev')) for noise in angular_noise
    } == {2e-4}
    assert {
        float(noise.findtext('stddev')) for noise in acceleration_noise
    } == {1.7e-2}


def test_sensor_profile_reuses_one_wheel_backend_authority():
    """Sensors must preserve one drive and one observational ground truth."""
    robot, xml = _expanded_robot()

    assert len(robot.findall('ros2_control')) == 1
    plugins = robot.findall('gazebo/plugin')
    names = {plugin.attrib['name'] for plugin in plugins}
    assert names == {
        'gz_ros2_control::GazeboSimROS2ControlPlugin',
        'gz::sim::systems::OdometryPublisher',
    }
    assert 'gz::sim::systems::MecanumDrive' not in xml


def test_sensor_world_loads_only_the_required_systems_and_a_target():
    """Rendering and inertial sensors need explicit world systems."""
    world = ET.parse(WORLD_FILE).getroot().find('world')
    plugins = {plugin.attrib['name'] for plugin in world.findall('plugin')}

    assert world.attrib['name'] == 'sensor_world'
    assert plugins == {
        'gz::sim::systems::Physics',
        'gz::sim::systems::UserCommands',
        'gz::sim::systems::SceneBroadcaster',
        'gz::sim::systems::Sensors',
        'gz::sim::systems::Imu',
    }
    assert world.find("model[@name='sensor_target']") is not None
