import type { Holding } from './financeApi';

export const assetLabels = { us_equity: 'Stocks', intl_equity: 'International stocks', bond: 'Bonds', cash: 'Cash', real_estate: 'Real estate', precious_metals: 'Precious metals', crypto: 'Crypto', other: 'Other' } as const;
export const vehicles = ['stock', 'etf', 'mutual_fund', 'bond', 'cash', 'property', 'metal', 'crypto', 'other'];
export const accounts = ['brokerage', '401k', '403b', 'ira', 'roth_ira', '529', 'hsa', 'savings', 'other'];
export const columns = ['name', 'ticker', 'asset_class', 'vehicle', 'account_type', 'shares', 'cost_basis_per_share', 'current_value', 'current_price', 'acquisition_date'] as const;
export type Row = Record<typeof columns[number], string>;
export const blankRow = (): Row => ({ name: '', ticker: '', asset_class: 'us_equity', vehicle: 'other', account_type: 'brokerage', shares: '1', cost_basis_per_share: '', current_value: '', current_price: '', acquisition_date: '' });
const balancedRows = (): Row[] => [
  { ...blankRow(), name: 'Vanguard Total Stock Market ETF', ticker: 'VTI', vehicle: 'etf', account_type: '401k', shares: '40', cost_basis_per_share: '210', current_price: '290' },
  { ...blankRow(), name: 'Vanguard Total International Stock ETF', ticker: 'VXUS', asset_class: 'intl_equity', vehicle: 'etf', account_type: 'roth_ira', shares: '30', cost_basis_per_share: '55', current_price: '66' },
  { ...blankRow(), name: 'Vanguard Total Bond Market ETF', ticker: 'BND', asset_class: 'bond', vehicle: 'etf', account_type: '401k', shares: '35', cost_basis_per_share: '72', current_price: '73' },
  { ...blankRow(), name: 'Emergency savings', ticker: '', asset_class: 'cash', vehicle: 'cash', account_type: 'savings', current_value: '6000' },
  { ...blankRow(), name: 'Stock', ticker: 'NVDA', shares: '50', current_value: '15000' },
];

export const samplePortfolios = [
  { id: 'balanced', label: 'Balanced (funds + savings)' },
  { id: 'concentrated', label: 'Concentrated (one big stock)' },
  { id: 'whole-life', label: 'Whole-life mix (401k, 529, home, gold, bitcoin)' },
  { id: 'cautious', label: 'Cautious saver (mostly cash and CDs)' },
  { id: 'crypto', label: 'Crypto enthusiast (mostly coins)' },
] as const;
export type SamplePortfolioId = typeof samplePortfolios[number]['id'];
export function sampleRows(id: SamplePortfolioId = 'balanced'): Row[] {
  const row = (name: string, current_value: string, extra: Partial<Row> = {}): Row =>
    ({ ...blankRow(), name, current_value, ...extra });
  switch (id) {
    case 'balanced': return balancedRows();
    case 'concentrated': return [
      row('Example company stock', '80000', { ticker: 'EXAMPLE', vehicle: 'stock', shares: '400', cost_basis_per_share: '150' }),
      row('Bond fund', '10000', { asset_class: 'bond', vehicle: 'etf' }),
      row('Emergency savings', '10000', { asset_class: 'cash', vehicle: 'cash', account_type: 'savings' }),
    ];
    case 'whole-life': return [
      row('Retirement equity fund', '120000', { vehicle: 'mutual_fund', account_type: '401k' }),
      row('Education fund', '25000', { vehicle: 'mutual_fund', account_type: '529' }),
      row('Home (estimated equity)', '200000', { asset_class: 'real_estate', vehicle: 'property', account_type: 'other' }),
      row('Gold', '15000', { asset_class: 'precious_metals', vehicle: 'metal', account_type: 'other' }),
      row('Bitcoin', '10000', { ticker: 'BTC', asset_class: 'crypto', vehicle: 'crypto' }),
      row('Emergency savings', '20000', { asset_class: 'cash', vehicle: 'cash', account_type: 'savings' }),
    ];
    case 'cautious': return [
      row('Savings', '40000', { asset_class: 'cash', vehicle: 'cash', account_type: 'savings' }),
      row('Bank certificate of deposit', '45000', { asset_class: 'cash', vehicle: 'cash', account_type: 'savings' }),
      row('Bond fund', '10000', { asset_class: 'bond', vehicle: 'etf' }),
      row('Equity fund', '5000', { vehicle: 'etf' }),
    ];
    case 'crypto': return [
      row('Bitcoin', '60000', { ticker: 'BTC', asset_class: 'crypto', vehicle: 'crypto' }),
      row('Ether', '25000', { ticker: 'ETH', asset_class: 'crypto', vehicle: 'crypto' }),
      row('Equity fund', '10000', { vehicle: 'etf' }),
      row('Savings', '5000', { asset_class: 'cash', vehicle: 'cash', account_type: 'savings' }),
    ];
  }
}

