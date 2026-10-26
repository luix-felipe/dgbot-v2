"""Cross-package geometry checks against expanded URDF, not copied CAD numbers."""

from copy import deepcopy
from itertools import product
import math
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

import pytest
import yaml


ROOT = Path(__file__).parents[1]
NAV_CONFIG = ROOT.parents[1] / 'autonomy/navigation/config/nav2_sim.yaml'
WHEELS = ('front_left', 'front_right', 'rear_left', 'rear_right')


def transform(xyz=(0., 0., 0.), rpy=(0., 0., 0.)):
    roll, pitch, yaw = rpy
    cr, sr, cp, sp, cy, sy = (math.cos(roll), math.sin(roll), math.cos(pitch),
                              math.sin(pitch), math.cos(yaw), math.sin(yaw))
    return ((cy*cp, cy*sp*sr-sy*cr, cy*sp*cr+sy*sr, xyz[0]),
            (sy*cp, sy*sp*sr+cy*cr, sy*sp*cr-cy*sr, xyz[1]),
            (-sp, cp*sr, cp*cr, xyz[2]), (0., 0., 0., 1.))


def multiply(a, b):
    return tuple(tuple(sum(a[i][k]*b[k][j] for k in range(4))
                       for j in range(4)) for i in range(4))


def origin(element):
    node = element.find('origin')
    if node is None:
        return transform()
    return transform(*(tuple(map(float, node.get(name, '0 0 0').split()))
                       for name in ('xyz', 'rpy')))


def link_transforms(robot):
    """Zero-position collision envelope in the declared navigation body frame."""
    result = {'base_footprint': transform()}
    pending = list(robot.findall('joint'))
    while pending:
        progress = False
        for joint in pending[:]:
            parent = joint.find('parent').get('link')
            if parent in result:
                child = joint.find('child').get('link')
                assert child not in result, f'Duplicate parent for {child}'
                result[child] = multiply(result[parent], origin(joint))
                pending.remove(joint)
                progress = True
        assert progress, 'URDF contains an unreachable link or cycle'
    return result


def assert_controller_geometry(robot, parameters):
    positions, radii = [], []
    transforms = link_transforms(robot)
    for wheel in WHEELS:
        joint = robot.find(f"joint[@name='{wheel}_wheel_joint']")
        assert joint is not None
        child = joint.find('child').get('link')
        pose = transforms[child]
        positions.append((pose[0][3], pose[1][3]))
        shape = robot.find(f"link[@name='{child}']/collision/geometry/*")
        assert shape.tag in ('sphere', 'cylinder')
        radii.append(float(shape.get('radius')))
        assert parameters[f'{wheel}_wheel_command_joint_name'] == joint.get('name')
    # The reviewed CAD has slightly asymmetric lateral joint positions. The
    # official controller uses the mean half-track, rounded to micrometres.
    projection = sum(abs(x)+abs(y) for x, y in positions)/len(positions)
    configured = parameters['kinematics']
    assert all(math.isclose(r, configured['wheels_radius'], abs_tol=1e-9,
                            rel_tol=0.) for r in radii), 'Wheel radius differs from URDF'
    assert math.isclose(projection,
                        configured['sum_of_robot_center_projection_on_X_Y_axis'],
                        abs_tol=0.5e-6, rel_tol=0.), 'Controller projection differs from URDF'


def inside_polygon(point, polygon):
    x, y = point
    inside = False
    for (ax, ay), (bx, by) in zip(polygon, polygon[1:]+polygon[:1]):
        cross = (x-ax)*(by-ay)-(y-ay)*(bx-ax)
        if abs(cross) < 1e-10 and min(ax, bx)-1e-10 <= x <= max(ax, bx)+1e-10 \
                and min(ay, by)-1e-10 <= y <= max(ay, by)+1e-10:
            return True
        if (ay > y) != (by > y) and x < ax+(y-ay)*(bx-ax)/(by-ay):
            inside = not inside
    return inside


