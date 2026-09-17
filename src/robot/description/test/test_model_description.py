"""Structural tests for the canonical DGBOT mechanical model."""

import math
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET


PACKAGE_ROOT = Path(__file__).parents[1]
MODEL_FILE = (
    PACKAGE_ROOT / 'urdf' / 'model' / 'mechanical.urdf.xacro'
)
CANONICAL_FILE = PACKAGE_ROOT / 'urdf' / 'dgbot.urdf.xacro'


def _expanded_robot(**mappings):
    command = ['xacro', str(MODEL_FILE)]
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


def test_model_expands_and_is_valid_urdf():
    """Model Xacro must expand to a URDF accepted by urdfdom."""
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


def test_model_tree_uses_semantic_ros_frames():
    """Raw CAD names must not leak into the model TF contract."""
    robot, _ = _expanded_robot()
    links = {link.attrib['name'] for link in robot.findall('link')}
    assert links == {
        'base_footprint',
        'base_link',
        'front_left_wheel',
        'front_right_wheel',
        'rear_left_wheel',
        'rear_right_wheel',
        'front_left_motor_link',
        'front_right_motor_link',
        'rear_left_motor_link',
        'rear_right_motor_link',
        'electronics_link',
        'top_cover_link',
        'component_2_link',
        'component_3_link',
        'lidar_mount_link',
        'laser_frame',
    }

    children = [
        joint.find('child').attrib['link'] for joint in robot.findall('joint')
    ]
    assert len(children) == len(set(children))
    assert set(children) == links - {'base_footprint'}


def test_model_preserves_all_cad_assets_and_uses_semantic_meshes():
    """All sources remain traceable while only useful meshes enter the robot."""
    robot, _ = _expanded_robot()
    meshes = robot.findall('.//visual/geometry/mesh')
    assert len(meshes) == 4

    prefix = 'package://dgbot_description/'
    for mesh in meshes:
        uri = mesh.attrib['filename']
        assert uri.startswith(prefix)
        assert (PACKAGE_ROOT / uri.removeprefix(prefix)).is_file()

    source_assets = {
        path.name for path in (PACKAGE_ROOT / 'meshes' / 'model').glob('*.stl')
    }
    assert source_assets == {
        'chassis.stl',
        'component_2.stl',
        'component_3.stl',
        'front_left_wheel.stl',
        'front_right_wheel.stl',
        'rear_left_wheel.stl',
        'rear_right_wheel.stl',
        'lidar.stl',
    }


def test_model_mecanum_visual_has_capsules_and_x_handedness():
    """Nine capsule rollers per wheel must form diagonal Mecanum pairs."""
    robot, _ = _expanded_robot()
    links = {link.attrib['name']: link for link in robot.findall('link')}
    expected_roll = {
        'front_left': math.pi / 4.0,
        'front_right': -math.pi / 4.0,
        'rear_left': -math.pi / 4.0,
        'rear_right': math.pi / 4.0,
    }

    for prefix, roll in expected_roll.items():
        wheel = links[f'{prefix}_wheel']
        rollers = [
            visual for visual in wheel.findall('visual')
            if f'{prefix}_roller_' in visual.attrib.get('name', '')
        ]
        bodies = [
            visual for visual in rollers
            if visual.attrib['name'].endswith('_body')
        ]
        caps = [
            visual for visual in rollers
            if visual.attrib['name'].endswith('_cap')
        ]

        assert len(bodies) == 9
        assert len(caps) == 18
        assert all(body.find('geometry/cylinder') is not None for body in bodies)
        assert all(cap.find('geometry/sphere') is not None for cap in caps)

        first_rpy = tuple(
            float(value) for value in bodies[0].find('origin').attrib['rpy'].split()
        )
        assert math.isclose(first_rpy[0], roll, abs_tol=1e-12)


