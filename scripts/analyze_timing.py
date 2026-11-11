"""Finite JSONL timing correlation. Arrival proximity is not fault causation."""

import argparse
from collections import deque
import json
import math
from pathlib import Path


def analyze(path, window_s=0.5):
    if not math.isfinite(window_s) or not 0 <= window_s <= 2:
        raise ValueError('Correlation window must be finite and within 0..2 seconds')
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 268435456:
        raise ValueError('Existing bounded regular timing trace required')
    window = int(window_s*1e9)
    report = dict(schema=1, physical_release=False, correlation_only=True,
                  capture_closed=False, truncated=None, streams={}, readiness_losses=[],
                  max_observer_gap_ns=0, max_clock_progress_age_ns=0,
                  dropped_correlation_windows=0, analysis_truncated=False, warnings=[])
    recent = deque(maxlen=128)
    pending = []
    previous_ready = {}
    last_arrival = None
    last_dropped_diagnostic = None
    header = None
    footer = None
    sequence = 0
    consumed = 0
    with path.open('rb') as stream:
        while True:
            line = stream.readline(65537)
            if not line:
                break
            if len(line) > 65536:
                raise ValueError('Oversized timing record')
            consumed += len(line)
            if consumed > 268435456 or sequence > 2000000:
                raise ValueError('Timing trace exceeds analysis bounds')
            row = json.loads(line)
            if not isinstance(row, dict) or footer is not None:
                raise ValueError('Invalid record or data after trace footer')
            if row.get('event') == 'end':
                if row.get('records_before_footer') != sequence or type(row.get('truncated')) is not bool:
                    raise ValueError('Invalid footer counter/flag')
                footer = row
                continue
            sequence += 1
            if row.get('sequence') != sequence:
                raise ValueError('Noncontiguous trace sequence')
            if header is None:
                if row.get('event') != 'start' or row.get('schema') != 1 or row.get('physical_release') is not False or \
                        row.get('source_mode') not in ('sim', 'fixture'):
                    raise ValueError('Missing passive timing trace header')
                header = row
                report['source_mode'] = row.get('source_mode')
                continue
            wall = row.get('arrival_steady_ns')
            if type(wall) is not int or wall < 0 or (last_arrival is not None and wall < last_arrival):
                raise ValueError('Invalid or regressive observer steady timestamp')
            last_arrival = wall
            for loss in pending:
                if wall > loss['arrival_steady_ns']+window:
                    loss['window_complete'] = True
            pending = [loss for loss in pending if not loss['window_complete']]
            if row.get('event') == 'sample':
                stats = report['streams'].setdefault(row['stream'], dict(count=0, repeats=0,
                    regressions=0, invalid=0, max_arrival_gap_ns=0, max_progress_age_ns=0,
                    min_stamp_age_ns=None, max_stamp_age_ns=None))
                for field in ('count', 'repeats', 'regressions', 'invalid'):
                    stats[field] = row[field]
                for source, target in (('arrival_gap_ns', 'max_arrival_gap_ns'),
                                       ('progress_age_ns', 'max_progress_age_ns')):
                    if row[source] is not None:
                        stats[target] = max(stats[target], row[source])
                age = row.get('stamp_age_ns')
                if age is not None:
                    stats['min_stamp_age_ns'] = age if stats['min_stamp_age_ns'] is None else min(stats['min_stamp_age_ns'], age)
                    stats['max_stamp_age_ns'] = age if stats['max_stamp_age_ns'] is None else max(stats['max_stamp_age_ns'], age)
            elif row.get('event') == 'tick':
                report['max_observer_gap_ns'] = max(report['max_observer_gap_ns'], row['observer_gap_ns'])
                if row['clock_progress_age_ns'] is not None:
                    report['max_clock_progress_age_ns'] = max(
                        report['max_clock_progress_age_ns'], row['clock_progress_age_ns'])
            elif row.get('event') == 'diagnostic':
                if row.get('text_truncated') or row.get('values_omitted', 0):
                    report['analysis_truncated'] = True
                if len(recent) == recent.maxlen:
                    last_dropped_diagnostic = recent[0]['arrival_steady_ns']
                recent.append(row)
                for loss in pending:
                    if len(loss['nearby_diagnostics']) < 128:
                        loss['nearby_diagnostics'].append(row)
                    else:
                        loss['diagnostic_context_truncated'] = True
            elif row.get('event') == 'readiness':
                name, value = row['stream'], row['value']
                if type(value) is not bool:
                    raise ValueError('Invalid readiness value')
                if previous_ready.get(name) is True and not value:
                    if len(report['readiness_losses']) >= 64:
                        report['dropped_correlation_windows'] += 1
                    else:
                        loss = dict(stream=name, arrival_steady_ns=wall, clock_ns=row.get('clock_ns'),
                                    clock_epoch=row.get('clock_epoch'), window_complete=False,
                                    diagnostic_context_truncated=last_dropped_diagnostic is not None and
                                        last_dropped_diagnostic >= wall-window,
                                    nearby_diagnostics=[item for item in recent
                                        if item['arrival_steady_ns'] >= wall-window])
                        report['readiness_losses'].append(loss)
                        pending.append(loss)
                previous_ready[name] = value
            elif row.get('event') == 'input_truncated':
                report['analysis_truncated'] = True
    if header is None:
        raise ValueError('Empty timing trace')
    report['capture_closed'] = footer is not None
    report['truncated'] = footer.get('truncated') if footer else None
    report['end_reason'] = footer.get('reason') if footer else 'missing_footer'
    report['records'] = sequence
    if footer is None:
        report['warnings'].append('missing_footer: abrupt loss or incomplete capture')
    if footer and footer['truncated']:
        report['warnings'].append('capacity_limit: partial capture, not an acceptance result')
    if report['dropped_correlation_windows']:
        report['warnings'].append('correlation_window_limit')
    report['analysis_truncated'] = bool(report['analysis_truncated'] or report['dropped_correlation_windows'] or any(
        loss['diagnostic_context_truncated'] for loss in report['readiness_losses']))
    if report['analysis_truncated']:
        report['warnings'].append('diagnostic_context_limit: correlation is partial')
    report['warnings'].append('Observer scheduling/IO and DDS loss can affect measured arrival gaps')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace', type=Path)
    parser.add_argument('--window-s', type=float, default=0.5)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = analyze(args.trace, args.window_s)
    text = json.dumps(result, indent=2, ensure_ascii=True)+'\n'
    if args.output:
        with args.output.open('x') as stream:
            stream.write(text)
    else:
        print(text, end='')
    return 0 if result['capture_closed'] and not result['truncated'] and not result['analysis_truncated'] else 3


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f'Timing analysis failed: {error}')
