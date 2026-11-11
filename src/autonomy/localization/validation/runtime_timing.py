"""Offline harness budgets: simulation progress is not elapsed host time.

Only used by tests, never by a controller or a robot watchdog. Slower rendering
does not relax simulated dynamics limits; frozen clocks still fail promptly.
"""

import math


def motion_simulation_budget(cases, repetitions, settle, motion, stop, rate):
    values = (cases, repetitions, settle, motion, stop, rate)
    if any(isinstance(v, bool) or not math.isfinite(v) or v <= 0 for v in values):
        raise ValueError('Positive finite trajectory budget inputs required')
    if int(cases) != cases or int(repetitions) != repetitions:
        raise ValueError('Integral case and repetition counts required')
    # Three timer transitions/case plus a two-second startup/completion margin.
    # The validator still enforces stop/settle and accuracy limits independently.
    return cases * repetitions * (settle + motion + stop + 3 / rate) + 2


class SimulationDeadline:
    def __init__(self, sim_now, wall_now, sim_budget, wall_budget=240.0, stall_budget=10.0):
        values = (sim_now, wall_now, sim_budget, wall_budget, stall_budget)
        if any(isinstance(v, bool) or not math.isfinite(v) or v <= 0 for v in values):
            raise ValueError('Positive finite clocks and budgets required')
        self.sim_start = self.sim_last = sim_now
        self.wall_start = self.wall_last = self.progress_wall = wall_now
        self.sim_budget, self.wall_budget, self.stall_budget = sim_budget, wall_budget, stall_budget

    def check(self, sim_now, wall_now):
        if not math.isfinite(sim_now) or not math.isfinite(wall_now):
            raise AssertionError('Invalid simulation/harness clock')
        if wall_now < self.wall_last or sim_now < self.sim_last:
            raise AssertionError('Simulation/harness clock regressed')
        if sim_now > self.sim_last:
            self.progress_wall = wall_now
        self.sim_last, self.wall_last = sim_now, wall_now
        if wall_now - self.progress_wall > self.stall_budget:
            raise AssertionError('Simulation clock stalled')
        if wall_now - self.wall_start > self.wall_budget:
            raise AssertionError('Harness hard wall deadline exceeded')
        if sim_now - self.sim_start > self.sim_budget:
            raise AssertionError('Trajectory simulation budget exceeded')

    def metrics(self):
        wall = self.wall_last - self.wall_start
        simulated = self.sim_last - self.sim_start
        return {'elapsed_wall_s': wall, 'elapsed_sim_s': simulated,
                'observed_real_time_factor': simulated / wall if wall else None,
                'sim_budget_s': self.sim_budget, 'wall_budget_s': self.wall_budget,
                'stall_budget_s': self.stall_budget}
