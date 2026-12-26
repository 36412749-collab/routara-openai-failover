"""Check a sanitized, request-correlated gateway trace. No network, dependencies or credentials."""
from pathlib import Path
import json
import sys


def classify(events):
    """A single client request, two attempts, and one final settlement."""
    if not isinstance(events, list) or len(events) != 3:
        return 'inconclusive'
    if any(not isinstance(e, dict) for e in events):
        return 'inconclusive'
    first, last, bill = events
    req = first.get('request')
    if not isinstance(req, str) or not req.strip() or any(e.get('request') != req for e in events):
        return 'inconclusive'
    if [e.get('kind') for e in events] != ['attempt', 'attempt', 'settled']:
        return 'inconclusive'
    if first.get('output_started') is not False:
        return 'unsafe_replay' if first.get('output_started') is True else 'inconclusive'
    fields = [(e.get('provider'), e.get('model')) for e in events]
    if any(not isinstance(x, str) or not x.strip() for pair in fields for x in pair):
        return 'inconclusive'
    if first.get('status') not in (402, 408, 429, 500, 502, 503, 504) or last.get('status') != 200:
        return 'inconclusive'
    if last.get('checked_text') is not True or fields[1] != fields[2]:
        return 'inconclusive'
    if first['model'] != last['model']:
        return 'model_changed'
    return 'provider_changed' if first['provider'] != last['provider'] else 'same_provider_retry'


if __name__ == '__main__':
    file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('trace-example.json')
    verdict = classify(json.loads(file.read_text(encoding='utf-8')))
    print(verdict)
    sys.exit(0 if verdict == 'provider_changed' else 1)