def test_gazebo_contact_profile_has_constant_radius_and_chassis_friction():
    """Reduced-order physics keeps the radius and diagonal free directions."""
    robot, _ = _expanded_robot(mecanum_contact='true')
    links = {link.attrib['name']: link for link in robot.findall('link')}
    joints = {joint.attrib['name']: joint for joint in robot.findall('joint')}

    assert not any('_roller_' in name for name in links)
    assert not any('_roller_' in name for name in joints)
    expected_directions = {
        'front_left': '1 -1 0', 'front_right': '1 1 0',
        'rear_left': '1 1 0', 'rear_right': '1 -1 0',
    }

    for prefix in ('front_left', 'front_right', 'rear_left', 'rear_right'):
        wheel = links[f'{prefix}_wheel']
        wheel_mass = float(wheel.find('inertial/mass').attrib['value'])
        assert math.isclose(wheel_mass, 0.4, abs_tol=1e-12)
        assert len(wheel.findall('collision')) == 1
        sphere = wheel.find('collision/geometry/sphere')
        assert sphere is not None and math.isclose(float(sphere.attrib['radius']), 0.0475)
        surface = robot.find(f"gazebo[@reference='{prefix}_wheel']/collision/surface/friction/ode")
        assert float(surface.find('mu').text) == 1.0
        assert float(surface.find('mu2').text) == 0.0
        direction = surface.find('fdir1')
        assert direction.text.strip() == expected_directions[prefix]
        assert direction.attrib['{http://gazebosim.org/schema}expressed_in'] == 'base_footprint'

    masses = [
        float(item.attrib['value']) for item in robot.findall('.//inertial/mass')
    ]
    assert math.isclose(sum(masses), 50.25, abs_tol=1e-9)


def test_urdf_to_sdf_preserves_mecanum_friction_reference():
    """Dropping expressed_in would make friction rotate with the wheel."""
    _, xml = _expanded_robot(mecanum_contact='true')
    with tempfile.NamedTemporaryFile(suffix='.urdf', mode='w') as model:
        model.write(xml)
        model.flush()
        result = subprocess.run(['gz', 'sdf', '-p', model.name],
                                check=True, capture_output=True, text=True)
    sdf = ET.fromstring(result.stdout)
    assert sdf.find("model/link[@name='base_footprint']") is not None
    for prefix in ('front_left', 'front_right', 'rear_left', 'rear_right'):
        friction = sdf.find(f"model/link[@name='{prefix}_wheel']/collision/surface/friction/ode")
        assert friction is not None
        assert friction.find('fdir1').attrib['{http://gazebosim.org/schema}expressed_in'] == 'base_footprint'
        assert float(friction.find('mu2').text) == 0.0


def test_model_motors_face_inward_and_cover_closes_opening():
    """Motor bodies point toward the center and the lid overlaps the CAD frame."""
    robot, _ = _expanded_robot()
    links = {link.attrib['name']: link for link in robot.findall('link')}
    joints = {joint.attrib['name']: joint for joint in robot.findall('joint')}

    for prefix, side in {
        'front_left': 1.0,
        'front_right': -1.0,
        'rear_left': 1.0,
        'rear_right': -1.0,
    }.items():
        motor_link = links[f'{prefix}_motor_link']
        motor_joint = joints[f'{prefix}_motor_mount_joint']
        assert motor_joint.attrib['type'] == 'fixed'
        assert motor_joint.find('parent').attrib['link'] == 'base_link'

        body = motor_link.find(f"visual[@name='{prefix}_motor_body']")
        body_y = float(body.find('origin').attrib['xyz'].split()[1])
        assert body_y * side < 0.0
        assert body.find('geometry/cylinder') is not None

    cover = links['top_cover_link']
    panel = cover.find("visual[@name='top_cover_panel']")
    panel_size = tuple(
        float(value) for value in panel.find('geometry/box').attrib['size'].split()
    )
    assert panel_size == (0.54, 0.54, 0.003)
    assert panel_size[0] > 0.48
    assert panel_size[1] > 0.48
    assert len(cover.findall('visual')) == 5

    cover_z = float(
        joints['top_cover_joint'].find('origin').attrib['xyz'].split()[2]
    )
    assert math.isclose(cover_z - panel_size[2] / 2.0, 0.3000125)


