"""Profile policy tests: reject unsafe combinations before starting processes."""

from pathlib import Path
import pytest
import yaml

from dgbot_bringup.profiles import TARGETS, load_policy, validate_selection

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize('mode,backend', list(TARGETS))
def test_implemented_profile_has_explicit_clock(mode, backend):
    validate_selection(mode, backend)
    policy = load_policy(ROOT/'config'/f'{backend}.yaml', backend)
    assert policy['use_sim_time'] is (backend == 'sim')


@pytest.mark.parametrize('mode,backend', [
    ('base', 'real'), ('navigation', 'real'), ('sim', 'hybrid'),
    ('navigation', 'mock'), ('slam', 'mock'), ('description', 'sim'),
    ('unknown', 'sim'), ('base', 'unknown'),
])
def test_no_implicit_backend_fallback(mode, backend):
    with pytest.raises(RuntimeError, match='Unsupported bringup'):
        validate_selection(mode, backend)


@pytest.mark.parametrize('mutation', [
    {'backend': 'real'}, {'use_sim_time': True}, {'startup_timeout': -1},
    {'input_timeout': float('nan')}, {'shutdown_timeout': False},
    {'unknown': 3},
])
def test_invalid_policy_rejected(tmp_path, mutation):
    policy = yaml.safe_load((ROOT/'config/mock.yaml').read_text())
    policy.update(mutation)
    path = tmp_path/'profile.yaml'
    path.write_text(yaml.safe_dump(policy))
    with pytest.raises(RuntimeError):
        load_policy(path, 'mock')


def test_missing_profile_rejected(tmp_path):
    with pytest.raises(RuntimeError, match='missing'):
        load_policy(tmp_path/'missing.yaml', 'mock')


def test_integer_timeouts_are_normalized_for_cpp_parameters(tmp_path):
    policy = yaml.safe_load((ROOT/'config/mock.yaml').read_text())
    policy['startup_timeout'] = 30
    path = tmp_path/'profile.yaml'
    path.write_text(yaml.safe_dump(policy))
    assert type(load_policy(path, 'mock')['startup_timeout']) is float
