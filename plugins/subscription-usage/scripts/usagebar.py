"""Adapter for ai-usagebar's schema_version=1 usage report; no upstream code copied."""
import datetime as dt
import json
import os
import subprocess
import time

_cache = None
IDS = {'codex': 'openai', 'claude': 'anthropic', 'ollama': 'ollama'}
# Only overall quota labels are accepted; never promote a model/review quota.
LABELS = {'codex': {'Codex weekly': 'weekly', 'Codex 5h': 'five_hour'},
          'claude': {'Weekly (7d)': 'weekly', 'Session (5h)': 'five_hour'},
          'ollama': {'Weekly': 'weekly', 'Session (5h)': 'session', 'Monthly': 'monthly'}}


def read_report():
    global _cache
    binary = os.environ.get('SUB_USAGE_AI_USAGEBAR_BIN', 'ai-usagebar')
    config = os.environ.get('SUB_USAGE_AI_USAGEBAR_CONFIG')
    command = [binary] + (['--config', str(os.path.expanduser(config))] if config else []) + ['usage', '--json']
    key = tuple(command)
    if _cache and _cache[0] == key and time.monotonic() < _cache[1]:
        return _cache[2], _cache[3]
    report, error = None, None
    try:
        process = subprocess.run(command, capture_output=True, timeout=45, check=False)
        if process.returncode:
            error = 'ai-usagebar could not produce a report. Check its configuration and run usage --json locally.'
        elif len(process.stdout) > 2_000_000:
            error = 'ai-usagebar report exceeded the 2 MB limit.'
        else:
            report = json.loads(process.stdout)
            if not isinstance(report, dict) or report.get('schema_version') != 1 or not isinstance(report.get('entries'), list):
                report, error = None, 'Unsupported ai-usagebar report schema; expected schema_version 1 and entries.'
    except FileNotFoundError:
        error = 'ai-usagebar executable not found. Install it or set SUB_USAGE_AI_USAGEBAR_BIN.'
    except subprocess.TimeoutExpired:
        error = 'ai-usagebar did not finish within 45 seconds.'
    except (OSError, ValueError):
        error = 'ai-usagebar could not be run or returned invalid JSON.'
    _cache = (key, time.monotonic() + 60, report, error, dt.datetime.now(dt.timezone.utc).isoformat())
    return report, error


def get_rows(selected, make_window, parse_timestamp, number):
    report, error = read_report()
    rows = []
    now = dt.datetime.now(dt.timezone.utc)
    for provider in selected:
        entry_id = os.environ.get('SUB_USAGE_AI_USAGEBAR_' + provider.upper() + '_ID', IDS[provider])
        row = dict(provider=provider, source='ai-usagebar', checked_at=None,
                   weekly_used_percent=None, windows=[], status='unavailable')
        rows.append(row)
        if error:
            row['message'] = error
            continue
        matches = [e for e in report['entries'] if isinstance(e, dict) and e.get('id') == entry_id]
        if len(matches) != 1:
            row['message'] = 'No unique matching account in the CLI report. Enable the provider or configure its exact report ID.'
            continue
        entry = matches[0]
        observed = parse_timestamp(entry.get('fetched_at'))
        if observed:
            row['checked_at'] = observed
        else:
            row['checked_at'] = None
        row['retrieved_at'] = _cache[4]
        stale = entry.get('stale') is not False or not observed
        if observed:
            age = (now - dt.datetime.fromisoformat(observed)).total_seconds()
            stale = stale or age > 300 or age < -60
        metrics = entry.get('metrics')
        if not isinstance(metrics, list):
            row['message'] = 'Unsupported ai-usagebar metrics format.'
            continue
        for metric in metrics:
            if not isinstance(metric, dict) or metric.get('group') or metric.get('model_pool') or metric.get('regen'):
                continue
            if not isinstance(metric.get('label'), str):
                continue
            label = LABELS[provider].get(metric['label'])
            if not label or metric.get('headline', 'percent') != 'percent':
                continue
            expected = {'weekly': 604800, 'five_hour': 18000, 'session': 18000}.get(label)
            if expected and metric.get('window_secs') != expected:
                continue
            pct = number(metric.get('percent_precise'))
            if pct is None:
                pct = number(metric.get('percent'))
            if metric.get('reading') == 'left' and pct is not None:
                pct = 100 - pct
            elif metric.get('reading') not in (None, 'used'):
                continue
            window = make_window(label, pct, metric.get('reset_at'))
            if window:
                row['windows'].append(window)
                if window['resets_at'] and dt.datetime.fromisoformat(window['resets_at']) <= now:
                    stale = True
        weekly = [w for w in row['windows'] if w['period'] == 'weekly']
        if len(weekly) == 1:
            row['weekly_used_percent'] = weekly[0]['used_percent']
        if entry.get('status') != 'ready' or entry.get('error'):
            row['message'] = 'ai-usagebar reports a provider error. Any included readings are historical; check CLI diagnostics locally.'
        elif stale:
            row.update(status='stale', message='CLI reading is stale, undated, expired, or older than five minutes. Advice is suppressed.')
        elif len(weekly) > 1:
            row['message'] = 'Multiple overall weekly windows are ambiguous; no weekly advice provided.'
        elif weekly:
            row['status'] = 'ok'
        elif row['windows']:
            row['status'] = 'no_weekly_quota'
        else:
            row['message'] = 'No recognized overall quota windows. Unrecognized labels are not guessed.'
    return rows
