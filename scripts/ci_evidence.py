"""Local CI coordinator: serialized overlays and independent source evidence.

Snapshots describe a cooperative local workspace, not a sandbox or attestation.
Only the shell orchestration is executed from captured bytes; source-based ROS
modules still use the workspace, so concurrent edits invalidate the result.
"""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import tarfile
import tempfile
import time

from ci_motion import reap_group


MODES = ('build', 'static', 'mock', 'motion-sim', 'simulation')
PRIVATE = {'.git', '.aws', '.ssh', '.gnupg', '.codex', '.agents'}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')


def git(repo, *args, required=True):
    result = subprocess.run(['git', '-C', str(repo), *args], capture_output=True,
                            check=required, timeout=30)
    return result.stdout


def inventory(repo, runtime):
    files = {}
    names = git(repo, 'ls-files', '--cached', '--others', '--exclude-standard', '-z')
    for name in sorted(set(os.fsdecode(names).split('\0')) - {''}):
        relative = Path(name)
        path = repo / relative
        if relative.is_absolute() or '..' in relative.parts:
            raise RuntimeError('Nonlocal source path')
        if relative.is_relative_to('artifacts') or path.is_relative_to(runtime):
            continue
        if PRIVATE.intersection(relative.parts) or any(
                part.startswith('.env') and part != '.env.example' for part in relative.parts):
            raise RuntimeError(f'Private source path refused: {name}')
        if any(parent.is_symlink() for parent in (path, *path.parents) if parent != repo.parent):
            raise RuntimeError(f'Symlinked source refused: {name}')
        if not path.exists():
            files[name] = {'kind': 'deleted'}
        elif not path.is_file() or not path.resolve().is_relative_to(repo):
            raise RuntimeError(f'Nonregular source refused: {name}')
        else:
            data = path.read_bytes()
            files[name] = dict(kind='file', sha256=digest(data), size=len(data),
                               mode=stat.S_IMODE(path.stat().st_mode))
    return files


def build_inputs(files):
    return {name: value for name, value in files.items()
            if name.startswith(('src/', 'maps/')) and not name.endswith('.md')}


def capture(repo, runtime, run):
    files = inventory(repo, runtime)
    archive = run / 'sources.tar.gz'
    with archive.open('xb') as raw, gzip.GzipFile(fileobj=raw, mode='wb', mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode='w') as bundle:
            for name, entry in files.items():
                if entry['kind'] == 'deleted':
                    continue
                data = (repo / name).read_bytes()
                if digest(data) != entry['sha256']:
                    raise RuntimeError('Sources changed during capture')
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(data), entry['mode']
                bundle.addfile(info, io.BytesIO(data))
    if inventory(repo, runtime) != files:
        raise RuntimeError('Sources changed during capture')
    snapshot = dict(schema=1, created_utc=datetime.now(timezone.utc).isoformat(),
                    head=git(repo, 'rev-parse', '--verify', 'HEAD', required=False).decode().strip() or None,
                    status_porcelain=git(repo, 'status', '--porcelain=v1').decode(),
                    runtime_root_excluded=str(runtime), files=files,
                    archive_sha256=digest(archive.read_bytes()))
    json_write(run / 'snapshot.json', snapshot)
    with tarfile.open(archive) as bundle:
        for original, target in (('ci_gate.sh', 'runner.sh'), ('ci_rendering.sh', 'rendering.sh'),
                                 ('ci_motion.py', 'motion.py')):
            member = bundle.extractfile('scripts/' + original)
            if member is None:
                raise RuntimeError('Missing captured CI worker')
            with (run / target).open('xb') as stream:
                stream.write(member.read())
    return snapshot


def latest_build(runtime, files):
    pointer = json.loads((runtime / 'last-build.json').read_text())
    root = Path(pointer['run']).resolve()
    if not root.is_relative_to(runtime / 'results') or pointer['exit_code'] != 0:
        raise RuntimeError('Latest CI build did not succeed; run make ci-build')
    for name in ('snapshot', 'result'):
        if digest((root / f'{name}.json').read_bytes()) != pointer[name + '_sha256']:
            raise RuntimeError('CI build metadata hash mismatch')
    snapshot = json.loads((root / 'snapshot.json').read_text())
    if digest((root / 'sources.tar.gz').read_bytes()) != snapshot['archive_sha256']:
        raise RuntimeError('CI build source archive hash mismatch')
    if build_inputs(files) != build_inputs(snapshot['files']):
        raise RuntimeError('CI build inputs changed; run make ci-build')
    return str(root)


def build_pointer(runtime, value):
    # This pointer alone is mutable. Each referenced attempt remains untouched.
    descriptor, name = tempfile.mkstemp(prefix='.last-build.', dir=runtime)
    with os.fdopen(descriptor, 'w') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')
    os.replace(name, runtime / 'last-build.json')


