"""Structural tests for the DGBOT URDF/XACRO description."""

import math
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET


PACKAGE_ROOT = Path(__file__).parents[1]
XACRO_FILE = PACKAGE_ROOT / 'urdf' / 'dgbot.urdf.xacro'


def _expanded_robot(**mappings):
    command = ['xacro', str(XACRO_FILE)]
    command.extend(f'{name}:={value}' for name, value in mappings.items())
    result = subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
    )
    return ET.fromstring(result.stdout), result.stdout


def _positive_definite(inertia):
    ixx = float(inertia.attrib['ixx'])
    ixy = float(inertia.attrib['ixy'])
    ixz = float(inertia.attrib['ixz'])
    iyy = float(inertia.attrib['iyy'])
    iyz = float(inertia.attrib['iyz'])
    izz = float(inertia.attrib['izz'])

    second_minor = ixx * iyy - ixy * ixy
    determinant = (
        ixx * (iyy * izz - iyz * iyz)
        - ixy * (ixy * izz - iyz * ixz)
        + ixz * (ixy * iyz - iyy * ixz)
    )
    return ixx > 0.0 and second_minor > 0.0 and determinant > 0.0


def test_xacro_expands_and_check_urdf_accepts_it():
    """The canonical XACRO must expand to URDF accepted by urdfdom."""
    _, expanded_xml = _expanded_robot()

    with tempfile.NamedTemporaryFile(suffix='.urdf', mode='w') as urdf_file:
        urdf_file.write(expanded_xml)
        urdf_file.flush()
        subprocess.run(
            ['check_urdf', urdf_file.name],
            check=True,
            capture_output=True,
            text=True,
        )


def test_expected_links_and_tree_contract():
    """The kinematic tree must expose exactly the contracted frames."""
    robot, _ = _expanded_robot()
    links = {link.attrib['name'] for link in robot.findall('link')}
    expected_links = {
        'base_footprint',
        'base_link',
        'component_2_link',
        'component_3_link',
        'electronics_link',
        'front_left_wheel',
        'front_right_wheel',
        'rear_left_wheel',
        'rear_right_wheel',
        'front_left_motor_link',
        'front_right_motor_link',
        'rear_left_motor_link',
        'rear_right_motor_link',
        'top_cover_link',
        'lidar_mount_link',
        'laser_frame',
        'imu_link',
        'camera_link',
        'camera_color_frame',
        'camera_color_optical_frame',
        'camera_depth_frame',
        'camera_depth_optical_frame',
    }
    assert links == expected_links

    joints = robot.findall('joint')
    children = [joint.find('child').attrib['link'] for joint in joints]
    parents = {joint.find('parent').attrib['link'] for joint in joints}

    assert len(children) == len(set(children))
    assert set(children) == links - {'base_footprint'}
    assert parents <= links


def test_meshes_are_installed_package_resources():
    """Mesh URIs must resolve to package resources, not host paths."""
    robot, _ = _expanded_robot()
    meshes = robot.findall('.//mesh')

    assert len(meshes) == 4
    for mesh in meshes:
        uri = mesh.attrib['filename']
        prefix = 'package://dgbot_description/'
        assert uri.startswith(prefix)
        assert (PACKAGE_ROOT / uri.removeprefix(prefix)).is_file()


def test_mass_and_inertia_are_physically_valid():
    """Every declared rigid-body inertia must be positive definite."""
    robot, _ = _expanded_robot()
    inertials = robot.findall('.//inertial')

    assert inertials
    for inertial in inertials:
        assert float(inertial.find('mass').attrib['value']) > 0.0
        assert _positive_definite(inertial.find('inertia'))


def test_collisions_exist_for_massive_body_links():
    """Every massive visual body must have a collision geometry."""
    robot, _ = _expanded_robot()
    required = {
        'base_link',
        'electronics_link',
        'front_left_wheel',
        'front_right_wheel',
        'rear_left_wheel',
        'rear_right_wheel',
        'lidar_mount_link',
        'camera_link',
    }
    links = {link.attrib['name']: link for link in robot.findall('link')}

    assert all(links[name].find('collision') is not None for name in required)


