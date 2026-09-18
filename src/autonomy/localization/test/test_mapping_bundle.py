"""Offline tests for export validation and protection against overwriting."""

import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import pytest
import yaml


ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location('bundle', ROOT / 'scripts/save_mapping_bundle.py')
BUNDLE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUNDLE)


def test_approved_simulation_bundle_integrity():
    """Published raster and lossless graph archives must match the acceptance record."""
    workspace = ROOT.parents[2]
    output = workspace / 'maps/factory_floor/sim-v001'
    manifest = json.loads((output / 'manifest.json').read_text())
    assert manifest['approval'] == 'SIMULATION_ONLY'
    assert manifest['profile'] == 'sim'
    assert manifest['environment'] == 'factory_floor-sim'
    assert manifest['version'] == 'sim-v001'
    assert manifest['grid'] == BUNDLE.validate_map(output / 'map.yaml')
    for name, checksum in manifest['files'].items():
        assert BUNDLE.digest(output / name) == checksum
    for name, checksum in manifest['uncompressed_graph_sha256'].items():
        with gzip.open(output / (name + '.gz'), 'rb') as stream:
            assert hashlib.sha256(stream.read()).hexdigest() == checksum
    assert BUNDLE.digest(output / 'slam_mapping.yaml') == manifest['slam_config_sha256']
    assert BUNDLE.digest(output / 'slam_scan_filter.yaml') == manifest['scan_filter_config_sha256']
    for evidence in manifest['acceptance']['summaries']:
        summary = json.loads((workspace / evidence).read_text())
        assert summary['result'] == 'PASS'
        assert summary['tf_authorities_unique'] and summary['reload_cells_equal']
        assert len(summary['loops']) == 2


@pytest.fixture
def grid(tmp_path):
    config = dict(image='map.pgm', resolution=0.05, origin=[-2.0, -3.0, 0.0],
                  negate=0, mode='trinary', occupied_thresh=0.65, free_thresh=0.25)
    (tmp_path / 'map.pgm').write_bytes(b'P5\n# test\n2 2\n255\n' + bytes([0, 254, 128, 254]))
    path = tmp_path / 'map.yaml'
    path.write_text(yaml.safe_dump(config))
    return path, config


def test_complete_portable_grid_is_accepted(grid):
    result = BUNDLE.validate_map(grid[0])
    assert (result['width'], result['height'], result['resolution']) == (2, 2, 0.05)
    assert result['cell_counts'] == dict(free=2, occupied=1)


@pytest.mark.parametrize('key,value', [
    ('resolution', 0), ('resolution', float('nan')), ('origin', [0, 0]),
    ('origin', [0, 0, float('inf')]), ('image', '/tmp/map.pgm'),
    ('image', '../map.pgm'), ('occupied_thresh', 0.1), ('free_thresh', -0.1),
    ('negate', 3), ('mode', 'raw'),
])
def test_invalid_metadata_is_rejected(grid, key, value):
    path, config = grid
    config[key] = value
    path.write_text(yaml.safe_dump(config))
    with pytest.raises(ValueError):
        BUNDLE.validate_map(path)


@pytest.mark.parametrize('pixels', [b'\x00', b'\xfe' * 4, b'\x00' * 4, b'\x80' * 4])
def test_truncated_or_uninformative_raster_is_rejected(grid, pixels):
    path, _ = grid
    path.with_suffix('.pgm').write_bytes(b'P5\n2 2\n255\n' + pixels)
    with pytest.raises(ValueError):
        BUNDLE.validate_map(path)


def test_export_never_overwrites_a_bundle(tmp_path, monkeypatch):
    world = tmp_path / 'world.sdf'
    config = tmp_path / 'slam.yaml'
    world.write_text('<sdf/>')
    config.write_bytes((ROOT / 'config/slam_mapping.yaml').read_bytes())
    (tmp_path / 'slam_scan_filter.yaml').write_bytes((ROOT / 'config/slam_scan_filter.yaml').read_bytes())
    output = tmp_path / 'existing'
    output.mkdir()
    marker = output / 'manifest.json'
    marker.write_text('keep')
    monkeypatch.setattr(BUNDLE, 'command_output', lambda *_: 'test')
    with pytest.raises(ValueError, match='already exists'):
        BUNDLE.export_bundle(output, 'v1', 'factory_floor', world, config, tmp_path)
    assert marker.read_text() == 'keep'


@pytest.mark.parametrize('version', ['../bad', '', 'a/b', ';command', 'a' * 81])
def test_export_rejects_unsafe_versions_before_any_io(tmp_path, version):
    with pytest.raises(ValueError, match='identifier'):
        BUNDLE.export_bundle(tmp_path / 'export', version, 'sim', 'missing', 'missing', tmp_path)
    assert not (tmp_path / 'export').exists()


