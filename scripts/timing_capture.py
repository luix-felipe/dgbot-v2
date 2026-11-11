"""Shared simulation-test orchestration; no robot logic or command publishing."""

import json
from pathlib import Path
import time

from analyze_timing import analyze


def start_capture(rig, **topics):
    output = rig.path/'timing.jsonl'
    if output.exists() or output.is_symlink():
        raise RuntimeError('Timing capture already exists; refusing stale startup evidence')
    from ament_index_python.packages import get_package_prefix
    binary = Path(get_package_prefix('dgbot_localization'))/'lib/dgbot_localization/timing_recorder'
    args = [str(binary), '--ros-args', '-p', 'source_mode:=sim', '-p', f'output_file:={output}',
            '-p', 'duration_s:=1800.0', '-p', 'max_bytes:=268435456', '-p', 'max_records:=2000000']
    for key, value in topics.items():
        args += ['-p', f'{key}_topic:={value}']
    rig.timing_recorder = rig.start('timing_recorder', args)
    deadline = time.monotonic()+10
    while True:
        if rig.timing_recorder.poll() is not None or time.monotonic() >= deadline:
            raise RuntimeError('Passive timing recorder failed before simulation startup')
        if output.exists():
            with output.open('rb') as stream:
                if b'"event":"observer_ready"' in stream.read(65536):
                    break
        time.sleep(0.02)


def note_capture_state(rig):
    if hasattr(rig, 'timing_recorder'):
        rig.report['timing_capture_early_exit'] = rig.timing_recorder.poll() is not None


def summarize_capture(rig):
    if not hasattr(rig, 'timing_recorder'):
        return
    try:
        result = analyze(rig.path/'timing.jsonl')
        with (rig.path/'timing-summary.json').open('x') as stream:
            json.dump(result, stream, indent=2)
            stream.write('\n')
        rig.report['timing_capture'] = dict(
            file='timing.jsonl', summary='timing-summary.json',
            exit_code=rig.timing_recorder.returncode, closed=result['capture_closed'],
            truncated=result['truncated'], correlation_only=True,
            analysis_truncated=result['analysis_truncated'],
            ended_before_teardown=rig.report.get('timing_capture_early_exit'))
    except (OSError, ValueError, KeyError, TypeError) as error:
        # Preserve the original assertion/result. Missing evidence is explicit,
        # never an excuse to resume motion or convert a failed gate to PASS.
        rig.report['timing_capture'] = dict(error=str(error), correlation_only=True)
