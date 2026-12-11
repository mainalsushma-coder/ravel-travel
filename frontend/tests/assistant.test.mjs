import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { buildAssistantChatPayload, ProposalActionRunner, sendAssistantTurn } from '../src/api/assistantWorkflow.js';

const turns = [
  { role: 'user', content: 'Plan a trip to Kyoto' },
  { role: 'assistant', content: 'What dates are you considering?' },
  { role: 'user', content: 'April for five days' },
];

test('assistant chat payload preserves the conversation ID and prior history', () => {
  const payload = buildAssistantChatPayload(turns, 'April for five days', 'trip-7', 'conversation-abc123');
  assert.deepEqual(payload, {
    message: 'April for five days',
    history: turns.slice(0, 2),
    trip_id: 'trip-7',
    conversation_id: 'conversation-abc123',
  });
});

test('assistant chat omits absent trip and conversation IDs and bounds history', () => {
  const longHistory = Array.from({ length: 25 }, (_, index) => ({ role: index % 2 ? 'assistant' : 'user', content: `turn ${index}` }));
  const payload = buildAssistantChatPayload([...longHistory, { role: 'user', content: 'latest' }], 'latest', '', null);
  assert.equal(payload.trip_id, null);
  assert.equal(payload.conversation_id, null);
  assert.equal(payload.history.length, 20);
  assert.equal(payload.history.at(-1).content, 'turn 24');
});

test('chat turn returns follow-up, research, and proposal fields untouched', async () => {
  const response = { answer: 'Kyoto has several neighborhoods.', follow_up_question: 'Which pace do you prefer?', research: { results: [{ title: 'Visitor guide' }], limitations: ['Search is limited'] }, requires_confirmation: true, proposal_id: 'proposal-1', conversation_id: 'conversation-abc123' };
  let sent;
  const result = await sendAssistantTurn(async payload => { sent = payload; return response; }, turns, 'April for five days', '', null);
  assert.equal(sent.message, 'April for five days');
  assert.equal(result.response.follow_up_question, response.follow_up_question);
  assert.deepEqual(result.response.research, response.research);
  assert.equal(result.response.proposal_id, 'proposal-1');
});

test('proposal confirmation and discard require and report the backend status', async () => {
  const runner = new ProposalActionRunner();
  assert.deepEqual(await runner.run('p1', 'confirm', async () => ({ status: 'confirmed', itinerary: [] })), { status: 'confirmed', itinerary: [] });
  assert.deepEqual(await runner.run('p2', 'discard', async () => ({ status: 'discarded' })), { status: 'discarded' });
  await assert.rejects(runner.run('p3', 'confirm', async () => ({ status: 'pending' })), /did not confirm/);
});

test('duplicate concurrent proposal actions make only one API request', async () => {
  const runner = new ProposalActionRunner();
  let release;
  let calls = 0;
  const api = () => { calls += 1; return new Promise(resolve => { release = () => resolve({ status: 'confirmed' }); }); };
  const first = runner.run('p1', 'confirm', api);
  const second = await runner.run('p1', 'confirm', api);
  assert.equal(second, false);
  assert.equal(calls, 1);
  release();
  assert.equal((await first).status, 'confirmed');
});

test('assistant page includes accessible chat controls, retry, source labeling, and proposal actions', async () => {
  const source = await readFile(new URL('../src/components/AssistantPage.tsx', import.meta.url), 'utf8');
  for (const text of ['Message the RAVEL Assistant', 'onKeyDown', 'Retry', 'Web research', 'Unverified search results', 'Confirm Changes', 'Discard Proposal', 'scrollIntoView', 'New conversation']) assert.ok(source.includes(text), `Missing assistant page feature: ${text}`);
});
