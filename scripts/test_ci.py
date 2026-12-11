"""CI orchestration tests: disposable Git trees and owned processes, no ROS."""

import fcntl
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tarfile
import time

import pytest


REPO = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ci = load('ci_evidence', REPO / 'scripts/ci_evidence.py')
motion = load('ci_motion', REPO / 'scripts/ci_motion.py')
bench = load('bench', REPO / 'src/robot/sensors/dgbot_sensors/bench.py')


@pytest.fixture
def tree(tmp_path):
    repo = tmp_path / 'workspace'
    (repo / 'scripts').mkdir(parents=True)
    (repo / 'src').mkdir()
    (repo / 'src/input.cpp').write_text('// original\n')
    (repo / 'notes.md').write_text('Original documentation\n')
    (repo / '.gitignore').write_text('/artifacts/\n')
    for name in ('ci_evidence.py', 'ci_motion.py', 'ci_rendering.sh'):
        shutil.copy2(REPO / 'scripts' / name, repo / 'scripts' / name)
    (repo / 'scripts/ci_gate.sh').write_text('#!/bin/bash\nexit 0\n')
    subprocess.run(['git', 'init', '-q', str(repo)], check=True)
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    return repo, repo / 'artifacts/ci'


def attempt(runtime, mode):
    return max((runtime / 'results').glob(mode + '.*'), key=lambda p: p.stat().st_mtime_ns)


def report(runtime, mode):
    return json.loads((attempt(runtime, mode) / 'result.json').read_text())


def test_snapshots_preserve_bytes_deletions_untracked_and_versions(tree):
    repo, runtime = tree
    (repo / 'notes.md').unlink()
    (repo / 'new.txt').write_text('Untracked bytes\n')
    (repo / '.gitignore').write_text('')
    previous = repo / 'artifacts/previous-run'
    previous.mkdir(parents=True)
    (previous / 'build.log').write_text('Archived build\n')
    (previous / 'input.cpp').symlink_to(repo / 'src/input.cpp')
    subprocess.run(['git', '-C', str(repo), 'add', 'artifacts/previous-run/build.log'],
                   check=True)
    assert ci.execute(repo, runtime, 'build') == 0
    run = attempt(runtime, 'build')
    snapshot = json.loads((run / 'snapshot.json').read_text())
    assert snapshot['files']['notes.md'] == {'kind': 'deleted'}
    assert not any(name.startswith('artifacts/') for name in snapshot['files'])
    assert snapshot['archive_sha256'] == ci.digest((run / 'sources.tar.gz').read_bytes())
    with tarfile.open(run / 'sources.tar.gz') as archive:
        assert archive.extractfile('new.txt').read() == b'Untracked bytes\n'
        assert 'notes.md' not in archive.getnames()
        assert not any(name.startswith(('/', 'artifacts/')) or '..' in Path(name).parts
                       for name in archive.getnames())
    assert (run / 'packages.tsv').stat().st_size > 0
    result = report(runtime, 'build')
    assert result['source_changes'] == []
    assert result['physical_release'] is False
    for name, checksum in result['artifacts_sha256'].items():
        assert ci.digest((run / name).read_bytes()) == checksum


def test_new_attempt_never_overwrites_previous_evidence(tree):
    repo, runtime = tree
    assert ci.execute(repo, runtime, 'build') == 0
    first = attempt(runtime, 'build')
    original = {p.name: p.read_bytes() for p in first.iterdir()}
    assert ci.execute(repo, runtime, 'build') == 0
    assert attempt(runtime, 'build') != first
    assert original == {p.name: p.read_bytes() for p in first.iterdir()}


def test_missing_build_refuses_even_if_overlay_exists(tree):
    repo, runtime = tree
    (runtime / 'install').mkdir(parents=True)
    (runtime / 'install/setup.bash').touch()
    assert ci.execute(repo, runtime, 'static') == 2
    assert 'build_run' not in report(runtime, 'static')


@pytest.mark.parametrize('change', ['modify', 'add', 'delete'])
def test_changed_build_inputs_refuse_gate(tree, change):
    repo, runtime = tree
    assert ci.execute(repo, runtime, 'build') == 0
    if change == 'modify':
        (repo / 'src/input.cpp').write_text('// modified\n')
    elif change == 'add':
        (repo / 'src/new.cpp').touch()
    else:
        (repo / 'src/input.cpp').unlink()
    assert ci.execute(repo, runtime, 'static') == 2
    assert 'inputs changed' in report(runtime, 'static')['error']


def test_documentation_change_gets_separate_snapshot_and_build_link(tree):
    repo, runtime = tree
    assert ci.execute(repo, runtime, 'build') == 0
    build = attempt(runtime, 'build')
    (repo / 'notes.md').write_text('Updated documentation\n')
    assert ci.execute(repo, runtime, 'static') == 0
    assert report(runtime, 'static')['build_run'] == str(build)
    assert (build / 'snapshot.json').read_bytes() != (attempt(runtime, 'static') / 'snapshot.json').read_bytes()


