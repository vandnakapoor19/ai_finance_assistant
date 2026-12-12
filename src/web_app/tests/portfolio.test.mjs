import { test } from 'node:test';
import assert from 'node:assert/strict';
import { holdingTerm, blankRow, columns, normalizeRows, parseCsv, samplePortfolios, sampleRows, summarize } from '../src/services/portfolioData.ts';

test('sample matches reference totals, allocations and partial gain', () => {
  const rows = sampleRows(); const holdings = normalizeRows(rows); const result = summarize(rows, holdings);
  assert.equal(result.total, 37135);
  assert.equal(result.gain, 3565);
  assert.equal(result.knownCount, 3);
  assert.equal(result.positions.length, 5);
  assert.ok(Math.abs(result.assets.reduce((sum, item) => sum + item.percent, 0) - 100) < 1e-9);
  assert.equal(result.purposes.find(p => p.label === 'Retirement').value, 16135);
});
test('CSV supports BOM, CRLF, escaped quotes, commas and multiline names', () => {
  const rows = parseCsv("\ufeffname,asset_class,current_value\r\n\"House, \"\"home\"\"\nasset\",real_estate,200000\r\n");
  assert.equal(rows[0].name, 'House, "home"\nasset');
  assert.equal(normalizeRows(rows)[0].value, 200000);
});
test('template round trips all sample fields', () => {
  const sample = sampleRows();
  const csv = [columns.join(','), ...sample.map(row => columns.map(c => '"' + row[c].replaceAll('"', '""') + '"').join(','))].join('\r\n');
  assert.deepEqual(normalizeRows(parseCsv(csv)), normalizeRows(sample));
});
test('invalid CSV is rejected', () => {
  for (const csv of ['name,current_value\nx,10', 'name,asset_class\nx', 'name,asset_class\n"x,cash', 'name,name,asset_class\nx,x,cash', 'name,asset_class,unknown\nx,cash,x', 'name,asset_class\n"x"z,cash']) {
    assert.throws(() => parseCsv(csv));
  }
});
test('invalid numbers, enum values and dates are rejected', () => {
  for (const change of [{ current_value: '-1' }, { current_value: 'NaN' }, { current_value: '1.00001' }, { current_value: '1000000000001' }, { shares: '0' }, { acquisition_date: '2025-02-30' }, { acquisition_date: '2999-01-01' }, { asset_class: '__proto__' }, { asset_class: 'bad' }, { account_type: 'bad' }, { vehicle: 'bad' }]) {
    assert.throws(() => normalizeRows([{ ...blankRow(), name: 'Savings', current_value: '100', ...change }]));
  }
  assert.throws(() => normalizeRows([]));
  assert.throws(() => normalizeRows(Array(101).fill(sampleRows()[0])));
});
test('missing basis is unknown; zero basis is valid; total value takes precedence', () => {
  const rows = [{ ...blankRow(), name: 'Gold', asset_class: 'precious_metals', current_value: '100', current_price: '80' }];
  const h = normalizeRows(rows); const result = summarize(rows, h);
  assert.equal(result.positions[0].gain, null);
  assert.equal(result.gain, null);
  assert.equal(h[0].value, 100);
  rows[0].cost_basis_per_share = '0';
  assert.equal(summarize(rows, normalizeRows(rows)).gain, 100);
});

test('holding terms use calendar anniversaries and distinguish account types', () => {
  const h = { symbol: 'X', value: 100, asset_class: 'Stocks', account_type: 'brokerage', acquisition_date: '2024-11-07' };
  assert.equal(holdingTerm(h, new Date(2025, 10, 7)), 'Short-term (as of today)');
  assert.equal(holdingTerm(h, new Date(2025, 10, 8)), 'Long-term (as of today)');
  assert.equal(holdingTerm({ ...h, account_type: 'roth_ira' }), 'Retirement account');
  assert.equal(holdingTerm({ ...h, account_type: 'savings' }), 'Not classified');
  assert.equal(holdingTerm({ ...h, acquisition_date: undefined }), 'Date needed');
  assert.equal(holdingTerm({ ...h, acquisition_date: '2024-02-29' }, new Date(2025, 1, 28)), 'Short-term (as of today)');
  assert.equal(holdingTerm({ ...h, acquisition_date: '2024-02-29' }, new Date(2025, 2, 1)), 'Long-term (as of today)');
});

test('all five presets are valid, independent snapshots with the intended exposures', () => {
  assert.equal(samplePortfolios.length, 5);
  for (const preset of samplePortfolios) {
    const rows = sampleRows(preset.id);
    const snapshot = summarize(rows, normalizeRows(rows));
    assert.ok(snapshot.total > 0);
    rows[0].name = 'Edited';
    assert.notEqual(sampleRows(preset.id)[0].name, 'Edited');
  }
  const snapshot = id => { const rows = sampleRows(id); return summarize(rows, normalizeRows(rows)); };
  assert.equal(snapshot('crypto').assets.find(a => a.label === 'Crypto').percent, 85);
  assert.equal(snapshot('cautious').assets.find(a => a.label === 'Cash').percent, 85);
  assert.equal(snapshot('concentrated').positions[0].percent, 80);
  const whole = normalizeRows(sampleRows('whole-life'));
  assert.ok(whole.some(h => h.account_type === '529'));
  assert.ok(whole.some(h => h.asset_class === 'Real estate'));
});
