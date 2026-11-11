"""Explicit fixture composition; never switches an autonomy profile to hardware."""

import math
from pathlib import Path

import yaml

from dgbot_sensors.bench import preflight


def reject_physical_autonomy(_context=None, mode='navigation'):
    raise RuntimeError(f'{mode}_real blocked: physical traction/supervisor gates of Sprint 13 '
                       'and sensor/calibration gates of Sprint 14 remain pending; '
                       'Sprint 15 offline acceptance cannot authorize hardware or movement.')


def load_policy(filename):
    path = Path(filename)
    if not path.is_file() or path.stat().st_size > 65536:
        raise RuntimeError('An existing bounded offline autonomy policy is required')
    document = yaml.safe_load(path.read_text())
    guard = {'max_acquisition_age', 'max_arrival_gap', 'future_tolerance', 'lease_timeout',
             'command_timeout', 'max_linear_speed', 'max_angular_speed'}
    mission = {'goal_timeout', 'mission_timeout', 'ready_timeout'}
    fixed = {'source_mode', 'profile_id', 'use_sim_time'}
    if not isinstance(document, dict) or set(document) != {'offline_navigation_guard', 'offline_mission_runner'}:
        raise RuntimeError('Explicit fixture guard and mission policy required')
    for node, expected in [('offline_navigation_guard', guard), ('offline_mission_runner', mission)]:
        params = document[node]
        if not isinstance(params, dict) or set(params) != expected | fixed or \
                params['source_mode'] != 'fixture' or params['profile_id'] != 'synthetic-autonomy-v1' or \
                params['use_sim_time'] is not False:
            raise RuntimeError('Only system-time synthetic autonomy is implemented; no physical/replay fallback')
        for name in expected:
            value = params[name]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise RuntimeError(f'Invalid offline autonomy parameter: {name}')
            params[name] = float(value)
    p = document['offline_navigation_guard']
    maximum = {'max_acquisition_age': 5, 'max_arrival_gap': 5, 'future_tolerance': 0.1,
               'lease_timeout': 2, 'command_timeout': 1, 'max_linear_speed': 1, 'max_angular_speed': 2}
    if any(p[name] > value for name, value in maximum.items()):
        raise RuntimeError('Unbounded synthetic guard policy')
    p = document['offline_mission_runner']
    if p['goal_timeout'] > 60 or not p['goal_timeout'] <= p['mission_timeout'] <= 300 or p['ready_timeout'] > 2:
        raise RuntimeError('Unbounded synthetic mission policy')
    return document
