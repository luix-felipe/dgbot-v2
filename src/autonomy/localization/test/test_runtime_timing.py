"""Pure harness tests: no DDS, Gazebo, sleeps or changed dynamics tolerances."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    'runtime_timing', Path(__file__).parents[1] / 'validation/runtime_timing.py')
timing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(timing)


def test_budget_from_unchanged_profile():
    assert timing.motion_simulation_budget(8, 2, 1.5, 1.0, 0.5, 20.0) == pytest.approx(52.4)


@pytest.mark.parametrize('index,value', [(0, 0), (1, 1.5), (2, -1), (3, float('nan')),
                                        (4, True), (5, float('inf'))])
def test_invalid_motion_budget(index, value):
    args = [8, 2, 1.5, 1.0, 0.5, 20.0]
    args[index] = value
    with pytest.raises(ValueError):
        timing.motion_simulation_budget(*args)


def test_slow_progress_does_not_expire_by_sim_time():
    deadline = timing.SimulationDeadline(1, 1, 52.4)
    for elapsed in range(1, 161):
        deadline.check(1 + elapsed * 0.3, 1 + elapsed)
    assert deadline.metrics()['elapsed_wall_s'] == 160
    assert deadline.metrics()['observed_real_time_factor'] == pytest.approx(0.3)


def test_frozen_clock_fails_even_below_total_budget():
    deadline = timing.SimulationDeadline(1, 1, 52.4)
    deadline.check(2, 2)
    with pytest.raises(AssertionError, match='stalled'):
        deadline.check(2, 12.1)


def test_advancing_clock_still_has_hard_wall_deadline():
    deadline = timing.SimulationDeadline(1, 1, 52.4, wall_budget=20)
    deadline.check(2, 10)
    deadline.check(3, 19)
    with pytest.raises(AssertionError, match='hard wall'):
        deadline.check(4, 21.1)


def test_unfinished_trajectory_expires_in_simulated_time():
    deadline = timing.SimulationDeadline(1, 1, 52.4)
    with pytest.raises(AssertionError, match='simulation budget'):
        deadline.check(54, 2)


@pytest.mark.parametrize('sim,wall', [(0.9, 2), (2, 0.9), (float('nan'), 2)])
def test_clock_regression_and_invalid_clock_fail(sim, wall):
    deadline = timing.SimulationDeadline(1, 1, 52.4)
    with pytest.raises(AssertionError, match='clock'):
        deadline.check(sim, wall)


@pytest.mark.parametrize('budget', [0, -1, float('nan'), True])
def test_invalid_deadline(budget):
    with pytest.raises(ValueError):
        timing.SimulationDeadline(1, 1, budget)
