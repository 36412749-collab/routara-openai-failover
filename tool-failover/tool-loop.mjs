// Node.js 20+. Offline by default. --live sends two billable requests.
import assert from 'node:assert/strict';

const model = process.env.ROUTARA_MODEL || 'openai-gpt-5-4-mini';
const tools = [{ type: 'function', function: {
  name: 'warehouse_hours',
  description: 'Look up opening hours in the demo warehouse list.',
  parameters: {
    type: 'object', properties: { city: { type: 'string', enum: ['Oslo'] } },
    required: ['city'], additionalProperties: false
  }
} }];
const messages = [{ role: 'user', content: 'When does the Oslo warehouse open? Use the tool.' }];
const first = { model, messages, tools, stream: false,
  tool_choice: { type: 'function', function: { name: 'warehouse_hours' } } };

function check(message) {
  const calls = message?.tool_calls;
  if (message?.role !== 'assistant' || !Array.isArray(calls) || calls.length !== 1)
    throw Error('Expected one assistant tool call');
  const call = calls[0];
  if (call?.type !== 'function' || typeof call.id !== 'string' || !call.id.trim() ||
      call.function?.name !== 'warehouse_hours' || typeof call.function.arguments !== 'string')
    throw Error('Unexpected tool or missing call ID');
  const args = JSON.parse(call.function.arguments);
  if (!args || Object.keys(args).length !== 1 || args.city !== 'Oslo')
    throw Error('Arguments outside the demo scope');
  return { id: call.id, city: args.city };
}

function followUp(assistant) {
  const { id, city } = check(assistant);
  // A read-only fixture. Never dispatch arbitrary code named by a model.
  const result = { city, opens_local: '09:00', fixture: true };
  return { model, tools, stream: false, tool_choice: 'none', messages: [
    ...messages, assistant, { role: 'tool', tool_call_id: id, content: JSON.stringify(result) }
  ] };
}

async function post(body) {
  if (!process.env.ROUTARA_API_KEY) throw Error('Set ROUTARA_API_KEY for --live');
  const res = await fetch('https://api.routara.ai/v1/chat/completions', {
    method: 'POST', redirect: 'error', signal: AbortSignal.timeout(60000),
    headers: { 'content-type': 'application/json', authorization: 'Bearer ' + process.env.ROUTARA_API_KEY },
    body: JSON.stringify(body)
  });
  console.log('HTTP', res.status, 'request ID', res.headers.get('x-request-id') || 'unavailable');
  if (!res.ok) throw Error('Stop and check the response status and usage before retrying');
  return (await res.json()).choices?.[0]?.message;
}

if (process.argv.includes('--live')) {
  const assistant = await post(first);
  const answer = await post(followUp(assistant));
  if (!answer?.content?.trim() || answer.tool_calls?.length) throw Error('Expected a final text answer');
  console.log(answer.content);
} else {
  const sample = { role: 'assistant', content: null, tool_calls: [
    { id: 'demo_1', type: 'function', function: { name: 'warehouse_hours', arguments: '{"city":"Oslo"}' } }
  ] };
  const next = followUp(sample);
  assert.equal(next.messages[2].tool_call_id, sample.tool_calls[0].id);
  assert.equal(JSON.parse(next.messages[2].content).opens_local, '09:00');
  for (const bad of ['{','null','{"city":"Lima"}','{"city":"Oslo","write":true}']) {
    const copy = structuredClone(sample);
    copy.tool_calls[0].function.arguments = bad;
    assert.throws(() => followUp(copy));
  }
  for (const mutate of [c => c.id = '', c => c.function.name = 'delete', c => c.type = 'other']) {
    const copy = structuredClone(sample);
    mutate(copy.tool_calls[0]);
    assert.throws(() => followUp(copy));
  }
  assert.throws(() => followUp({ ...sample, tool_calls: [...sample.tool_calls, ...sample.tool_calls] }));
  console.log('Offline: one valid follow-up and eight rejected cases. No requests sent.');
}