def test_model_collisions_are_primitive_and_bounded():
    """High-detail CAD meshes must never enter the physics collision model."""
    robot, _ = _expanded_robot()
    collisions = robot.findall('.//collision')
    assert len(collisions) == 9
    assert all(collision.find('.//mesh') is None for collision in collisions)

    links = {link.attrib['name']: link for link in robot.findall('link')}
    base_size = tuple(
        float(value)
        for value in links['base_link']
        .find('collision/geometry/box')
        .attrib['size']
        .split()
    )
    assert base_size == (0.6000301514, 0.6000179443, 0.4369125366)


def test_model_wheels_follow_rep103_and_touch_the_floor():
    """Wheel frames must be centered, semantic and use the ROS lateral axis."""
    robot, _ = _expanded_robot()
    joints = {joint.attrib['name']: joint for joint in robot.findall('joint')}
    links = {link.attrib['name']: link for link in robot.findall('link')}
    expected_xy = {
        'front_left_wheel_joint': (0.2265, 0.2740285),
        'front_right_wheel_joint': (0.2265, -0.2740600),
        'rear_left_wheel_joint': (-0.2265, 0.2740570),
        'rear_right_wheel_joint': (-0.2265, -0.2740600),
    }

    base_height = float(
        joints['base_footprint_joint'].find('origin').attrib['xyz'].split()[2]
    )
    for joint_name, expected in expected_xy.items():
        joint = joints[joint_name]
        xyz = tuple(float(value) for value in joint.find('origin').attrib['xyz'].split())
        assert xyz[:2] == expected
        assert xyz[2] == -0.1169
        assert joint.find('axis').attrib['xyz'] == '0 1 0'

        wheel_link = links[joint.find('child').attrib['link']]
        radius = float(
            wheel_link.find('collision/geometry/cylinder').attrib['radius']
        )
        assert math.isclose(base_height + xyz[2] - radius, 0.0, abs_tol=1e-9)


def test_model_mass_uses_the_historical_provisional_baseline():
    """Rejected CAD masses must not leak back into the simulation baseline."""
    robot, _ = _expanded_robot()
    inertials = robot.findall('.//inertial')
    masses = [float(inertial.find('mass').attrib['value']) for inertial in inertials]

    assert len(inertials) == 7
    assert masses.count(45.2) == 1
    assert masses.count(0.4) == 4
    assert masses.count(0.45) == 1
    assert masses.count(3.0) == 1
    assert math.isclose(sum(masses), 50.25, abs_tol=1e-9)
    assert all(_positive_definite(inertial.find('inertia')) for inertial in inertials)

    # Values from both flawed CAD exports are forbidden in the model.
    assert not any(math.isclose(mass, 81.1072911848) for mass in masses)
    assert not any(math.isclose(mass, 85.5400400658) for mass in masses)


def test_model_payload_is_optional_and_adds_declared_mass():
    """A positive payload mapping must create one centered massive body."""
    empty_robot, _ = _expanded_robot()
    loaded_robot, _ = _expanded_robot(payload_mass=20.0)

    assert empty_robot.find("link[@name='payload_link']") is None
    payload = loaded_robot.find("link[@name='payload_link']")
    payload_joint = loaded_robot.find("joint[@name='payload_joint']")
    assert payload is not None
    assert payload_joint is not None
    assert float(payload.find('inertial/mass').attrib['value']) == 20.0
    assert payload.find('collision/geometry/box') is not None
    assert _positive_definite(payload.find('inertial/inertia'))

    payload_xyz = tuple(
        float(value)
        for value in payload_joint.find('origin').attrib['xyz'].split()
    )
    assert payload_xyz[:2] == (0.0, 0.0)

    loaded_mass = sum(
        float(mass.attrib['value'])
        for mass in loaded_robot.findall('.//inertial/mass')
    )
    assert math.isclose(loaded_mass, 70.25, abs_tol=1e-9)


def test_model_stays_neutral_and_is_used_by_the_canonical_wrapper():
    """The mechanical layer stays neutral and feeds the canonical model."""
    robot, _ = _expanded_robot()
    assert robot.findall('.//gazebo') == []
    assert robot.findall('.//ros2_control') == []

    canonical_source = CANONICAL_FILE.read_text(encoding='utf-8')
    assert 'urdf/model/mechanical.urdf.xacro' in canonical_source
