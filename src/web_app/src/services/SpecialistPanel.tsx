import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import MessageText from './MessageText';
import { askSpecialist, requestJson } from './specialistApi';
import type { AgentResponse, GoalData, MarketQuote, KnowledgeResponse } from './specialistApi';

type Props = { agent: string; onSourceOpen: (url: string) => void };
const money = (value: number) => value.toLocaleString(undefined, { maximumFractionDigits: 2 });

function Trend({ points, label }: { points: { x: string; y: number }[]; label: string }) {
  if (points.length < 2) return <p>Not enough observations to draw a chart.</p>;
  const low = Math.min(...points.map(p => p.y));
  const high = Math.max(...points.map(p => p.y));
  const span = high - low || 1;
  const coordinates = points.map((p, i) => `${50 + i / (points.length - 1) * 600},${190 - (p.y - low) / span * 160}`).join(' ');
  return <figure className="feature-chart">
    <figcaption>{label}</figcaption>
    <svg viewBox="0 0 700 240" role="img" aria-label={label}>
      <text x="3" y="25">{money(high)}</text><text x="3" y="205">{money(low)}</text>
      <path d="M50 20V195H650" fill="none" stroke="#a4b4ad" />
      <polyline points={coordinates} fill="none" stroke="#36766d" strokeWidth="3" />
      <text x="50" y="225">{points[0].x}</text><text x="570" y="225">{points.at(-1)?.x}</text>
    </svg>
    <details><summary>View chart data</summary><div className="feature-table-wrap"><table>
      <thead><tr><th>Period</th><th>Value</th></tr></thead>
      <tbody>{points.map(p => <tr key={p.x}><td>{p.x}</td><td>{money(p.y)}</td></tr>)}</tbody>
    </table></div></details>
  </figure>;
}

