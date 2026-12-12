import test from 'node:test';
import assert from 'node:assert/strict';
import { requestJson, askSpecialist, resetChatSession } from '../src/services/specialistApi.ts';

test('API validation details become readable user errors', async () => {
  const original = globalThis.fetch;
  try {
    globalThis.fetch = async () => new Response(JSON.stringify({ detail: [{ msg: 'Target must be positive' }] }), { status: 422 });
    await assert.rejects(() => requestJson('/api/goals/project'), /Target must be positive/);
    globalThis.fetch = async () => new Response('not-json', { status: 502 });
    await assert.rejects(() => requestJson('/api/chat'), /FastAPI backend is running on port 8000/);
    globalThis.fetch = async () => new Response('<html>Frontend</html>', { status: 200 });
    await assert.rejects(() => requestJson('/api/chat'), /Vite development URL/);
  } finally { globalThis.fetch = original; }
});

test('conversation memory is opt-in and reuses the same session', async () => {
  const original = globalThis.fetch;
  const requests = [];
  try {
    globalThis.fetch = async (_url, options) => {
      requests.push(JSON.parse(options.body));
      return Response.json({ answer: 'Example', intents: ['tax'], outputs: [], sources: [], degraded: false });
    };
    await askSpecialist({ question: 'Cost basis?', agent: 'tax', remember: false });
    await askSpecialist({ question: 'Cost basis?', agent: 'tax', remember: true });
    await askSpecialist({ question: 'And gains?', agent: 'tax', remember: true });
    assert.equal(requests[0].session_id, undefined);
    assert.ok(requests[1].session_id);
    assert.equal(requests[1].session_id, requests[2].session_id);
  } finally { globalThis.fetch = original; }
});

test('clearing a saved conversation reports server deletion failure', async () => {
  const original = globalThis.fetch;
  try {
    globalThis.fetch = async () => new Response('', { status: 503 });
    await assert.rejects(() => resetChatSession(), /could not be deleted/);
  } finally { globalThis.fetch = original; }
});
