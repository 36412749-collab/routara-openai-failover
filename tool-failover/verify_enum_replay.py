"""Check the published operator fixtures offline. This does not send a request."""
from decimal import Decimal
from pathlib import Path
import json

root = Path(__file__).resolve().parent
before = json.loads((root / 'three-models.json').read_text('utf8'))
report = json.loads((root / 'enum-replay.json').read_text('utf8'))
failures = {r['n']:r for r in before['requests'] if r['result']=='both_rejected'}
assert len(failures)==9
assert len(report['observations'])==20
settlements = set()
total = Decimal(0)
for wave in (1,2):
    assert sorted(r['source'] for r in report['observations'] if r['wave']==wave)==sorted(failures)
for r in report['observations']:
    old = before['requests'][r['source']-1]
    request = report['fixtures'][r['fixture']]
    assert request['model']==old['model'] and r['route_model_matches']
    alias={'google-gemini-3-5-flash':'gemini-3.5-flash', 'openai-gpt-5-4-mini':'gpt-5.4-mini-2026-03-17'}
    assert r['delivered_model'] in [request['model'], alias.get(request['model'])]
    assert old['transport']==('SSE' if request['stream'] else 'JSON')
    if r['wave']!='control':
        assert old['client_status']==503 and old['unsuccessful_route_statuses']==[200,200]
        assert old['rejected_arguments']==2 and old['settlement'] is None
    schema = request['tools'][0]['function']['parameters']
    assert schema['required']==['city'] and schema['additionalProperties'] is False
    field = schema['properties']['city']
    deny = schema.get('not',{}).get('properties',{}).get('city',{}).get('enum',[])
    valid = [s for s in field['enum'] if s not in deny and len(s)<=field.get('maxLength',len(s))]
    assert r['arguments'].keys()=={'city'} and r['arguments']['city'] in valid
    assert r['status']==200 and r['call_count']==r['bill_count']==1
    assert r['settlement'] and r['settlement'] not in settlements
    settlements.add(r['settlement'])
    assert Decimal(r['charge_usd'])>0
    total += Decimal(r['charge_usd'])
assert total==Decimal(report['total_usd'])
print(f"PASS. 9 prior failures, 18 replays, 2 controls, {len(settlements)} charges totaling USD {total}.")
