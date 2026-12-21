"""Refresh with git show fdcab16:room.json | python3 extract-activity.py > src/calls.js
Keep only numeric times, fixed role/tool indices and the error bit.
"""
from datetime import datetime
import json
import sys

roles = ['Conductor', 'Builder', 'Optimizer', 'Verifier', 'Evaluator']
tools = ['shell', 'read', 'edit', 'write', 'execute']
calls, results = {}, {}
for message in json.load(sys.stdin)['messages']:
    kind = message['messageType']
    if kind not in ('tool_call', 'tool_result'):
        continue
    try:
        payload = json.loads(message['content'])
    except json.JSONDecodeError:
        if kind == 'tool_result':
            continue
        raise
    key = (roles.index(message['senderName']), payload['tool_call_id'])
    t = datetime.fromisoformat(message['insertedAt'].replace('Z', '+00:00'))
    assert t.date().isoformat() == '2026-12-21' and t.utcoffset().total_seconds() == 0
    ms = 1000*(t.hour*3600 + t.minute*60 + t.second) + t.microsecond//1000
    if kind == 'tool_call':
        assert key not in calls
        calls[key] = (ms, tools.index(payload['name']))
    else:
        assert key not in results and isinstance(payload['is_error'], bool)
        results[key] = (ms, int(payload['is_error']))

assert len(calls) == 1794 and len(results) == 1793 and results.keys() <= calls.keys()
rows = [[] for _ in roles]
for key, (start, tool) in calls.items():
    end, error = results.get(key, (0, 0))
    assert not end or end >= start
    rows[key[0]].append([start, tool, end, error])
print('// Run 08 · UTC milliseconds, tool index, result time (0 if missing), error bit.')
print('const callTimes=' + json.dumps([sorted(row) for row in rows], separators=(',', ':')) + ';')
