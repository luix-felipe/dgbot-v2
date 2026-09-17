"""Structural tests for the DGBOT ros2_control XACRO profiles."""

import math
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET


PACKAGE_ROOT = Path(__file__).parents[1]
WHEEL_JOINTS = {
    'front_left_wheel_joint',
    'front_right_wheel_joint',
    'rear_left_wheel_joint',
    'rear_right_wheel_joint',
}


def _expand(profile, **mappings):
    xacro_file = PACKAGE_ROOT / 'urdf' / f'dgbot_{profile}.urdf.xacro'
    command = ['xacro', str(xacro_file)]
    command.extend(f'{name}:={value}' for name, value in mappings.items())
    result = subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
    )
    return ET.fromstring(result.stdout), result.stdout


def _control_joints(robot):
    control = robot.find('ros2_control')
    assert control is not None
    return {joint.attrib['name']: joint for joint in control.findall('joint')}


def test_profiles_expand_with_one_control_system():
    """Each profile must select exactly one ros2_control system."""
    for profile in ('mock', 'sim'):
        robot, _ = _expand(profile)
        assert len(robot.findall('ros2_control')) == 1


def test_profiles_expose_the_same_four_wheel_interfaces():
    """Changing backend must not change the wheel interface contract."""
    for profile in ('mock', 'sim'):
        robot, _ = _expand(profile)
        joints = _control_joints(robot)

        assert set(joints) == WHEEL_JOINTS
        for joint in joints.values():
            commands = joint.findall('command_interface')
            states = joint.findall('state_interface')

            assert [item.attrib['name'] for item in commands] == ['velocity']
            assert {item.attrib['name'] for item in states} == {
                'position',
                'velocity',
            }

            minimum = float(commands[0].find("param[@name='min']").text)
            maximum = float(commands[0].find("param[@name='max']").text)
            assert math.isclose(minimum, -12.5663706144)
            assert math.isclose(maximum, 12.5663706144)


def test_mock_selects_only_generic_system():
    """The mock profile must not contain any Gazebo integration."""
    robot, xml = _expand('mock')
    plugin = robot.find('ros2_control/hardware/plugin')

    assert plugin.text == 'mock_components/GenericSystem'
    assert robot.findall('gazebo') == []
    assert 'gz_ros2_control' not in xml


def test_sim_selects_only_gazebo_system_and_plugin():
    """The sim profile must have one Gazebo ros2_control authority."""
    robot, xml = _expand('sim')
    hardware_plugin = robot.find('ros2_control/hardware/plugin')
    gazebo_plugins = robot.findall('gazebo/plugin')
    plugins = {plugin.attrib['name']: plugin for plugin in gazebo_plugins}

    assert hardware_plugin.text == 'gz_ros2_control/GazeboSimSystem'
    assert len(gazebo_plugins) == 2
    control_plugin = plugins['gz_ros2_control::GazeboSimROS2ControlPlugin']
    assert control_plugin.attrib == {
        'filename': 'libgz_ros2_control-system.so',
        'name': 'gz_ros2_control::GazeboSimROS2ControlPlugin',
    }
    ground_truth = plugins['gz::sim::systems::OdometryPublisher']
    assert ground_truth.attrib['filename'] == (
        'gz-sim-odometry-publisher-system'
    )
    assert ground_truth.find('odom_topic').text == (
        '/model/dgbot/ground_truth'
    )
    assert 'gz::sim::systems::MecanumDrive' not in xml


def test_control_joint_names_exist_in_the_kinematic_model():
    """Every exported interface must reference a real URDF joint."""
    robot, _ = _expand('mock')
    urdf_joints = {joint.attrib['name'] for joint in robot.findall('joint')}

    assert set(_control_joints(robot)) <= urdf_joints


def test_sim_contact_profile_preserves_the_four_actuator_contract():
    """Directional contact must not add actuators or duplicate roller bodies."""
    robot, _ = _expand('sim', mecanum_contact='true')
    roller_joints = [
        joint for joint in robot.findall('joint')
        if '_roller_' in joint.attrib['name']
    ]

    assert not roller_joints
    assert set(_control_joints(robot)) == WHEEL_JOINTS
    for wheel in WHEEL_JOINTS:
        link = robot.find(f"link[@name='{wheel.removesuffix('_joint')}']")
        assert math.isclose(float(link.find('collision/geometry/sphere').attrib['radius']), 0.0475)
