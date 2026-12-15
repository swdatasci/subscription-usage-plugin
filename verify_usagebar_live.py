"""Real CLI integration checks; configure all three providers before running."""
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).parent / 'plugins/subscription-usage/scripts'))
import usagebar
from usage import get_usage

report, error = usagebar.read_report()
assert error is None, error
rows = get_usage(backend='ai-usagebar')['providers']
for row in rows:
    assert row['status'] == 'ok', row
    provider = row['provider']
    entry_id = os.environ.get('SUB_USAGE_AI_USAGEBAR_' + provider.upper() + '_ID', usagebar.IDS[provider])
    entry = next(e for e in report['entries'] if e['id'] == entry_id)
    metric = next(m for m in entry['metrics'] if usagebar.LABELS[provider].get(m['label']) == 'weekly')
    pct = metric.get('percent_precise', metric['percent'])
    if metric.get('reading') == 'left':
        pct = 100 - pct
    assert row['weekly_used_percent'] == round(pct, 2)
    assert row['source'] == 'ai-usagebar'
    print(provider, 'matches real CLI report', row['weekly_used_percent'])
assert get_usage(backend='ai-usagebar', include_advice=False)['providers'] == [
    {k: v for k, v in row.items() if k != 'advice'} for row in rows]
# A real report with no matching account must fail closed, never select another.
missing = 'subscription-usage-verification-absent-account'
assert all(e['id'] != missing for e in report['entries'])
os.environ['SUB_USAGE_AI_USAGEBAR_CODEX_ID'] = missing
row = get_usage('codex', backend='ai-usagebar')['providers'][0]
assert row['status'] == 'unavailable' and row['weekly_used_percent'] is None
assert row['advice']['signal'] == 'insufficient_data'
# Exercise the real OS missing-executable path; no fake process or payload.
with tempfile.TemporaryDirectory() as folder:
    os.environ['SUB_USAGE_AI_USAGEBAR_BIN'] = str(Path(folder) / 'absent-executable')
    row = get_usage('codex', backend='ai-usagebar')['providers'][0]
    assert row['status'] == 'unavailable' and row['source'] == 'ai-usagebar'
    assert 'not found' in row['message']
print('PASS: real report parity, advice toggle, absent account, missing executable, no silent fallback')
