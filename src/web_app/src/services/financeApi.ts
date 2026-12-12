import { askSpecialist } from './specialistApi';

type ChatMessage = {
  role: 'user' | 'assistant';
  content: string;
};

export async function askFinanceQuestion(
  question: string, history: ChatMessage[] = [], holdings?: Holding[],
  routeAutomatically = false, remember = false,
): Promise<string> {
  const result = await askSpecialist({ question, history, agent: routeAutomatically ? 'auto' : 'finance',
    ...(holdings?.length ? { holdings } : {}), remember: remember && !holdings?.length });
  if (typeof result.answer !== 'string' || !result.answer.trim()) throw new Error('The backend returned an empty answer.');
  const extraSources = result.sources.filter(source => !result.answer.includes(source.url));
  const attribution = result.intents.some(intent => intent !== 'finance' && intent !== 'portfolio')
    ? 'Contributors: ' + result.intents.join(', ') + '\n\n' : '';
  return attribution + result.answer + (extraSources.length ? '\n\nReferences:\n' + extraSources.map(s => s.title + ': ' + s.url).join('\n') : '');
}

export type Holding = {
  symbol: string;
  value: number;
  name?: string;
  account_type?: string;
  shares?: number;
  cost_basis_per_share?: number;
  acquisition_date?: string;
  asset_class: 'Stocks' | 'International stocks' | 'Bonds' | 'Cash' | 'Real estate' | 'Precious metals' | 'Crypto' | 'Other';
};
export type Allocation = { label: string; value: number; percent: number };
export type PortfolioResult = {
  answer: string;
  degraded: boolean;
  analysis: {
    total_value: number;
    holding_count: number;
    allocations: Allocation[];
    positions: Allocation[];
    warnings: string[];
  };
};

export async function analyzePortfolio(
  question: string, history: ChatMessage[], holdings: Holding[],
): Promise<PortfolioResult> {
  const response = await fetch('/api/portfolio-analysis', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, history, holdings }),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Check your holdings and try again.');
  }
  return data as PortfolioResult;
}


export type EducationalSource = { id: number; title: string; publisher: string; url: string };
export type PortfolioExplanation = {
  sections: { title: string; text: string; citations: number[] }[];
  sources: EducationalSource[];
};
export async function explainPortfolio(holdings: Holding[], signal?: AbortSignal): Promise<PortfolioExplanation> {
  const response = await fetch('/api/portfolio-explanation', {
    signal,
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question: 'Explain my portfolio observations', holdings }),
  });
  if (!response.ok) throw new Error('Unable to explain this snapshot. Check your holdings and try again.');
  return response.json();
}