@contextmanager
def runtime_lock(runtime):
    with (runtime / '.run.lock').open('a') as descriptor:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError('CI directory already in use; run gates sequentially') from error
        yield


def child(command):
    process = subprocess.Popen(command, start_new_session=True)
    previous, interrupted = {}, []

    def forward(signum, _frame):
        interrupted.append(signum)
        try:
            os.killpg(process.pid, signum)
        except ProcessLookupError:
            pass

    try:
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous[signum] = signal.signal(signum, forward)
        deadline = None
        while process.poll() is None:
            if interrupted and deadline is None:
                deadline = time.monotonic() + 30
            if deadline is not None and time.monotonic() >= deadline:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
                break
            time.sleep(0.05)
        return 128 + interrupted[0] if interrupted else (
            process.returncode if process.returncode >= 0 else 128 - process.returncode)
    finally:
        try:
            for signum in previous:
                signal.signal(signum, signal.SIG_IGN)
            # A signalled Bash leader can exit before its children. Keep the
            # CI-directory lock while its owned process group is torn down.
            reap_group(process)
        finally:
            for signum, handler in previous.items():
                signal.signal(signum, handler)


def execute(repo, runtime, mode):
    repo, runtime = repo.resolve(), runtime.resolve()
    if mode not in MODES or runtime == repo or runtime == Path('/') or any(
            runtime.is_relative_to(repo / name) for name in ('src', 'maps', 'scripts', 'docs', *PRIVATE)):
        raise RuntimeError('Invalid CI mode or output root')
    (runtime / 'results').mkdir(parents=True, exist_ok=True)
    with runtime_lock(runtime):
        run = Path(tempfile.mkdtemp(prefix=mode + '.', dir=runtime / 'results'))
        print(f'CI attempt: {run}', flush=True)
        started = time.monotonic()
        snapshot = None
        result = dict(schema=1, mode=mode, exit_code=2, physical_release=False,
                      started_utc=datetime.now(timezone.utc).isoformat())
        if mode == 'build':
            build_pointer(runtime, dict(run=str(run), exit_code=None))
        try:
            snapshot = capture(repo, runtime, run)
            versions = subprocess.run(['dpkg-query', '-W', '-f=${Package}\t${Version}\n'],
                                      capture_output=True, check=True, timeout=30)
            with (run / 'packages.tsv').open('xb') as stream:
                stream.write(versions.stdout)
            if mode != 'build':
                result['build_run'] = latest_build(runtime, snapshot['files'])
            result['environment'] = {name: os.environ[name] for name in (
                'DGBOT_CI_RENDERING', 'DGBOT_CI_DOMAIN_ID', 'DGBOT_CI_WORKERS',
                'GALLIUM_DRIVER', 'LIBGL_ALWAYS_SOFTWARE') if name in os.environ}
            result['exit_code'] = child(['bash', str(run / 'runner.sh'), mode,
                                         str(repo), str(runtime), str(run)])
        except (OSError, RuntimeError, ValueError, KeyError, tarfile.TarError,
                subprocess.SubprocessError) as error:
            result['error'] = str(error)
            print(f'CI attempt failed: {error}', flush=True)
        finally:
            if snapshot is not None:
                try:
                    current = inventory(repo, runtime)
                    result['source_changes'] = sorted(name for name in current.keys() | snapshot['files'].keys()
                                                      if current.get(name) != snapshot['files'].get(name))
                    if result['source_changes']:
                        result['exit_code'] = result['exit_code'] or 2
                except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                    result['error'] = str(error)
                    result['exit_code'] = result['exit_code'] or 2
            result['elapsed_wall_s'] = round(time.monotonic() - started, 3)
            result['artifacts_sha256'] = {str(path.relative_to(run)): digest(path.read_bytes())
                                          for path in sorted(run.rglob('*'))
                                          if path.is_file() and not path.is_symlink()}
            json_write(run / 'result.json', result)
            if mode == 'build':
                build_pointer(runtime, dict(run=str(run), exit_code=result['exit_code'],
                                           snapshot_sha256=digest((run / 'snapshot.json').read_bytes())
                                           if (run / 'snapshot.json').exists() else None,
                                           result_sha256=digest((run / 'result.json').read_bytes())))
        return result['exit_code']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=MODES, nargs='?', default='static')
    arguments = parser.parse_args()
    repository = Path(__file__).resolve().parents[1]
    output = Path(os.environ.get('DGBOT_CI_DIR', str(repository / 'artifacts/ci')))
    try:
        raise SystemExit(execute(repository, output, arguments.mode))
    except (OSError, RuntimeError) as error:
        print(f'CI refused: {error}', flush=True)
        raise SystemExit(2)
