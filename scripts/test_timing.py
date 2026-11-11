"""Offline correlation tests and fake recorder orchestration; no ROS or DDS."""

import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType, SimpleNamespace

import pytest

from analyze_timing import analyze
import timing_capture


def capture(tmp_path, events=(), closed=True, truncated=False):
    rows = [dict(event='start', schema=1, physical_release=False, source_mode='fixture')]
    rows.extend(events)
    for i, row in enumerate(rows, 1):
        row['sequence'] = i
    if closed:
        rows.append(dict(event='end', records_before_footer=len(rows), truncated=truncated,
                         reason='capacity_limit' if truncated else 'observer_stopped'))
    path = tmp_path/'trace.jsonl'
    path.write_text(''.join(json.dumps(row)+'\n' for row in rows))
    return path


def ready(wall, value):
    return dict(event='readiness', stream='localization_healthy', value=value,
                arrival_steady_ns=wall, clock_ns=100, clock_epoch=0)


def diagnostic(wall, reason='stale_acquisition'):
    return dict(event='diagnostic', stream='diagnostics', arrival_steady_ns=wall,
                component='dgbot_localization/imu', reason=reason,
                values=[dict(key='decision_sequence', value='42')])


def test_late_companion_diagnostic_is_correlated_not_mistaken_for_absence(tmp_path):
    path = capture(tmp_path, [ready(1, True), ready(2, False), diagnostic(3),
                             dict(event='tick', arrival_steady_ns=600000003,
                                  observer_gap_ns=100000000, clock_progress_age_ns=600000000)])
    report = analyze(path)
    assert report['capture_closed'] and not report['truncated']
    assert report['physical_release'] is False and report['correlation_only'] is True
    loss, = report['readiness_losses']
    assert loss['nearby_diagnostics'][0]['values'][0]['value'] == '42'
    assert loss['window_complete'] is True


def test_initial_false_is_not_a_true_to_false_transition(tmp_path):
    assert analyze(capture(tmp_path, [ready(1, False)]))['readiness_losses'] == []


def test_outside_window_is_not_reported_as_companion_diagnostic(tmp_path):
    report = analyze(capture(tmp_path, [diagnostic(1), ready(1000000000, True), ready(2000000000, False)]))
    assert report['readiness_losses'][0]['nearby_diagnostics'] == []
    assert report['readiness_losses'][0]['window_complete'] is False


def test_repeats_gaps_and_future_stamp_are_preserved(tmp_path):
    event = dict(event='sample', stream='imu', arrival_steady_ns=1, count=7,
                 repeats=3, regressions=1, invalid=0, arrival_gap_ns=500000000,
                 progress_age_ns=900000000, stamp_age_ns=-20000000)
    stats = analyze(capture(tmp_path, [event]))['streams']['imu']
    assert stats['repeats'] == 3 and stats['max_arrival_gap_ns'] == 500000000
    assert stats['min_stamp_age_ns'] == -20000000


def test_diagnostic_ring_overflow_marks_partial_correlation(tmp_path):
    events = [diagnostic(i) for i in range(129)] + [ready(130, True), ready(131, False)]
    report = analyze(capture(tmp_path, events))
    assert report['analysis_truncated'] is True
    assert report['readiness_losses'][0]['diagnostic_context_truncated'] is True


def test_input_batch_limit_marks_partial_analysis(tmp_path):
    report = analyze(capture(tmp_path, [dict(event='input_truncated', arrival_steady_ns=1, stream='tf', ignored_entries=1)]))
    assert report['analysis_truncated'] is True


def test_recorder_source_has_no_robot_output_or_service_call():
    source = (Path(__file__).resolve().parents[1]/'src/autonomy/localization/src/timing_recorder.cpp').read_text()
    for forbidden in ('create_publisher', 'create_client', 'create_service', 'async_send_request', 'cmd_vel'):
        assert forbidden not in source
    assert 'start_parameter_event_publisher(false)' in source
    assert 'enable_rosout(false)' in source


