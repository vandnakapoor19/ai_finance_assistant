import { createUuid } from './createUuid.ts';

export type MarketQuote = { symbol: string; price: number; change_percent: number; data_as_of: string; fetched_at: string; stale: boolean; cache_status: string; warning?: string };
export type GoalData = { projected_value: number; required_monthly_contribution: number; method: string; points: { month: number; value: number }[] };
export type AgentResponse = {
  answer: string; intents: string[]; degraded: boolean;
  sources: { title: string; url: string }[];
  outputs: { agent: string; data: Record<string, unknown> }[];
};
export type KnowledgeResponse = {
  articles: { id: string; title: string; text: string; category: string; review_status: string; publisher: string; url: string }[];
  categories: string[]; total: number; index: { backend: string };
};

let memorySessionId = '';
export function chatSessionId() {
  if (memorySessionId) return memorySessionId;
  try { memorySessionId = sessionStorage.getItem('finnie-api-session') || ''; } catch { /* memory fallback */ }
  if (!memorySessionId) memorySessionId = createUuid();
  try { sessionStorage.setItem('finnie-api-session', memorySessionId); } catch { /* memory fallback */ }
  return memorySessionId;
}
export function resetChatSession() {
  const previous = chatSessionId();
  memorySessionId = createUuid();
  try { sessionStorage.setItem('finnie-api-session', memorySessionId); } catch { /* memory fallback */ }
  return fetch('/api/sessions/' + previous, { method: 'DELETE', signal: AbortSignal.timeout(5000) }).then(response => {
    if (!response.ok) throw new Error('The saved conversation could not be deleted. Try again.');
  });
}
export async function requestJson<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, options);
  let data;
  try { data = await response.json(); } catch {
    if ([502, 503, 504].includes(response.status)) {
      throw new Error('The API is unavailable. Check that the FastAPI backend is running on port 8000, then retry.');
    }
    throw new Error(response.ok
      ? 'Expected an API response but received non-JSON content. Open the Vite development URL and check the /api proxy.'
      : 'The API returned HTTP ' + response.status + '. Check the backend terminal for details.');
  }
  if (!response.ok) {
    const detail = data && typeof data === 'object' ? data.detail : undefined;
    throw new Error(typeof detail === 'string' ? detail : Array.isArray(detail)
      ? detail.map((item: { msg?: string }) => item.msg || 'Invalid input').join('; ')
      : 'Unable to complete this request.');
  }
  return data as T;
}
export async function askSpecialist(input: Record<string, unknown>, signal?: AbortSignal) {
  return requestJson<AgentResponse>('/api/chat', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, signal,
    body: JSON.stringify({ ...input, ...(input.remember ? { session_id: chatSessionId() } : {}) }),
  });
}