def test_failed_build_invalidates_previously_green_build(tree):
    repo, runtime = tree
    assert ci.execute(repo, runtime, 'build') == 0
    (repo / 'scripts/ci_gate.sh').write_text('exit 7\n')
    assert ci.execute(repo, runtime, 'build') == 7
    assert ci.execute(repo, runtime, 'static') == 2
    assert 'did not succeed' in report(runtime, 'static')['error']


def test_concurrent_source_edit_denies_green_result(tree):
    repo, runtime = tree
    (repo / 'scripts/ci_gate.sh').write_text('printf changed > "$2/src/input.cpp"\nexit 0\n')
    assert ci.execute(repo, runtime, 'build') == 2
    assert report(runtime, 'build')['source_changes'] == ['src/input.cpp']


@pytest.mark.parametrize('name', ['snapshot.json', 'result.json', 'sources.tar.gz'])
def test_build_evidence_tampering_refuses_gate(tree, name):
    repo, runtime = tree
    assert ci.execute(repo, runtime, 'build') == 0
    with (attempt(runtime, 'build') / name).open('ab') as stream:
        stream.write(b'changed')
    assert ci.execute(repo, runtime, 'static') == 2
    assert 'hash mismatch' in report(runtime, 'static')['error']


def test_ci_root_lock_rejects_second_invocation(tree):
    repo, runtime = tree
    runtime.mkdir(parents=True)
    with ci.runtime_lock(runtime):
        with pytest.raises(RuntimeError, match='already in use'):
            ci.execute(repo, runtime, 'build')


def test_coordinator_reaps_worker_group_before_releasing_ci_lock(tree, monkeypatch):
    repo, runtime = tree
    reaped = []

    def teardown(process):
        assert process.poll() == 0
        with pytest.raises(RuntimeError, match='already in use'):
            with ci.runtime_lock(runtime):
                pass
        reaped.append(process.pid)

    monkeypatch.setattr(ci, 'reap_group', teardown)
    assert ci.execute(repo, runtime, 'build') == 0
    assert len(reaped) == 1


@pytest.mark.parametrize('name', ['.env', '.aws/credentials', 'link.txt'])
def test_private_or_symlinked_source_is_not_archived(tree, name):
    repo, runtime = tree
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if name == 'link.txt':
        path.symlink_to(repo / 'notes.md')
    else:
        path.write_text('must not enter archive\n')
    assert ci.execute(repo, runtime, 'build') == 2
    assert not (attempt(runtime, 'build') / 'sources.tar.gz').exists()


@pytest.mark.parametrize('directory', ['.', 'src/ci', 'docs/ci', '.aws/ci'])
def test_unsafe_output_root_is_rejected(tree, directory):
    repo, _ = tree
    with pytest.raises(RuntimeError, match='output root'):
        ci.execute(repo, repo / directory, 'build')


def test_interruption_is_recorded_as_failure_and_releases_lock(tree):
    repo, runtime = tree
    (repo / 'scripts/ci_gate.sh').write_text(
        'trap "exit 143" TERM INT\ntouch "$4/ready"\nwhile true; do sleep 0.1; done\n')
    process = subprocess.Popen([sys.executable, str(repo / 'scripts/ci_evidence.py'), 'build'],
                               env={**os.environ, 'DGBOT_CI_DIR': str(runtime)},
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 10
        while not list(runtime.glob('results/build.*/ready')):
            assert process.poll() is None
            assert time.monotonic() < deadline
            time.sleep(0.02)
        process.send_signal(signal.SIGTERM)
        assert process.wait(timeout=10) == 143
        assert report(runtime, 'build')['exit_code'] == 143
        with ci.runtime_lock(runtime):
            pass
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=5)