@pytest.mark.parametrize('closed,truncated', [(False, False), (True, True)])
def test_partial_capture_is_never_approved(closed, truncated, tmp_path):
    report = analyze(capture(tmp_path, closed=closed, truncated=truncated))
    assert not report['capture_closed'] or report['truncated']
    assert any('missing_footer' in warning or 'capacity_limit' in warning for warning in report['warnings'])


@pytest.mark.parametrize('window', [-1, 3, float('inf'), float('nan')])
def test_unbounded_correlation_window_refused(tmp_path, window):
    with pytest.raises(ValueError):
        analyze(capture(tmp_path), window)


@pytest.mark.parametrize('mutation', ['sequence', 'steady_regression', 'after_footer', 'invalid_json'])
def test_malformed_trace_refused(tmp_path, mutation):
    path = capture(tmp_path, [ready(2, True), ready(3, False)])
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    if mutation == 'sequence':
        rows[1]['sequence'] = 99
    elif mutation == 'steady_regression':
        rows[2]['arrival_steady_ns'] = 1
    elif mutation == 'after_footer':
        rows.append(ready(4, True))
    path.write_text(''.join(json.dumps(row)+'\n' for row in rows) + ('{' if mutation == 'invalid_json' else ''))
    with pytest.raises(ValueError):
        analyze(path)


def test_output_is_exclusive_and_cli_rejects_incomplete_trace(tmp_path):
    path = capture(tmp_path, closed=False)
    command = [sys.executable, str(Path(__file__).with_name('analyze_timing.py')), str(path),
               '--output', str(tmp_path/'summary.json')]
    assert subprocess.run(command, capture_output=True, timeout=10).returncode == 3
    original = (tmp_path/'summary.json').read_bytes()
    assert subprocess.run(command, capture_output=True, timeout=10).returncode != 0
    assert (tmp_path/'summary.json').read_bytes() == original


def test_utf8_line_bound_is_bytes_not_character_count(tmp_path):
    path = capture(tmp_path, [dict(event='note', arrival_steady_ns=1, text='é'*40000)])
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    path.write_text(''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in rows))
    with pytest.raises(ValueError, match='Oversized'):
        analyze(path)


def test_existing_capture_refused_before_any_process_or_ros_import(tmp_path):
    (tmp_path/'timing.jsonl').write_text('old capture\n')
    rig = SimpleNamespace(path=tmp_path, start=lambda *args: pytest.fail('Process must not start'))
    with pytest.raises(RuntimeError, match='already exists'):
        timing_capture.start_capture(rig)
    assert (tmp_path/'timing.jsonl').read_text() == 'old capture\n'


def test_simulation_harness_waits_for_observer_ready_without_starting_ros(tmp_path, monkeypatch):
    fake_ament = ModuleType('ament_index_python.packages')
    fake_ament.get_package_prefix = lambda name: '/fixture/prefix'
    monkeypatch.setitem(sys.modules, 'ament_index_python.packages', fake_ament)
    commands = []
    rig = SimpleNamespace(path=tmp_path, report={})

    def start(label, args):
        commands.append((label, args))
        (tmp_path/'timing.jsonl').write_text('{"event":"observer_ready"}\n')
        return SimpleNamespace(poll=lambda: None, returncode=0)

    rig.start = start
    timing_capture.start_capture(rig, scan='/scan/navigation')
    assert len(commands) == 1 and commands[0][0] == 'timing_recorder'
    assert 'scan_topic:=/scan/navigation' in commands[0][1]
    assert 'source_mode:=sim' in commands[0][1]
    timing_capture.note_capture_state(rig)
    assert rig.report['timing_capture_early_exit'] is False


def test_capture_analysis_failure_preserves_original_failed_gate(tmp_path):
    rig = SimpleNamespace(path=tmp_path, report={'result': 'FAIL'}, timing_recorder=SimpleNamespace(returncode=2))
    timing_capture.summarize_capture(rig)
    assert rig.report['result'] == 'FAIL' and 'error' in rig.report['timing_capture']