def assert_footprint_covers_collisions(robot, footprint):
    transforms = link_transforms(robot)
    assert len(footprint) >= 3
    edges = list(zip(footprint, footprint[1:]+footprint[:1]))
    area = sum(ax*by-bx*ay for (ax, ay), (bx, by) in edges)
    assert math.isfinite(area) and abs(area) > 1e-12, 'Footprint is degenerate'
    orientation = 1 if area > 0 else -1
    # Inside-corners imply inside-volume only for a convex footprint.
    assert all(orientation*((bx-ax)*(y-ay)-(by-ay)*(x-ax)) >= -1e-10
               for (ax, ay), (bx, by) in edges for x, y in footprint), \
        'Footprint must be convex for collision-envelope validation'
    for link in robot.findall('link'):
        for collision in link.findall('collision'):
            shape = collision.find('geometry/*')
            if shape.tag == 'box':
                half = [float(v)/2 for v in shape.get('size').split()]
            elif shape.tag == 'sphere':
                half = [float(shape.get('radius'))]*3
            elif shape.tag == 'cylinder':
                half = [float(shape.get('radius'))]*2+[float(shape.get('length'))/2]
            else:
                raise AssertionError(f'Unsupported collision geometry: {shape.tag}')
            pose = multiply(transforms[link.get('name')], origin(collision))
            # Conservative projected bounding boxes; visual meshes do not
            # establish collision geometry or the physical robot's envelope.
            for signs in product((-1, 1), repeat=3):
                corner = [sign*extent for sign, extent in zip(signs, half)]+[1.]
                point = [sum(pose[i][k]*corner[k] for k in range(4)) for i in (0, 1)]
                assert inside_polygon(point, footprint), \
                    f"Footprint does not cover {link.get('name')}: {point}"


@pytest.fixture(scope='module')
def geometry():
    expanded = subprocess.run(
        ['xacro', str(ROOT/'urdf/dgbot_sim.urdf.xacro'), 'mecanum_contact:=true'],
        check=True, capture_output=True, text=True)
    controller = yaml.safe_load((ROOT/'config/controllers.yaml').read_text())
    navigation = yaml.safe_load(NAV_CONFIG.read_text())
    return ET.fromstring(expanded.stdout), controller['mecanum_drive_controller'][
        'ros__parameters'], navigation


def test_controller_matches_expanded_urdf(geometry):
    robot, controller, _ = geometry
    assert_controller_geometry(robot, controller)


def test_both_costmaps_cover_expanded_collision_envelope(geometry):
    robot, _, navigation = geometry
    for name in ('local_costmap', 'global_costmap'):
        parameters = navigation[name][name]['ros__parameters']
        assert parameters['robot_base_frame'] == 'base_footprint'
        assert_footprint_covers_collisions(robot, yaml.safe_load(parameters['footprint']))


@pytest.mark.parametrize('changed', ['radius', 'joint_position', 'joint_name'])
def test_geometry_drift_is_detected(geometry, changed):
    robot, controller, _ = geometry
    robot = deepcopy(robot)
    if changed == 'radius':
        robot.find("link[@name='front_left_wheel']/collision/geometry/sphere").set(
            'radius', '0.06')
    elif changed == 'joint_position':
        robot.find("joint[@name='front_left_wheel_joint']/origin").set('xyz', '0.3 0.3 0')
    else:
        robot.find("joint[@name='front_left_wheel_joint']").set('name', 'renamed_joint')
    with pytest.raises(AssertionError):
        assert_controller_geometry(robot, controller)


def test_invalid_footprint_is_detected(geometry):
    robot, _, _ = geometry
    for footprint in (
            [[-.1, -.1], [.1, -.1], [.1, .1], [-.1, .1]],
            [[-.4, -.4], [.4, -.4], [0, 0], [.4, .4], [-.4, .4]],
            [[0, 0], [0, 0], [0, 0]]):
        with pytest.raises(AssertionError, match='Footprint'):
            assert_footprint_covers_collisions(robot, footprint)
