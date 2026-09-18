"""Offline regressions of the finite runtime-test orchestrator (no DDS init)."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest
from rclpy.time import Time


spec = importlib.util.spec_from_file_location(
    'mapping_runner', Path(__file__).parents[1] / 'validation/test_mapping_runtime.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


@pytest.mark.parametrize('vx,vy', [(0, 0), (-0.15, 0), (0, 0.15)])
def test_command_components_are_rosidl_floats(vx, vy):
    messages = []
    probe = SimpleNamespace(get_clock=lambda: SimpleNamespace(now=lambda: Time(seconds=1)),
                            command=SimpleNamespace(publish=messages.append))
    runner.Probe.send(probe, vx, vy)
    command = messages[0]
    assert type(command.twist.linear.x) is float
    assert type(command.twist.linear.y) is float
    assert command.header.frame_id == 'base_footprint'
    assert command.header.stamp.sec == 1


def test_optimizer_report_is_not_inferred_from_configuration():
    assert runner.optimizer_costs('do_loop_closing: true') == []
    assert runner.optimizer_costs('Cost:\nInitial 1.23e+02\nFinal 9.8e+01\nTermination: CONVERGENCE') == [
        dict(initial_cost=123.0, final_cost=98.0)]


@pytest.mark.parametrize('cell_x,on_surface', [(7.90, True), (5.0, False)])
def test_surface_metric_detects_spurious_occupied_cells(cell_x, on_surface):
    position = SimpleNamespace(x=0.0, y=0.0)
    quaternion = SimpleNamespace(x=0.0, y=0.0, z=0.0, w=1.0)
    origin = SimpleNamespace(position=SimpleNamespace(x=cell_x, y=-0.025), orientation=quaternion)
    grid = SimpleNamespace(data=[100], info=SimpleNamespace(
        width=1, height=1, resolution=0.05, origin=origin))
    tf = SimpleNamespace(transform=SimpleNamespace(translation=position, rotation=quaternion))
    truth = SimpleNamespace(pose=SimpleNamespace(pose=SimpleNamespace(
        position=position, orientation=quaternion)))
    world = Path(__file__).resolve().parents[3] / 'robot/description/worlds/factory_floor.sdf'
    metrics = runner.map_surface_metrics(grid, world, tf, truth)
    assert (metrics['surface_error_p95_m'] < 0.15) is on_surface
    assert metrics['surface_outlier_fraction'] == (0.0 if on_surface else 1.0)
