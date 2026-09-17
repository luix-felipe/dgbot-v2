"""Contract tests for the Gazebo-to-ROS sensor bridge."""

from pathlib import Path

import yaml


PACKAGE_ROOT = Path(__file__).parents[1]
CONFIG_FILE = PACKAGE_ROOT / 'config' / 'sim_bridge.yaml'


def _bridges():
    with CONFIG_FILE.open(encoding='utf-8') as stream:
        return yaml.safe_load(stream)


def test_bridge_exposes_only_the_six_raw_sensor_topics():
    """The corrected public point cloud is owned by the C++ corrector."""
    bridges = _bridges()
    topics = {item['ros_topic_name'] for item in bridges}

    assert topics == {
        '/scan',
        '/imu/data',
        '/camera/color/image_raw',
        '/camera/color/camera_info',
        '/camera/depth/image_rect_raw',
        '/camera/depth/points_raw',
    }
    assert len(bridges) == len(topics)


def test_all_sensor_bridges_are_one_way_and_use_sensor_qos():
    """Sensors must never create ROS-to-Gazebo command paths."""
    for bridge in _bridges():
        assert bridge['direction'] == 'GZ_TO_ROS'
        assert bridge['lazy'] is False
        assert bridge['qos_profile'] == 'SENSOR_DATA'


def test_message_types_match_the_ros_contract():
    """Each Gazebo message must have the expected ROS representation."""
    bridges = {item['ros_topic_name']: item for item in _bridges()}

    assert bridges['/scan']['ros_type_name'] == 'sensor_msgs/msg/LaserScan'
    assert bridges['/scan']['gz_type_name'] == 'gz.msgs.LaserScan'
    assert bridges['/imu/data']['ros_type_name'] == 'sensor_msgs/msg/Imu'
    assert bridges['/imu/data']['gz_type_name'] == 'gz.msgs.IMU'
    assert bridges['/camera/depth/points_raw']['ros_type_name'] == (
        'sensor_msgs/msg/PointCloud2'
    )
    assert bridges['/camera/depth/points_raw']['gz_type_name'] == (
        'gz.msgs.PointCloudPacked'
    )
