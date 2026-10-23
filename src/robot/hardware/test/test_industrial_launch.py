"""Pure preflight tests: these never create sockets or launch a PLC client."""
import importlib.util
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location('industrial_launch', ROOT/'launch/industrial_readonly.launch.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def defaults():
    return dict(transport='mock_tcp', map_file='', config_file='', host='', port='',
                unit_id='1', allow_physical_reads='false', start_mock='true')


def test_mock_is_loopback_only_and_wall_clock():
    settings, start_mock = MODULE._resolve(defaults(), ROOT)
    assert settings['host'] == '127.0.0.1' and settings['port'] == 15020
    assert settings['use_sim_time'] is False and start_mock
    assert settings['allow_physical_reads'] is False


@pytest.mark.parametrize('mutation', [
    {'transport': 'real'}, {'transport': 'hybrid'}, {'transport': 'physical_tcp'},
    {'host': '192.0.2.1'}, {'host': 'localhost'}, {'port': '0'}, {'port': '502'}, {'port': '65536'},
    {'unit_id': '-1'}, {'allow_physical_reads': 'true'}, {'start_mock': 'yes'},
    {'map_file': '/no/such/map.yaml'},
    {'transport': 'physical_tcp', 'allow_physical_reads': 'true', 'start_mock': 'false',
     'map_file': str(ROOT/'config/industrial_mock_map.yaml'), 'host': '127.0.0.1', 'port': '15020'},
])
def test_unsafe_selection_rejected(mutation):
    values = defaults()
    values.update(mutation)
    with pytest.raises((RuntimeError, ValueError)):
        MODULE._resolve(values, ROOT)


@pytest.mark.parametrize('mutation', [
    {'use_sim_time': True}, {'poll_hz': float('nan')}, {'response_timeout': 0},
    {'allow_writes': True}, {'heartbeat_timeout': False}, {'policy_kind': 'physical'},
])
def test_invalid_policy_rejected(tmp_path, mutation):
    policy = yaml.safe_load((ROOT/'config/industrial_readonly.yaml').read_text())
    policy['plc_monitor']['ros__parameters'].update(mutation)
    path = tmp_path/'policy.yaml'
    path.write_text(yaml.safe_dump(policy))
    values = defaults()
    values['config_file'] = str(path)
    with pytest.raises(RuntimeError):
        MODULE._resolve(values, ROOT)


def test_runtime_has_no_actuation_publishers_or_enable_clients():
    source = (ROOT/'src/plc_monitor.cpp').read_text()
    assert 'create_publisher<diagnostic_msgs::msg::DiagnosticArray>' in source
    assert 'create_client' not in source
    assert 'create_subscription' not in source
    transport = (ROOT/'src/industrial_transport.cpp').read_text()
    assert 'modbus_write' not in transport and 'modbus_send_raw_request' not in transport
    assert 'modbus_read_registers' in transport and 'modbus_read_input_registers' in transport
