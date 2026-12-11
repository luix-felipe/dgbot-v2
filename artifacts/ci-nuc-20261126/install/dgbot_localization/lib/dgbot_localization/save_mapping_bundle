#!/usr/bin/env python3
"""One-shot evidence/export tool, not a production runtime robot node."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

import yaml


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_map(path):
    """Validate portable YAML and a complete 8-bit P5 raster before approval."""
    path = Path(path)
    config = yaml.safe_load(path.read_text())
    if not isinstance(config, dict):
        raise ValueError('Map YAML must be a mapping')
    resolution = config.get('resolution')
    origin = config.get('origin')
    if not isinstance(resolution, (int, float)) or not math.isfinite(resolution) or resolution <= 0:
        raise ValueError('Invalid map resolution')
    if not isinstance(origin, list) or len(origin) != 3 or not all(
            isinstance(v, (int, float)) and math.isfinite(v) for v in origin):
        raise ValueError('Invalid map origin')
    free, occupied = config.get('free_thresh'), config.get('occupied_thresh')
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (free, occupied)):
        raise ValueError('Invalid thresholds')
    if not 0 <= free < occupied <= 1 or config.get('negate') not in (0, 1):
        raise ValueError('Invalid thresholds or negate')
    if config.get('mode', 'trinary') != 'trinary':
        raise ValueError('This bundle expects trinary maps')
    image = config.get('image')
    if not isinstance(image, str) or Path(image).is_absolute():
        raise ValueError('Map image must be a portable relative path')
    image_path = (path.parent / image).resolve()
    if image_path.parent != path.parent.resolve():
        raise ValueError('Map raster must belong to the bundle')
    raw = image_path.read_bytes()
    # PGM comments are allowed between header tokens; do not strip raster bytes.
    token = rb'(?:\s|#[^\r\n]*(?:\r?\n))+'
    header = re.match(rb'P5' + token + rb'(\d+)' + token + rb'(\d+)' + token + rb'(\d+)(?:\r\n|\s)', raw)
    if header is None:
        raise ValueError('Expected a P5 PGM raster')
    width, height, maximum = map(int, header.groups())
    if width <= 0 or height <= 0 or maximum != 255 or len(raw) - header.end() != width * height:
        raise ValueError('Invalid/truncated PGM raster')
    pixels = raw[header.end():]
    counts = {
        'free': sum(p / 255 >= 1 - free if not config['negate'] else p / 255 <= free for p in pixels),
        'occupied': sum(p / 255 <= 1 - occupied if not config['negate'] else p / 255 >= occupied for p in pixels),
    }
    if not counts['free'] or not counts['occupied']:
        raise ValueError('Map must contain both free and occupied cells')
    return dict(resolution=resolution, origin=origin, width=width, height=height,
                frame='map', mode='trinary', cell_counts=counts)


def command_output(command, timeout=10):
    return subprocess.run(command, check=True, text=True, capture_output=True,
                          timeout=timeout).stdout.strip()


def export_bundle(output, version, environment, world, source_config, workspace, timeout=30,
                  scan_filter_config=None):
    """Save grid + pose graph; preserve failures as unapproved artifacts."""
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,79}', version):
        raise ValueError('Version must be a simple identifier, not a path')
    if not environment.strip() or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('Environment and positive finite timeout are required')
    output = Path(output).resolve()
    world, source_config, workspace = map(Path, (world, source_config, workspace))
    # Preflight before creating partial output. Do not export unlabelled worlds.
    world_hash = digest(world)
    config_bytes = source_config.read_bytes()
    filter_path = Path(scan_filter_config) if scan_filter_config else source_config.parent / 'slam_scan_filter.yaml'
    filter_bytes = filter_path.read_bytes()
    filter_config = yaml.safe_load(filter_bytes)
    if not isinstance(filter_config, dict) or 'scan_to_scan_filter_chain' not in filter_config:
        raise ValueError('Labelled scan filter configuration is missing/invalid')
    config_hash = hashlib.sha256(config_bytes).hexdigest()
    supplied = yaml.safe_load(config_bytes)
    node_config = supplied.get('slam_toolbox') if isinstance(supplied, dict) else None
    expected = node_config.get('ros__parameters') if isinstance(node_config, dict) else None
    if not isinstance(expected, dict) or not all(name in expected for name in (
            'use_sim_time', 'mode', 'resolution', 'map_frame', 'odom_frame',
            'base_frame', 'scan_topic', 'do_loop_closing',
            'max_laser_range', 'use_scan_barycenter', 'debug_logging')):
        raise ValueError('Source config must declare the complete SLAM frame/time contract')
    commit = command_output(['git', '-C', str(workspace), 'rev-parse', 'HEAD'])
    dirty = bool(command_output(['git', '-C', str(workspace), 'status', '--porcelain']))
    if output.exists():
        raise ValueError('Output already exists; choose a new version/directory')
    prefix = output / 'map'
    # Python is only a finite service client here, not a continuously running node.
    import rclpy
    from rclpy.node import Node
    from slam_toolbox.srv import SerializePoseGraph
    from rcl_interfaces.srv import GetParameters

    rclpy.init()
    node = Node('mapping_bundle_export')
    try:
        params = node.create_client(GetParameters, '/slam_toolbox/get_parameters')
        if not params.wait_for_service(timeout_sec=timeout):
            raise RuntimeError('SLAM parameter service is unavailable')
        request = GetParameters.Request()
        request.names = ['use_sim_time', 'mode', 'resolution', 'map_frame', 'odom_frame',
                         'base_frame', 'scan_topic', 'do_loop_closing',
                         'max_laser_range', 'use_scan_barycenter', 'debug_logging']
        future = params.call_async(request)
        rclpy.spin_until_future_complete(node, future, timeout_sec=timeout)
        if not future.done() or future.result() is None:
            raise RuntimeError('SLAM parameter query timed out')
        values = future.result().values
        runtime = {}
        for name, value in zip(request.names, values):
            runtime[name] = {1: value.bool_value, 2: value.integer_value,
                             3: value.double_value, 4: value.string_value}.get(value.type)
        if runtime['use_sim_time'] is not True or runtime['mode'] != 'mapping':
            raise RuntimeError('This tool is restricted to simulated mapping')
        if any(runtime[name] != expected.get(name) for name in request.names):
            raise RuntimeError('Runtime SLAM contract differs from the labelled config')
        output.mkdir(parents=True)
        subprocess.run([
            'ros2', 'run', 'nav2_map_server', 'map_saver_cli', '-f', str(prefix),
            '--fmt', 'pgm', '--mode', 'trinary', '-t', '/map', '--occ', '0.65', '--free', '0.25',
            '--ros-args', '-p', 'use_sim_time:=true',
            '-p', 'map_subscribe_transient_local:=true', '-p', 'save_map_timeout:=10.0',
        ], check=True, timeout=timeout)
        grid = validate_map(prefix.with_suffix('.yaml'))
        client = node.create_client(SerializePoseGraph, '/slam_toolbox/serialize_map')
        if not client.wait_for_service(timeout_sec=timeout):
            raise RuntimeError('SLAM serialization service is unavailable')
        request = SerializePoseGraph.Request()
        request.filename = str(prefix)
        future = client.call_async(request)
        rclpy.spin_until_future_complete(node, future, timeout_sec=timeout)
        if not future.done() or future.result() is None or future.result().result != 0:
            raise RuntimeError('Pose-graph serialization failed/timed out')
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
    files = [prefix.with_suffix(suffix) for suffix in ('.yaml', '.pgm', '.posegraph', '.data')]
    if any(not path.is_file() or path.stat().st_size == 0 for path in files):
        raise RuntimeError('Incomplete export')
    (output / 'slam_mapping.yaml').write_bytes(config_bytes)
    (output / 'slam_scan_filter.yaml').write_bytes(filter_bytes)
    versions = {}
    for package in ('slam-toolbox', 'laser-filters', 'nav2-map-server', 'robot-localization', 'ros-gz-sim'):
        try:
            versions[package] = command_output([
                'dpkg-query', '-W', '-f=${Version}', f'ros-jazzy-{package}',
            ])
        except subprocess.CalledProcessError:
            versions[package] = 'unknown'
    manifest = dict(
        schema_version=1, version=version, approval='UNAPPROVED', profile='sim',
        created_utc=datetime.now(timezone.utc).isoformat(), environment=environment,
        source_commit=commit, source_dirty=dirty, world_sha256=world_hash,
        slam_config_sha256=config_hash, slam_runtime_contract=runtime,
        scan_filter_config_sha256=hashlib.sha256(filter_bytes).hexdigest(),
        ros_distro=os.environ.get('ROS_DISTRO', 'unknown'),
        rmw=os.environ.get('RMW_IMPLEMENTATION', 'default'), package_versions=versions,
        grid=grid, files={path.name: digest(path) for path in files},
        note='Raster and graph exported sequentially: stop motion before exporting.',
    )
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--version', required=True)
    parser.add_argument('--environment', required=True)
    parser.add_argument('--world', required=True)
    parser.add_argument('--slam-config', required=True)
    parser.add_argument('--scan-filter-config', help='Defaults to slam_scan_filter.yaml beside --slam-config')
    parser.add_argument('--workspace', required=True)
    args = parser.parse_args()
    try:
        manifest = export_bundle(args.output, args.version, args.environment, args.world,
                                 args.slam_config, args.workspace, scan_filter_config=args.scan_filter_config)
    except (ValueError, OSError, RuntimeError, ImportError, yaml.YAMLError, subprocess.SubprocessError) as error:
        print(f'Export failed (partial artifacts remain unapproved): {error}', file=sys.stderr)
        return 1
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
