"""Bounded sim-only gate. Retain the shared DDS domain lock until teardown."""

import os
import signal
import subprocess
import sys
import time


COMMAND = ['ros2', 'launch', 'dgbot_hardware', 'validate_motion.launch.py',
           'backend:=sim', 'gui:=false', 'headless:=true',
           'include_diagonals:=true', 'include_combined:=true']


def reap_group(process):
    # Only our child starts this process group. Never kill by executable name.
    for signum, grace in ((signal.SIGINT, 10), (signal.SIGTERM, 3), (signal.SIGKILL, 2)):
        try:
            os.killpg(process.pid, signum)
        except ProcessLookupError:
            process.wait(timeout=1)
            return
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline:
            process.poll()
            try:
                os.killpg(process.pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.05)
    raise RuntimeError('Owned simulation process group did not terminate')


def run_motion(preflight=None, timeout=150):
    if preflight is None:
        from dgbot_sensors.bench import preflight
    preflight(require_empty=True)
    previous = {}

    def interrupted(signum, _frame):
        raise InterruptedError(signum)

    process = None
    try:
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous[signum] = signal.signal(signum, interrupted)
        process = subprocess.Popen(COMMAND, start_new_session=True)
        try:
            status = process.wait(timeout=timeout)
            return status if status >= 0 else 128 - status
        except subprocess.TimeoutExpired:
            return 124
        except InterruptedError as error:
            return 128 + error.args[0]
    finally:
        try:
            for signum in previous:
                signal.signal(signum, signal.SIG_IGN)
            if process is not None:
                reap_group(process)
        finally:
            for signum, handler in previous.items():
                signal.signal(signum, handler)


if __name__ == '__main__':
    try:
        if len(sys.argv) != 1:
            raise RuntimeError('Motion gate accepts no backend or command overrides')
        sys.exit(run_motion())
    except (OSError, RuntimeError) as error:
        print(f'Motion gate refused: {error}', file=sys.stderr)
        sys.exit(2)