@pytest.mark.parametrize('fresh,status,expected', [(True, 0, 0), (False, 0, 1), (True, 7, 7)])
def test_real_worker_preserves_filters_logs_fresh_xml_and_failures(tree, monkeypatch,
                                                                 fresh, status, expected):
    repo, runtime = tree
    # Archived sources are evidence, not another workspace. Keep the duplicate
    # manifest in place: a worker scanning the repo root must fail this fixture.
    package = repo / 'src/pkg'
    archived = repo / 'artifacts/previous-run/source/pkg'
    for directory in (package, archived):
        directory.mkdir(parents=True)
        (directory/'package.xml').write_text('<package><name>pkg</name></package>\n')
    # Only this disposable copy substitutes the ROS underlay. Production has
    # no skip-preflight, fake-colcon or alternate-underlay switch.
    setup = repo / 'underlay.bash'
    setup.write_text('# no ROS in this fixture\n')
    core = (REPO / 'scripts/ci_gate.sh').read_text().replace(
        'source /opt/ros/jazzy/setup.bash', f'source "{setup}"')
    (repo / 'scripts/ci_gate.sh').write_text(core)
    tools = repo / 'fake-tools'
    tools.mkdir()
    executable = tools / 'colcon'
    executable.write_text('''#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
args = sys.argv[1:]
run = Path(os.environ['DGBOT_VALIDATION_DIR'])
with (run/'commands.jsonl').open('a') as stream:
    stream.write(json.dumps(args)+'\\n')
if 'build' in args:
    install = Path(args[args.index('--install-base')+1])
    install.mkdir(parents=True, exist_ok=True)
    (install/'setup.bash').write_text('# fixture overlay\\n')
    Path(args[args.index('--build-base')+1]).mkdir(parents=True, exist_ok=True)
if 'test' in args:
    base = Path(args[args.index('--base-paths')+1]) if '--base-paths' in args else Path.cwd()
    names = [ET.parse(path).getroot().findtext('name') for path in base.rglob('package.xml')]
    if len(names) != len(set(names)):
        sys.exit(73)  # Faithfully reject duplicate package names, never skip them.
    if os.environ['FIXTURE_FRESH'] == '1':
        result = Path(args[args.index('--build-base')+1])/'pkg/test_results/pkg'
        result.mkdir(parents=True, exist_ok=True)
        (result/'test.xml').write_text('<testsuite tests="1"/>')
    sys.exit(int(os.environ['FIXTURE_STATUS']))
''')
    executable.chmod(0o755)
    monkeypatch.setenv('PATH', str(tools) + ':' + os.environ['PATH'])
    monkeypatch.setenv('FIXTURE_FRESH', '1' if fresh else '0')
    monkeypatch.setenv('FIXTURE_STATUS', str(status))
    assert ci.execute(repo, runtime, 'build') == 0
    assert ci.execute(repo, runtime, 'simulation') == expected
    run = attempt(runtime, 'simulation')
    commands = [json.loads(line) for line in (run / 'commands.jsonl').read_text().splitlines()]
    assert commands[0][commands[0].index('--log-base')+1] == str(run / 'colcon-log')
    assert commands[0][commands[0].index('--base-paths')+1] == str(repo / 'src')
    assert commands[0][-1] == '^test_(localization|mapping|navigation|bringup)_runtime$'
    assert bool(list((run / 'xml').rglob('test.xml'))) is fresh
    assert (run / 'test-results.log').exists()


@pytest.mark.parametrize('nodes,topics,valid', [
    (['_probe'], [], True), (['_probe'], ['/rosout', '/parameter_events'], True),
    (['_probe', 'unknown'], [], False), (['_probe', '_probe'], [], False),
    (['_probe'], ['/unknown_data'], False), ([], [], False),
])
def test_motion_requires_completely_empty_graph(nodes, topics, valid):
    if valid:
        bench.validate_empty_graph(nodes, topics, '_probe')
    else:
        with pytest.raises(RuntimeError, match='empty'):
            bench.validate_empty_graph(nodes, topics, '_probe')


def test_preflight_failure_starts_no_process(monkeypatch):
    def reject(**kwargs):
        assert kwargs == {'require_empty': True}
        raise RuntimeError('occupied graph or domain lock')

    def forbidden(*args, **kwargs):
        pytest.fail('Backend started before preflight passed')

    monkeypatch.setattr(motion.subprocess, 'Popen', forbidden)
    with pytest.raises(RuntimeError, match='occupied'):
        motion.run_motion(preflight=reject)


@pytest.mark.parametrize('status', [0, 7])
def test_motion_command_is_fixed_and_lock_spans_child_lifetime(tmp_path, monkeypatch, status):
    descriptor = (tmp_path / 'domain.lock').open('a')
    original = subprocess.Popen

    def preflight(**kwargs):
        assert kwargs == {'require_empty': True}
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def launch(command, **kwargs):
        assert command == motion.COMMAND and 'backend:=sim' in command
        assert kwargs == {'start_new_session': True}
        with (tmp_path / 'domain.lock').open('a') as contender:
            with pytest.raises(BlockingIOError):
                fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return original([sys.executable, '-c', f'raise SystemExit({status})'], **kwargs)

    monkeypatch.setattr(motion.subprocess, 'Popen', launch)
    try:
        assert motion.run_motion(preflight=preflight) == status
        with (tmp_path / 'domain.lock').open('a') as contender:
            with pytest.raises(BlockingIOError):
                fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
    finally:
        descriptor.close()


def test_motion_timeout_reaps_only_owned_child(monkeypatch):
    original, children = subprocess.Popen, []

    def launch(*args, **kwargs):
        child = original([sys.executable, '-c', 'import time; time.sleep(30)'], **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr(motion.subprocess, 'Popen', launch)
    assert motion.run_motion(preflight=lambda **_: None, timeout=0.1) == 124
    assert children[0].poll() is not None
    with pytest.raises(ProcessLookupError):
        os.killpg(children[0].pid, 0)


@pytest.mark.parametrize('argument', ['backend:=real', '--skip-preflight'])
def test_motion_cli_accepts_no_bypass(argument):
    result = subprocess.run([sys.executable, str(REPO / 'scripts/ci_motion.py'), argument],
                            capture_output=True, text=True, timeout=5)
    assert result.returncode == 2
    assert 'no backend or command overrides' in result.stderr
