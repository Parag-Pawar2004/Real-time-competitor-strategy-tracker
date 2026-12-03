"""Build the public dashboard: one static HTML page for GitHub Pages.

All data is embedded in the page (no API needed), so the published site
always shows exactly what the last analytics run computed.
"""

from __future__ import annotations

import json

import pandas as pd

from . import config

REPO = "https://github.com/Parag-Pawar2004/Real-time-competitor-strategy-tracker"


def series_payload(panel: pd.DataFrame) -> list[dict]:
    out = []
    if panel.empty:
        return out
    for (category, model, source), g in panel[panel["observed"]].groupby(["category", "model", "source"]):
        g = g.sort_values("date")
        out.append({"category": category, "model": model, "source": source,
                    "dates": g["date"].dt.strftime("%Y-%m-%d").tolist(),
                    "prices": [float(p) for p in g["price"]],
                    "offers": [None if pd.isna(o) else float(o) for o in g["offer_price"]]})
    return out


def build(summary: dict) -> None:
    config.SITE.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(summary, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.replace("__DATA__", payload).replace("__REPO__", REPO)
    (config.SITE / "index.html").write_text(html, encoding="utf-8")
    (config.SITE / ".nojekyll").write_text("")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Competitor Price Tracker · live analytics</title>
<meta name="description" content="Real Amazon.in and Flipkart prices scraped every 6 hours, with data-quality monitoring, SQL analytics, forecasting, elasticity and review NLP.">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js"></script>
<style>
:root{color-scheme:light;--surface:#fff;--page:#f6f6f4;--line:#e6e6e6;--text:#191919;--text-2:#666;--s1:#257de0;--s2:#f47230;--s3:#00b894;
--good:#008a17;--warn:#b77d00;--bad:#d03b3c;--chip:#f0f0ee}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--surface:#1f1f1f;--page:#141414;--line:#333;--text:#efefef;--text-2:#9c9c9c;
--s1:#338ced;--s2:#e76624;--s3:#00a888;--good:#0aac23;--warn:#d9a21b;--bad:#eb6263;--chip:#2a2a2a}}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--page);color:var(--text)}
main{max-width:1120px;margin:0 auto;padding:32px 20px 64px}
h1{font-size:28px;margin:0 0 4px;letter-spacing:-.01em}h2{font-size:18px;margin:0 0 14px}
.sub{color:var(--text-2);margin:0 0 24px}a{color:var(--s1)}
.grid{display:grid;gap:14px}.tiles{grid-template-columns:repeat(auto-fit,minmax(160px,1fr));margin-bottom:22px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:18px}
.tile .v{font-size:26px;font-weight:650;font-variant-numeric:tabular-nums}.tile .l{color:var(--text-2);font-size:13px}
section{margin-top:22px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:14px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line)}th{color:var(--text-2);font-weight:550;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
td.n,th.n{text-align:right}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:baseline}
.chip{display:inline-flex;align-items:center;gap:5px;padding:2px 9px;border-radius:999px;background:var(--chip);font-size:12px;font-weight:550}
.pass{color:var(--good)}.warn{color:var(--warn)}.fail{color:var(--bad)}
.mods{grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}
.bar{height:6px;background:var(--chip);border-radius:3px;overflow:hidden;margin:10px 0 6px}.bar>i{display:block;height:100%;background:var(--s1);border-radius:3px}
.muted{color:var(--text-2);font-size:13px}
.finding{padding:12px 0;border-bottom:1px solid var(--line)}.finding:last-child{border:0}.finding b{display:block;margin-bottom:2px}
select{font:inherit;padding:6px 10px;border-radius:8px;border:1px solid var(--line);background:var(--surface);color:var(--text)}
.row{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:10px}
.chartbox{position:relative;height:300px}
footer{margin-top:36px;color:var(--text-2);font-size:13px}
</style>
</head>
<body>
<main>
  <h1>Competitor Price Tracker</h1>
  <p class="sub">Real prices scraped from Amazon.in and Flipkart every 6 hours by a GitHub Action. Every number on this page comes from that scraped data; nothing is simulated. <span id="updated"></span></p>

  <div class="grid tiles" id="tiles"></div>

  <section class="card">
    <div class="row"><h2 style="margin:0">Price history</h2><select id="pick" aria-label="Product"></select></div>
    <div class="chartbox"><canvas id="history" role="img" aria-label="Daily price per retailer"></canvas></div>
    <p class="muted" id="historyNote"></p>
  </section>

  <section class="card"><h2>Latest prices</h2><div style="overflow-x:auto"><table id="latest"></table></div></section>

  <section class="card"><h2>Key findings</h2><div id="findings"></div>
    <p class="muted"><a href="__REPO__/blob/main/reports/insights.md">Full insights report</a> · <a href="__REPO__/blob/main/reports/sql_results.md">18 SQL analyses</a></p></section>

  <section class="card"><div class="row"><h2 style="margin:0">Data quality</h2><span id="score" class="chip"></span></div>
    <table id="checks"></table>
    <p class="muted"><a href="__REPO__/blob/main/reports/data_quality.md">Scorecard, per-listing reliability and the 2025-vs-now comparison</a></p></section>

  <section><h2>Data-science modules</h2>
    <p class="muted" style="margin-top:-8px">Each method switches on by itself once there is enough real history to make it meaningful. Until then it shows its progress.</p>
    <div class="grid mods" id="modules"></div>
    <p class="muted"><a href="__REPO__/blob/main/reports/data_science.md">Full data-science report</a></p></section>

  <footer>Source and methodology: <a href="__REPO__">GitHub repository</a> · data in <code>data/real/</code> · regenerated daily · commit <span id="commit"></span></footer>
</main>
<script id="summary-data" type="application/json">__DATA__</script>
<script>
const S = JSON.parse(document.getElementById('summary-data').textContent);
const M = S.modules, css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const rs = v => v == null ? '–' : '₹' + Math.round(v).toLocaleString('en-IN');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const COLORS = {Amazon: '--s1', Flipkart: '--s2'};
document.getElementById('updated').textContent = 'Last updated ' + new Date(S.generated_at).toLocaleString('en-IN', {dateStyle:'medium', timeStyle:'short'}) + '.';
document.getElementById('commit').textContent = S.git_commit;

const q = M.quality || {};
const tiles = [
  [S.data.days, 'days of real data'], [S.data.listings, 'listings tracked'],
  [S.data.readings, 'price readings'], [S.data.reviews, 'review snippets'],
  [q.score != null ? q.score + '/100' : '–', 'data-quality score']];
document.getElementById('tiles').innerHTML = tiles.map(([v,l]) => `<div class="card tile"><div class="v">${esc(v)}</div><div class="l">${l}</div></div>`).join('');

// Price history
const models = [...new Set(S.series.map(s => s.model))];
const pick = document.getElementById('pick');
pick.innerHTML = models.map(m => `<option>${esc(m)}</option>`).join('');
let chart;
function draw(model) {
  const series = S.series.filter(s => s.model === model);
  const dates = [...new Set(series.flatMap(s => s.dates))].sort();
  const sets = series.map(s => {
    const byDate = Object.fromEntries(s.dates.map((d, i) => [d, s.prices[i]]));
    const c = css(COLORS[s.source] || '--s3');
    return {label: s.source, data: dates.map(d => byDate[d] ?? null), borderColor: c, backgroundColor: c,
            borderWidth: 2, pointRadius: dates.length < 20 ? 4 : 0, pointHoverRadius: 6, spanGaps: false, tension: 0};
  });
  chart && chart.destroy();
  chart = new Chart(document.getElementById('history'), {type: 'line', data: {labels: dates, datasets: sets},
    options: {maintainAspectRatio: false, interaction: {mode: 'index', intersect: false},
      plugins: {legend: {labels: {color: css('--text'), usePointStyle: true}},
        tooltip: {callbacks: {label: c => `${c.dataset.label}: ${rs(c.parsed.y)}`}}},
      scales: {x: {ticks: {color: css('--text-2'), maxTicksLimit: 8}, grid: {display: false}},
               y: {ticks: {color: css('--text-2'), callback: v => rs(v)}, grid: {color: css('--line')}}}}});
  document.getElementById('historyNote').textContent = dates.length < 7
    ? `${dates.length} day(s) so far. The line fills in with every collection run; gaps are days a retailer blocked the collector.` : 'Gaps are days with no valid reading (blocked or failed fetches are never filled with guesses).';
}
pick.onchange = () => draw(pick.value);
if (models.length) draw(models[0]);

// Latest prices
const snap = (M.insights && M.insights.snapshot) || [];
document.getElementById('latest').innerHTML = '<tr><th>Product</th><th>Retailer</th><th class="n">Price</th><th class="n">MRP</th><th class="n">With offers</th><th class="n">Rating</th><th>Stock</th></tr>' +
  snap.map(r => `<tr><td>${esc(r.model)} <span class="muted">${esc(r.category)}</span></td><td><span class="dot" style="background:var(${COLORS[r.source]||'--s3'})"></span>${esc(r.source)}</td>
  <td class="n">${rs(r.price)}</td><td class="n">${rs(r.mrp)}${r.discount_pct > 0 ? ` <span class="muted">−${r.discount_pct.toFixed(0)}%</span>` : ''}</td>
  <td class="n">${rs(r.offer_price)}</td><td class="n">${r.rating ?? '–'}</td><td>${r.in_stock === false ? '<span class="warn">Out of stock</span>' : 'In stock'}</td></tr>`).join('');

// Findings
document.getElementById('findings').innerHTML = ((M.insights && M.insights.findings) || []).map(f =>
  `<div class="finding"><b>${esc(f.finding)}</b><span class="muted">${esc(f.recommendation)}</span></div>`).join('') || `<p class="muted">${esc(M.insights?.message)}</p>`;

// Quality
const icon = {pass: '✓ Pass', warn: '! Warn', fail: '✕ Fail'};
document.getElementById('score').textContent = q.score != null ? `Score ${q.score}/100` : 'Collecting';
document.getElementById('checks').innerHTML = (q.checks || []).map(c =>
  `<tr><td style="width:30%">${esc(c.check)}</td><td style="width:90px" class="${c.status}"><b>${icon[c.status]}</b></td><td class="muted">${esc(c.detail)}</td></tr>`).join('');

// Modules
const mods = [
  ['forecasting', 'Forecast benchmark', 'Naive, seasonal, ETS, SARIMAX, LightGBM, random forest on a rolling-origin backtest.', r => r.interpretation],
  ['explainability', 'Explainability (SHAP)', 'Which signals drive each forecast.', r => 'Top driver: ' + Object.keys(r.importance)[0]],
  ['elasticity', 'Price elasticity & simulation', 'Demand proxied by new ratings per day; revenue impact of candidate prices.', r => r.interpretation],
  ['events', 'Price-drop detection & prediction', '≥5% drops vs the prior 7-day high; classifier for the next 7 days.', r => `${r.detection.events} drop events detected. ` + (r.prediction?.interpretation || r.prediction?.message || '')],
  ['nlp', 'Review sentiment & aspects', 'VADER sentiment, aspect lexicon, NMF topics.', r => `${r.reviews} reviews, ${Math.round(r.share_positive*100)}% positive. Most discussed: ${r.by_aspect?.[0]?.aspects || '–'}.`],
  ['sql', 'SQL analytics layer', 'Star-schema warehouse and 18 documented business queries.', r => `${r.queries.length} queries; ${r.queries.filter(x => x.rows > 0).length} return results on today's data.`]];
document.getElementById('modules').innerHTML = mods.map(([key, title, what, headline]) => {
  const r = M[key] || {}; const ready = r.status === 'ready';
  const p = r.progress;
  return `<div class="card"><div class="row" style="margin-bottom:4px"><b>${title}</b><span class="chip ${ready ? 'pass' : r.status === 'error' ? 'fail' : 'warn'}">${ready ? '● Live' : r.status === 'error' ? '✕ Error' : '◐ Collecting'}</span></div>
  <div class="muted">${what}</div>
  ${ready ? `<p style="margin:10px 0 0">${esc(headline(r))}</p>` :
    `<div class="bar"><i style="width:${p ? p.pct : 0}%"></i></div><div class="muted">${esc(r.message || '')}</div>`}</div>`;}).join('');
</script>
</body>
</html>
"""