// RFC-style quoted fields, escaped quotes, CRLF, BOM, and embedded newlines.
export function parseCsv(text: string): Row[] {
  const records: string[][] = []; let record: string[] = []; let field = ''; let quoted = false; let closed = false;
  text = text.replace(/^\uFEFF/, '');
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') { quoted = false; closed = true; }
      else field += c;
    } else if (c === ',' || c === '\n' || c === '\r') {
      record.push(field.trim()); field = ''; closed = false;
      if (c !== ',') {
        if (record.some(Boolean)) records.push(record);
        record = [];
        if (c === '\r' && text[i + 1] === '\n') i++;
      }
    } else if (c === '"' && !field && !closed) quoted = true;
    else if (closed || c === '"') throw new Error('Malformed CSV quoting.');
    else field += c;
  }
  if (quoted) throw new Error('Unclosed quoted CSV field.');
  record.push(field.trim()); if (record.some(Boolean)) records.push(record);
  const header = records.shift()?.map(v => v.toLowerCase()) ?? [];
  if (!header.includes('name') || !header.includes('asset_class')) throw new Error('CSV requires name and asset_class columns.');
  if (new Set(header).size !== header.length || header.some(v => !columns.includes(v as typeof columns[number]))) throw new Error('CSV has duplicate or unsupported columns. Download the template for supported headers.');
  if (!records.length || records.length > 100) throw new Error('Provide 1 to 100 holdings.');
  return records.map((values, index) => {
    if (values.length !== header.length) throw new Error(`CSV row ${index + 2} has the wrong number of columns.`);
    return { ...blankRow(), ...Object.fromEntries(header.map((key, i) => [key, values[i]])) } as Row;
  });
}

export function normalizeRows(rows: Row[]): Holding[] {
  if (!rows.length || rows.length > 100) throw new Error('Provide 1 to 100 holdings.');
  return rows.map((r, index) => {
    const fail = (message: string): never => { throw new Error(`Row ${index + 1}: ${message}`); };
    if (!r.name.trim() || r.name.length > 120 || r.ticker.length > 30) fail('enter a name (up to 120 characters) and an optional ticker (up to 30).');
    if (!(Object.hasOwn(assetLabels, r.asset_class)) || !accounts.includes(r.account_type) || !vehicles.includes(r.vehicle)) fail('choose a valid asset class, vehicle and account type.');
    const number = (value: string, label: string, allowZero = false): number => {
      if (!/^\d+(\.\d{1,4})?$/.test(value.trim())) return fail(`${label} must be a number with up to four decimals.`);
      const n = Number(value);
      if (!Number.isFinite(n) || n > 1e12 || (allowZero ? n < 0 : n <= 0)) return fail(`${label} is outside the allowed range.`);
      return n;
    };
    const shares = number(r.shares || '1', 'shares');
    const price = r.current_price ? number(r.current_price, 'current price', true) : undefined;
    if (!r.current_value && price === undefined) fail('enter current_value or current_price.');
    const value = r.current_value ? number(r.current_value, 'current value') : Number((shares * price!).toFixed(4));
    if (value <= 0 || value > 1e12) fail('total current value must be positive and at most 1 trillion.');
    if (r.acquisition_date) {
      const date = new Date(r.acquisition_date + 'T00:00:00Z');
      if (!/^\d{4}-\d{2}-\d{2}$/.test(r.acquisition_date) || !Number.isFinite(date.getTime()) || date.toISOString().slice(0, 10) !== r.acquisition_date || r.acquisition_date > [new Date().getFullYear(), String(new Date().getMonth() + 1).padStart(2, '0'), String(new Date().getDate()).padStart(2, '0')].join('-')) fail('enter a valid acquisition date that is not in the future.');
    }
    return { symbol: r.ticker.trim().toUpperCase() || r.name.trim(), name: r.name.trim(), value,
      asset_class: assetLabels[r.asset_class as keyof typeof assetLabels], account_type: r.account_type, shares,
      ...(r.cost_basis_per_share ? { cost_basis_per_share: number(r.cost_basis_per_share, 'cost basis', true) } : {}),
      ...(r.acquisition_date ? { acquisition_date: r.acquisition_date } : {}) };
  });
}
export function summarize(rows: Row[], holdings: Holding[]) {
  const total = holdings.reduce((sum, h) => sum + h.value, 0);
  const group = (key: (h: Holding) => string) => Object.entries(holdings.reduce<Record<string, number>>((map, h) => {
    const label = key(h); map[label] = (map[label] || 0) + h.value; return map;
  }, {})).map(([label, value]) => ({ label, value, percent: value / total * 100 }));
  const positions = holdings.map((h, i) => ({ ...h, percent: h.value / total * 100,
    gain: h.cost_basis_per_share === undefined ? null : h.value - h.cost_basis_per_share * (h.shares ?? 1),
    valuedFrom: rows[i].current_value ? 'your value' : 'your price' }));
  const known = positions.filter(h => h.gain !== null);
  return { total, positions, knownCount: known.length, gain: known.length ? known.reduce((sum, h) => sum + h.gain!, 0) : null,
    assets: group(h => h.asset_class), purposes: group(h => {
      if (['401k', '403b', 'ira', 'roth_ira'].includes(h.account_type!)) return 'Retirement';
      return ({ brokerage: 'Taxable investing', savings: 'Savings', '529': 'Education', hsa: 'Health' } as Record<string, string>)[h.account_type!] || 'Other';
    }) };
}


export function holdingTerm(holding: Holding, asOf = new Date()): string {
  if (['401k', '403b', 'ira', 'roth_ira'].includes(holding.account_type ?? '')) return 'Retirement account';
  if (holding.account_type !== 'brokerage' || holding.asset_class === 'Cash') return 'Not classified';
  if (!holding.acquisition_date) return 'Date needed';
  const [year, month, day] = holding.acquisition_date.split('-').map(Number);
  // Compare calendar components, avoiding DST offsets and 365-day approximations.
  const today = [asOf.getFullYear(), asOf.getMonth() + 1, asOf.getDate()];
  const anniversary = [year + 1, month, day];
  const longTerm = today[0] > anniversary[0] || (today[0] === anniversary[0] &&
    (today[1] > anniversary[1] || (today[1] === anniversary[1] && today[2] > anniversary[2])));
  return longTerm ? 'Long-term (as of today)' : 'Short-term (as of today)';
}