@pytest.fixture
def fake_services(tmp_path, monkeypatch):
    """Exercise finite export orchestration without ROS/DDS or external nodes."""
    config = tmp_path / 'slam.yaml'
    config.write_bytes((ROOT / 'config/slam_mapping.yaml').read_bytes())
    (tmp_path / 'slam_scan_filter.yaml').write_bytes((ROOT / 'config/slam_scan_filter.yaml').read_bytes())
    world = tmp_path / 'world.sdf'
    world.write_text('<sdf/>')
    p = yaml.safe_load(config.read_text())['slam_toolbox']['ros__parameters']
    state = dict(serialization_result=0, use_sim_time=True, timeout=False, destroyed=False)

    class Future:
        def __init__(self, value):
            self.value = value

        def done(self):
            return not state['timeout']

        def result(self):
            return self.value

    class Client:
        def __init__(self, name):
            self.name = name

        def wait_for_service(self, **_):
            return True

        def call_async(self, request):
            if self.name.endswith('get_parameters'):
                values = []
                for name in request.names:
                    value = state['use_sim_time'] if name == 'use_sim_time' else p[name]
                    kind = 1 if isinstance(value, bool) else 3 if isinstance(value, float) else 4
                    values.append(SimpleNamespace(type=kind, bool_value=value, integer_value=0,
                                                  double_value=value, string_value=value))
                return Future(SimpleNamespace(values=values))
            for suffix in ('.posegraph', '.data'):
                Path(request.filename).with_suffix(suffix).write_bytes(b'graph')
            return Future(SimpleNamespace(result=state['serialization_result']))

    class Node:
        def __init__(self, *_):
            pass

        def create_client(self, _, name):
            return Client(name)

        def destroy_node(self):
            state['destroyed'] = True

    rclpy = ModuleType('rclpy')
    rclpy.init = rclpy.try_shutdown = lambda: None
    rclpy.spin_until_future_complete = lambda *_, **__: None
    node_module = ModuleType('rclpy.node')
    node_module.Node = Node
    services = ModuleType('slam_toolbox.srv')
    services.SerializePoseGraph = SimpleNamespace(Request=SimpleNamespace)
    params = ModuleType('rcl_interfaces.srv')
    params.GetParameters = SimpleNamespace(Request=SimpleNamespace)
    for name, module in [('rclpy', rclpy), ('rclpy.node', node_module),
                         ('slam_toolbox', ModuleType('slam_toolbox')),
                         ('slam_toolbox.srv', services),
                         ('rcl_interfaces', ModuleType('rcl_interfaces')),
                         ('rcl_interfaces.srv', params)]:
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(BUNDLE, 'command_output', lambda cmd, **_: '' if '--porcelain' in cmd else 'test-revision')

    def save(command, **_):
        assert command[command.index('-t') + 1] == '/map'
        assert command[command.index('--mode') + 1] == 'trinary'
        prefix = Path(command[command.index('-f') + 1])
        prefix.with_suffix('.yaml').write_text(yaml.safe_dump(dict(
            image='map.pgm', resolution=0.05, origin=[0, 0, 0], negate=0,
            free_thresh=0.196, occupied_thresh=0.65, mode='trinary')))
        prefix.with_suffix('.pgm').write_bytes(b'P5\n2 2\n255\n' + bytes([0, 254, 205, 254]))

    monkeypatch.setattr(BUNDLE.subprocess, 'run', save)
    return state, config, world


def test_export_records_complete_unapproved_bundle_and_hashes(tmp_path, fake_services):
    state, config, world = fake_services
    output = tmp_path / 'export'
    result = BUNDLE.export_bundle(output, 'v1', 'factory-sim', world, config, tmp_path)
    assert result['approval'] == 'UNAPPROVED' and result['profile'] == 'sim'
    assert result['source_commit'] == 'test-revision' and not result['source_dirty']
    assert result['world_sha256'] == BUNDLE.digest(world)
    assert result['slam_config_sha256'] == BUNDLE.digest(config)
    assert result['scan_filter_config_sha256'] == BUNDLE.digest(output / 'slam_scan_filter.yaml')
    assert result['grid']['cell_counts'] == dict(free=2, occupied=1)
    assert len(result['files']) == 4
    assert all(BUNDLE.digest(output / name) == value for name, value in result['files'].items())
    assert json.loads((output / 'manifest.json').read_text()) == result
    assert state['destroyed']


@pytest.mark.parametrize('fault', ['serialization', 'physical_clock', 'parameter_timeout'])
def test_failed_export_never_creates_success_manifest(tmp_path, fake_services, fault):
    state, config, world = fake_services
    if fault == 'serialization':
        state['serialization_result'] = 255
    elif fault == 'physical_clock':
        state['use_sim_time'] = False
    else:
        state['timeout'] = True
    output = tmp_path / 'failed'
    with pytest.raises(RuntimeError):
        BUNDLE.export_bundle(output, 'v1', 'factory-sim', world, config, tmp_path)
    assert not (output / 'manifest.json').exists()
    assert state['destroyed']
    if fault != 'serialization':
        assert not output.exists()
