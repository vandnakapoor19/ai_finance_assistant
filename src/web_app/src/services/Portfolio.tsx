import { useEffect, useRef, useState } from 'react';
import type { Holding, PortfolioExplanation } from './financeApi';
import { explainPortfolio } from './financeApi';
import SourceCards from './SourceCards';
import { holdingTerm, accounts, assetLabels, blankRow, columns, normalizeRows, samplePortfolios, sampleRows, summarize, vehicles } from './portfolioData';
import type { Row, SamplePortfolioId } from './portfolioData';

type Props = { onChange: (holdings: Holding[]) => void; disabled: boolean; onExplained: () => void; onSourceOpen: (url: string) => void; onAsk: () => void };
const colors = ['#91c3c7', '#69aab8', '#438ba3', '#39738b', '#36766d', '#b9cfa5', '#aaa0c1', '#d5bb88'];
const money = (n: number) => new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 2 }).format(n);

export default function Portfolio({ onChange, disabled, onExplained, onSourceOpen, onAsk }: Props) {
  const [explanation, setExplanation] = useState<PortfolioExplanation>();
  const [explaining, setExplaining] = useState(false);
  const [explanationError, setExplanationError] = useState('');
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);
  async function explain() {
    const controller = new AbortController(); request.current = controller;
    setExplaining(true); setExplanationError('');
    try {
      const next = await explainPortfolio(holdings, controller.signal);
      if (!controller.signal.aborted) { setExplanation(next); onExplained(); }
    } catch (error) {
      if (!controller.signal.aborted) setExplanationError((error as Error).message);
    } finally { setExplaining(false); }
  }
  const [sampleId, setSampleId] = useState<SamplePortfolioId>('balanced');
  const [mode, setMode] = useState('manual');
  const [rows, setRows] = useState<Row[]>([blankRow()]);
  let validation = ''; let holdings: Holding[] = [];
  try { holdings = normalizeRows(rows); } catch (error) { validation = (error as Error).message; }
  const summary = holdings.length ? summarize(rows, holdings) : undefined;
  function commit(next: Row[]) {
    setRows(next); setExplanation(undefined); setExplanationError('');
    try { onChange(normalizeRows(next)); } catch { onChange([]); }
  }
  function update(index: number, column: keyof Row, value: string) {
    commit(rows.map((row, i) => i === index ? { ...row, [column]: value } : row));
  }
  const gradient = summary?.assets.map((item, i) => {
    const start = summary.assets.slice(0, i).reduce((sum, asset) => sum + asset.percent, 0);
    const end = start + item.percent;
    return `${colors[i % colors.length]} ${start}% ${end}%`;
  }).join(', ');

  return <section className="portfolio-panel" aria-label="Your portfolio">
    <h1>Your portfolio</h1>
    <p>Everything you own: investments, retirement and education accounts, savings, property, gold, and crypto.</p>
    <p className="portfolio-privacy">Values stay in memory until reload and are not saved in browser storage.
      Asking the agent sends your portfolio snapshot and conversation to the backend and AI provider.</p>
    <fieldset disabled={disabled || explaining} className="portfolio-inputs">
      <legend>How do you want to provide it?</legend>
      <div className="portfolio-modes">
        {[['sample', 'Use a sample'], ['manual', 'Type it in']].map(([id, label]) => <label key={id}>
          <input type="radio" name="portfolio-mode" value={id} checked={mode === id} onChange={() => {
            setMode(id); if (id === 'sample') commit(sampleRows(sampleId));
          }} /> {label}
        </label>)}
      </div>
      {mode === 'sample' && <label className="sample-selector">Sample portfolio
        <select value={sampleId} onChange={event => {
          const id = event.target.value as SamplePortfolioId;
          setSampleId(id); commit(sampleRows(id));
        }}>
          {samplePortfolios.map(sample => <option key={sample.id} value={sample.id}>{sample.label}</option>)}
        </select>
      </label>}
      {mode === 'sample' && <p className="sample-note">Illustrative sample with fictional prices, not live market quotes. You can edit every row.</p>}
      <details className="column-help">
        <summary>What goes in each column?</summary>
        <ul>
          <li>Required: name and asset_class. Ticker is optional for property, savings, or other assets.</li>
          <li>Asset classes: {Object.keys(assetLabels).join(', ')}.</li>
          <li>Vehicles: {vehicles.join(', ')}. Accounts: {accounts.join(', ')}.</li>
          <li>Shares default to 1. Enter current_value, or shares and current_price. Current value takes precedence if both are provided.</li>
          <li>Cost basis per share and acquisition date (YYYY-MM-DD) are optional. Missing basis is not treated as zero.</li>
          <li>Use USD throughout. Numbers accept up to four decimal places. Prices are supplied by you; no live prices are fetched.</li>
        </ul>
      </details>
      <div className="portfolio-table-scroll">
        <table className="portfolio-editor">
          <caption className="sr-only">Edit portfolio holdings</caption>
          <thead><tr>{columns.map(c => <th key={c} scope="col">{c.replaceAll('_', ' ')}</th>)}<th scope="col">Actions</th></tr></thead>
          <tbody>{rows.map((row, index) => <tr key={index}>
            {columns.map(column => <td key={column}>
              {['asset_class', 'vehicle', 'account_type'].includes(column) ? <select aria-label={`Row ${index + 1} ${column}`} value={row[column]}
                onChange={e => update(index, column, e.target.value)}>
                {(column === 'asset_class' ? Object.keys(assetLabels) : column === 'vehicle' ? vehicles : accounts).map(value => <option key={value}>{value}</option>)}
              </select> : <input aria-label={`Row ${index + 1} ${column}`} value={row[column]}
                type={column === 'acquisition_date' ? 'date' : ['shares', 'cost_basis_per_share', 'current_value', 'current_price'].includes(column) ? 'number' : 'text'}
                min="0" step="0.0001" maxLength={column === 'ticker' ? 30 : 120}
                onChange={e => update(index, column, e.target.value)} />}
            </td>)}
            <td><button type="button" aria-label={`Remove holding ${index + 1}`} onClick={() => commit(rows.filter((_, i) => i !== index))}>Remove</button></td>
          </tr>)}</tbody>
        </table>
      </div>
      <button type="button" disabled={rows.length >= 100} onClick={() => commit([...rows, blankRow()])}>Add holding</button>
    </fieldset>
    {validation && <p className="portfolio-validation" role="status">{validation}</p>}
    {summary && <section aria-label="Portfolio dashboard" className="portfolio-dashboard">
      <div className="portfolio-stats">
        <div><span>Total value</span><strong>{money(summary.total)}</strong></div>
        <div><span>Holdings / lots</span><strong>{holdings.length}</strong></div>
        <div><span>Unrealized gain/loss</span><strong>{summary.gain === null ? 'Unavailable' : money(summary.gain)}</strong>
          <small>Basis known for {summary.knownCount} of {holdings.length} rows{summary.knownCount < holdings.length ? ' (partial total)' : ''}</small></div>
      </div>
      <div className="portfolio-charts">
        <section><h2>By asset type</h2><div className="donut-layout">
          <div className="portfolio-donut" role="img" aria-label={summary.assets.map(a => `${a.label} ${a.percent.toFixed(1)}%`).join(', ')}
            style={{ background: `conic-gradient(${gradient})` }}><div>Asset mix</div></div>
          <ul className="chart-legend">{summary.assets.map((item, i) => <li key={item.label}>
            <span className="legend-dot" style={{ background: colors[i % colors.length] }} />{item.label} <strong>{item.percent.toFixed(1)}%</strong>
          </li>)}</ul>
        </div></section>
        <section><h2>By purpose (account type)</h2>{summary.purposes.map(item => <div className="purpose-bar" key={item.label}>
          <div><span>{item.label}</span><strong>{item.percent.toFixed(1)}%</strong></div>
          <progress max={100} value={item.percent} aria-label={`${item.label} allocation`} />
        </div>)}</section>
      </div>
      <button type="button" className="explain-button" disabled={disabled || explaining} onClick={onAsk}>Ask about this portfolio in Finance Q&A</button>
      <h2>Holdings</h2>
      <div className="portfolio-table-scroll"><table className="portfolio-results">
        <thead><tr>{['Holding', 'Type', 'Account', 'Value', 'Share', 'Gain/loss', 'Held since', 'Term', 'Valued from'].map(h => <th scope="col" key={h}>{h}</th>)}</tr></thead>
        <tbody>{summary.positions.map((h, i) => <tr key={i}>
          <td>{h.name}{rows[i].ticker && <small>{rows[i].ticker.toUpperCase()}</small>}</td><td>{h.asset_class}</td><td>{h.account_type}</td>
          <td>{money(h.value)}</td><td><progress aria-label={`${h.name} share`} max={100} value={h.percent} /> {h.percent.toFixed(1)}%</td>
          <td>{h.gain === null ? 'Unknown basis' : money(h.gain)}</td><td>{h.acquisition_date || 'Not supplied'}</td><td>{holdingTerm(h)}</td><td>{h.valuedFrom}</td>
        </tr>)}</tbody>
      </table></div>
      <p className="portfolio-privacy">Term is an educational U.S. holding-period label as of today for ordinary purchases, not a sale or tax calculation. Special rules can change the result. Retirement account labels do not determine withdrawal taxes.</p>
      <h2>Observations (facts about the mix, not recommendations)</h2>
      <ul>
        {summary.positions.filter(h => h.percent > 20).map((h, i) => <li key={i}>{h.name} accounts for {h.percent.toFixed(1)}% of supplied value.</li>)}
        {summary.assets.filter(a => a.label === 'Crypto').map(a => <li key={a.label}>Crypto is {a.percent.toFixed(1)}% of supplied value. Crypto assets can be highly volatile and speculative.</li>)}
        <li>The 20% concentration flag is an illustrative app threshold, not a regulatory limit or a recommendation.</li>
        <li>{summary.assets.length} asset {summary.assets.length === 1 ? 'class is' : 'classes are'} represented. Funds may overlap in underlying investments.</li>
        <li>These are facts about the supplied mix. Allocation alone does not measure suitability or future returns.</li>
      </ul>
      <button className="explain-button" type="button" onClick={explain} disabled={disabled || explaining}>
        {explaining ? 'Preparing explanation...' : 'Explain these in plain language'}
      </button>
      {explaining && <p role="status">Preparing source-backed explanations...</p>}
      {explanationError && <p className="error-message" role="alert">{explanationError}</p>}
      {explanation && <SourceCards explanation={explanation} onSourceOpen={onSourceOpen} />}
    </section>}
  </section>;
}