def test_wheel_joints_have_planar_axes_and_finite_limits():
    """Wheel joints must share the planar axis and finite positive limits."""
    robot, _ = _expanded_robot()
    wheel_joints = [
        joint for joint in robot.findall('joint')
        if joint.attrib['name'].endswith('_wheel_joint')
    ]

    assert len(wheel_joints) == 4
    for joint in wheel_joints:
        assert joint.attrib['type'] == 'continuous'
        assert joint.find('axis').attrib['xyz'] == '0 1 0'
        limit = joint.find('limit')
        assert math.isfinite(float(limit.attrib['effort']))
        assert math.isfinite(float(limit.attrib['velocity']))
        assert float(limit.attrib['effort']) > 0.0
        assert float(limit.attrib['velocity']) > 0.0


def test_canonical_geometry_matches_the_reviewed_cad_model():
    """The official model must use the promoted CAD centers and envelope."""
    robot, _ = _expanded_robot()
    joints = {joint.attrib['name']: joint for joint in robot.findall('joint')}
    links = {link.attrib['name']: link for link in robot.findall('link')}

    base_height = float(
        joints['base_footprint_joint'].find('origin').attrib['xyz'].split()[2]
    )
    expected_wheel_origins = {
        'front_left_wheel_joint': (0.2265, 0.2740285, -0.1169),
        'front_right_wheel_joint': (0.2265, -0.27406, -0.1169),
        'rear_left_wheel_joint': (-0.2265, 0.274057, -0.1169),
        'rear_right_wheel_joint': (-0.2265, -0.27406, -0.1169),
    }

    for name, expected_origin in expected_wheel_origins.items():
        joint = joints[name]
        origin = tuple(float(value) for value in joint.find('origin').attrib['xyz'].split())
        assert origin == expected_origin
        assert float(joint.find('dynamics').attrib['damping']) == 0.0

        wheel_link_name = joint.find('child').attrib['link']
        radius = float(
            links[wheel_link_name].find('collision/geometry/cylinder').attrib['radius']
        )
        assert radius == 0.0475
        assert math.isclose(base_height + origin[2] - radius, 0.0, abs_tol=1e-9)

    base_collision = links['base_link'].find('collision')
    collision_origin = tuple(
        float(value) for value in base_collision.find('origin').attrib['xyz'].split()
    )
    collision_size = tuple(
        float(value) for value in base_collision.find('geometry/box').attrib['size'].split()
    )
    assert collision_origin == (0.0, 0.0, 0.0815562744)
    assert collision_size == (0.6000301514, 0.6000179443, 0.4369125366)


def test_lidar_mount_and_data_frame_follow_the_promoted_cad_pose():
    """The promoted LiDAR and its data frame must retain canonical axes."""
    robot, _ = _expanded_robot()
    joints = {joint.attrib['name']: joint for joint in robot.findall('joint')}

    mount_rpy = tuple(
        float(value)
        for value in joints['lidar_mount_joint'].find('origin').attrib['rpy'].split()
    )
    data_rpy = tuple(
        float(value)
        for value in joints['laser_joint'].find('origin').attrib['rpy'].split()
    )

    assert mount_rpy == (0.0, 0.0, 0.0)
    assert data_rpy == (0.0, 0.0, 0.0)


def test_promoted_model_propagates_optional_payload_mass():
    """The canonical wrapper must expose the CAD payload mapping."""
    empty_robot, _ = _expanded_robot()
    loaded_robot, _ = _expanded_robot(payload_mass=20.0)

    assert empty_robot.find("link[@name='payload_link']") is None
    payload = loaded_robot.find("link[@name='payload_link']")
    assert payload is not None
    assert float(payload.find('inertial/mass').attrib['value']) == 20.0

    empty_mass = sum(
        float(item.find('mass').attrib['value'])
        for item in empty_robot.findall('.//inertial')
    )
    loaded_mass = sum(
        float(item.find('mass').attrib['value'])
        for item in loaded_robot.findall('.//inertial')
    )
    assert math.isclose(empty_mass, 50.322, abs_tol=1e-9)
    assert math.isclose(loaded_mass, 70.322, abs_tol=1e-9)


def test_base_description_has_no_simulation_or_control_plugins():
    """The base description must remain independent of simulation/control."""
    robot, _ = _expanded_robot()

    assert robot.findall('.//gazebo') == []
    assert robot.findall('.//ros2_control') == []