export default function SpecialistPanel({ agent, onSourceOpen }: Props) {
  const [symbol, setSymbol] = useState('SPY');
  const [question, setQuestion] = useState('');
  const [result, setResult] = useState<AgentResponse>();
  const [quotes, setQuotes] = useState<MarketQuote[]>([]);
  const [overviewNote, setOverviewNote] = useState('');
  const [history, setHistory] = useState<{ points: { date: string; close: number }[]; data_as_of: string; stale: boolean; warning?: string; symbol: string }>();
  const [library, setLibrary] = useState<KnowledgeResponse>();
  const [category, setCategory] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [remember, setRemember] = useState(false);
  const [goal, setGoal] = useState({ initial: '1000', monthly_contribution: '200', target: '15000', years: '5', annual_return_percent: '0', inflation_percent: '0' });
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);

  async function perform(action: (signal: AbortSignal) => Promise<void>) {
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    setBusy(true); setError('');
    try { await action(current.signal); }
    catch (e) { if (!current.signal.aborted) setError(e instanceof Error ? e.message : 'Request failed.'); }
    finally { if (!current.signal.aborted) setBusy(false); }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void perform(async signal => {
      const response = await askSpecialist({
        agent, question: question.trim() || (agent === 'goals' ? 'Explain this savings projection.' : 'Explain the available data.'),
        ...(agent === 'goals' ? { goal: Object.fromEntries(Object.entries(goal).map(([k, v]) => [k, Number(v)])) } : {}),
        ...(['market', 'news'].includes(agent) ? { symbol } : {}), remember,
      }, signal);
      setResult(response);
    });
  }

  const goalData = result?.outputs.find(o => o.agent === 'goals')?.data as GoalData | undefined;
  const quote = result?.outputs.find(o => o.agent === 'market')?.data as MarketQuote | undefined;
  const titles: Record<string, string> = { market: 'Market overview', goals: 'Plan a savings goal', news: 'Financial news', tax: 'Understand tax concepts', knowledge: 'Learning library' };
  return <section className="feature-panel">
    <h2>{titles[agent]}</h2>
    {agent === 'knowledge' ? <>
      <p>Beginner articles with explanations, illustrative examples, and knowledge checks. Reference publishers did not author or endorse these articles. The initial collection has received an AI editorial pass, not human review.</p>
      <form className="feature-form" onSubmit={e => { e.preventDefault(); void perform(async signal => {
        setLibrary(await requestJson<KnowledgeResponse>(`/api/knowledge?q=${encodeURIComponent(question)}&category=${encodeURIComponent(category)}`, { signal }));
      }); }}>
        <label>Search topics<input value={question} onChange={e => setQuestion(e.target.value)} maxLength={300} /></label>
        <label>Category<select value={category} onChange={e => setCategory(e.target.value)}>
          <option value="">All topics</option>{(library?.categories ?? ['stocks', 'bonds', 'etfs', 'cash', 'basics', 'portfolio', 'goals', 'retirement', 'tax', 'markets', 'alternatives']).map(c => <option key={c}>{c}</option>)}
        </select></label>
        <button disabled={busy}>Browse articles</button>
      </form>
      {library && <><p>{library.articles.length} results ? Retrieval: {library.index.backend}</p>
        <details><summary>Financial glossary</summary>
          <Glossary onSourceOpen={onSourceOpen} />
        </details>
        {library.articles.map(a => <article className="feature-article" key={a.id}>
          <small>{a.category} ? {a.review_status}</small><h3>{a.title}</h3><p>{a.text}</p>
          <a href={a.url} target="_blank" rel="noopener noreferrer" onClick={() => onSourceOpen(a.url)}>Reference: {a.publisher}</a>
        </article>)}
        {!library.articles.length && <p>No matching articles. Try a broader topic.</p>}
      </>}
    </> : <>
      {agent === 'market' && <>
        <p>Explore broad U.S. market ETF proxies. Quotes can be delayed or end-of-day; these are not index levels.</p>
        <button className="feature-button" disabled={busy} onClick={() => void perform(async signal => {
          const data = await requestJson<{ quotes: MarketQuote[]; failures: { symbol: string; message: string }[]; note: string }>('/api/market/overview', { signal });
          setQuotes(data.quotes); setOverviewNote(data.note + ' ' + data.failures.map(f => f.symbol + ': ' + f.message).join(' '));
        })}>Load market overview</button>
        <p role="status">{overviewNote}</p>
        <div className="feature-stats">{quotes.map(q => <Quote key={q.symbol} quote={q} />)}</div>
      </>}
      {agent === 'goals' && <p>Change the assumptions to explore a scenario. Returns are uncertain; the default scenario assumes no growth. Contributions occur at month end.</p>}
      {agent === 'news' && <p>Attributed publisher summaries from Alpha Vantage. Endpoint access depends on your API plan.</p>}
        {agent === 'tax' && <p>General U.S. tax concepts from local educational articles. Verify current rules for your tax year and jurisdiction.</p>}
      <form className="feature-form" onSubmit={submit}>
        {['market', 'news'].includes(agent) && <label>Ticker<input value={symbol} onChange={e => setSymbol(e.target.value.toUpperCase())} required maxLength={20} pattern="[A-Z0-9][A-Z0-9.:-]{0,19}" /></label>}
        {agent === 'goals' && <div className="goal-inputs">
          {Object.entries(goal).map(([key, value]) => {
            const fields: Record<string, [string, number, number]> = { initial: ['Starting balance (USD)', 0, 1e12], monthly_contribution: ['Monthly savings (USD)', 0, 1e9], target: ['Target (future USD)', 0.01, 1e15], years: ['Years', 1, 60], annual_return_percent: ['Assumed annual return (%)', -50, 50], inflation_percent: ['Assumed annual inflation (%)', 0, 20] };
            return <label key={key}>{fields[key][0]}<input type="number" required min={fields[key][1]} max={fields[key][2]} step={key === 'years' ? '1' : '0.01'} value={value} onChange={e => setGoal(previous => ({ ...previous, [key]: e.target.value }))} /></label>;
          })}
        </div>}
        <label>{agent === 'tax' ? 'Your question' : 'Question (optional)'}<input value={question} maxLength={4000} required={agent === 'tax'} onChange={e => setQuestion(e.target.value)} placeholder={agent === 'tax' ? 'What is cost basis?' : 'What should I understand about this?'} /></label>
        <label className="feature-remember"><input type="checkbox" checked={remember} onChange={e => setRemember(e.target.checked)} /> Remember this conversation locally for up to 7 days</label>
        <button disabled={busy}>{agent === 'goals' ? 'Project my goal' : agent === 'news' ? 'Load news digest' : 'Ask this specialist'}</button>
      </form>
      {result && <article className="feature-result">
        <small>Contributors: {result.intents.join(', ')}{result.degraded ? ' ? Limited response' : ''}</small>
        {quote?.price !== undefined && <Quote quote={quote} />}
        <MessageText text={result.answer} onSourceOpen={onSourceOpen} />
        {goalData?.points && <>
          <div className="feature-stats"><div>Projected balance<strong>USD {money(goalData.projected_value)}</strong></div><div>Monthly savings to target<strong>USD {money(goalData.required_monthly_contribution)}</strong></div></div>
          <Trend points={goalData.points.map(p => ({ x: 'Year ' + p.month / 12, y: p.value }))} label="Illustrative balance by year (USD)" />
          <p>{goalData.method}</p>
        </>}
        <div>{result.sources.map((source, i) => <a className="feature-source" key={i} href={source.url} target="_blank" rel="noopener noreferrer" onClick={() => onSourceOpen(source.url)}>{source.title}</a>)}</div>
      </article>}
      {agent === 'market' && <div className="feature-history">
        <button className="feature-button" disabled={busy} onClick={() => void perform(async signal => {
          setHistory(await requestJson(`/api/market/${encodeURIComponent(symbol)}/history`, { signal }));
        })}>Load daily history for {symbol || 'ticker'}</button>
        {history && <><p>{history.symbol} ? Provider date: {history.data_as_of}{history.stale ? ' ? Stale cached data' : ''}</p>
          {history.warning && <p>{history.warning}</p>}
          <Trend points={history.points.map(p => ({ x: p.date, y: p.close }))} label={history.symbol + ' daily closes, listing currency'} />
        </>}
      </div>}
    </>}
    {busy && <p role="status">Loading?</p>}
    {error && <p role="alert" className="error-message">{error}</p>}
  </section>;
}

function Quote({ quote: q }: { quote: MarketQuote }) {
  return <article className="quote-card"><h3>{q.symbol}</h3><strong>{money(q.price)}</strong>
    <p>{q.change_percent >= 0 ? '+' : ''}{q.change_percent.toFixed(2)}% for reported session</p>
    <small>Provider date: {q.data_as_of}<br />Fetched: {new Date(q.fetched_at).toLocaleString()}<br />
      {q.stale ? 'Stale cached data' : q.cache_status === 'cached' ? 'Cached response' : 'Fetched response'}</small>
    {q.warning && <p>{q.warning}</p>}
  </article>;
}

function Glossary({ onSourceOpen }: { onSourceOpen: (url: string) => void }) {
  const [terms, setTerms] = useState<{ term: string; definition: string; url: string }[]>([]);
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    requestJson<{ terms: typeof terms }>('/api/glossary', { signal: controller.signal }).then(data => setTerms(data.terms)).catch(() => { if (!controller.signal.aborted) setError('Unable to load glossary.'); });
    return () => controller.abort();
  }, []);
  return <><p role="status">{error}</p><dl>{terms.map(t => <div key={t.term}><dt><a href={t.url} target="_blank" rel="noopener noreferrer" onClick={() => onSourceOpen(t.url)}>{t.term}</a></dt><dd>{t.definition}</dd></div>)}</dl></>;
}
