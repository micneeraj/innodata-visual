"""HTML template for the results dashboard. Tokens of the form @@NAME@@ are replaced by report.build_dashboard."""

DASHBOARD_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Legend Blindness</title>
<meta name="description" content="How reducing the colour difference between two chart series changes a vision model's accuracy.">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
:root{
  --bg:#f5f6fa; --panel:#ffffff; --panel-2:#fbfbfd; --ink:#121826; --muted:#5b6578; --line:#e4e8f0;
  --brand:#16397a; --brand-2:#c85a14; --accent:#2a6fd1; --ok:#17683f; --ok-bg:#e3f4eb; --bad:#9e2f27; --bad-bg:#fbe8e6;
  --hero-a:#0d2456; --hero-b:#1c4a93; --hero-c:#2f6fc0;
  --shadow:0 1px 2px rgba(16,24,40,.05),0 10px 30px rgba(16,24,40,.07);
  --radius:20px;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    --bg:#0a0f1d; --panel:#131b2e; --panel-2:#17213a; --ink:#e8edf7; --muted:#97a3b8; --line:#243050;
    --brand:#9dbfff; --brand-2:#ff9f5a; --accent:#6aa4ff; --ok:#6fe0a6; --ok-bg:#133227; --bad:#ff9189; --bad-bg:#3a1d1d;
    --hero-a:#060b18; --hero-b:#0f2350; --hero-c:#1d4390;
    --shadow:0 1px 2px rgba(0,0,0,.4),0 14px 36px rgba(0,0,0,.4);
  }
}
:root[data-theme="dark"]{
  --bg:#0a0f1d; --panel:#131b2e; --panel-2:#17213a; --ink:#e8edf7; --muted:#97a3b8; --line:#243050;
  --brand:#9dbfff; --brand-2:#ff9f5a; --accent:#6aa4ff; --ok:#6fe0a6; --ok-bg:#133227; --bad:#ff9189; --bad-bg:#3a1d1d;
  --hero-a:#060b18; --hero-b:#0f2350; --hero-c:#1d4390;
  --shadow:0 1px 2px rgba(0,0,0,.4),0 14px 36px rgba(0,0,0,.4);
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font:15px/1.6 "Segoe UI Variable","Segoe UI",system-ui,-apple-system,Roboto,Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:1200px;margin:0 auto;padding:0 20px}
h1,h2,h3{letter-spacing:-.01em}
/* hero */
header.hero{background:radial-gradient(1200px 500px at 85% -10%,rgba(120,170,255,.35),transparent 60%),linear-gradient(135deg,var(--hero-a) 0%,var(--hero-b) 55%,var(--hero-c) 100%);color:#fff;padding:56px 0 150px;position:relative;overflow:hidden}
header.hero .eyebrow{letter-spacing:.16em;text-transform:uppercase;font-size:11.5px;opacity:.75;margin:0 0 16px;font-weight:600}
header.hero h1{font-size:clamp(28px,4.4vw,46px);line-height:1.1;margin:0 0 16px;font-weight:750;max-width:860px}
header.hero p.lead{margin:0;max-width:780px;opacity:.88;font-size:16px}
.strip{display:flex;flex-wrap:wrap;gap:8px;margin-top:24px}
.strip span{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.2);padding:5px 12px;border-radius:999px;font-size:12.5px;backdrop-filter:blur(4px)}
main.wrap{margin-top:-108px;position:relative;padding-bottom:24px}
section{margin-bottom:26px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:28px}
.card h2,.section-head h2{margin:0 0 4px;font-size:21px;font-weight:700}
.card .sub,.section-head .sub{color:var(--muted);margin:0 0 18px;font-size:14px}
h3{font-size:14px;margin:22px 0 10px;color:var(--brand);text-transform:uppercase;letter-spacing:.08em}
/* key findings strip */
.findings{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:26px}
.finding{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:16px 16px 14px;box-shadow:var(--shadow);position:relative}
.finding:before{content:"";position:absolute;left:16px;top:0;width:32px;height:3px;border-radius:0 0 3px 3px;background:var(--brand-2)}
.fv{font-size:21px;font-weight:750;font-variant-numeric:tabular-nums;color:var(--brand);line-height:1.2}
.fk{font-size:12.5px;color:var(--muted);margin-top:6px;line-height:1.4}
/* florence anchor hero */
.anchor{background:var(--panel-2);border:1px solid var(--line);border-radius:16px;padding:16px}
.anchor-meta{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;align-items:center;margin-bottom:12px}
.verified{font-size:14px}
.verified b{color:var(--ok)}
.anchor-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.anchor-card{margin:0;background:var(--panel);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.anchor-head{display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;padding:11px 14px;border-bottom:1px solid var(--line);font-weight:650;font-size:14px}
.anchor-head em{font-style:normal;color:var(--muted);font-weight:500;font-size:12.5px}
.anchor-card img{width:100%;display:block;background:#fff}
.anchor-answers{padding:12px 14px 14px}
.runs{list-style:none;padding:0;margin:6px 0 0;display:grid;gap:6px}
.runs li{display:flex;gap:10px;align-items:center;font-size:14px;font-variant-numeric:tabular-nums}
.run{font-size:12px;color:var(--muted);min-width:52px}
/* general */
.grid-hero{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:24px;align-items:start}
.hero-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px}
.hero-card{margin:0;background:var(--panel-2);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
.hero-tag{display:flex;justify-content:space-between;align-items:center;padding:10px 12px;font-weight:650;font-size:13px;border-bottom:1px solid var(--line)}
.hero-tag span{color:var(--brand-2);font-variant-numeric:tabular-nums}
.hero-card img{width:100%;display:block;background:#fff}
.hero-card figcaption{padding:12px;font-size:13px;display:grid;gap:6px}
.lbl{display:block;font-size:10.5px;text-transform:uppercase;letter-spacing:.09em;color:var(--muted);font-weight:600}
.badge{display:inline-block;padding:3px 10px;border-radius:999px;font-size:12px;font-weight:650;justify-self:start}
.badge.ok{background:var(--ok-bg);color:var(--ok)} .badge.bad{background:var(--bad-bg);color:var(--bad)}
.headline{font-size:17.5px;font-weight:650;margin:0 0 12px;padding:14px 16px;border-left:4px solid var(--brand-2);background:var(--panel-2);border-radius:12px}
.kpis{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:0 0 16px}
.kpi{background:var(--panel-2);border:1px solid var(--line);border-radius:14px;padding:13px}
.kpi .v{font-size:23px;font-weight:750;font-variant-numeric:tabular-nums;color:var(--brand)}
.kpi .k{font-size:12px;color:var(--muted);margin-top:2px;line-height:1.35}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:10px 9px;border-top:1px solid var(--line);text-align:left;font-variant-numeric:tabular-nums}
th{font-weight:650;color:var(--muted);font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;border-top:none}
tbody tr:hover td{background:var(--panel-2)}
.table-wrap{overflow-x:auto}
.charts{display:grid;grid-template-columns:1fr 1fr;gap:24px}
.chart-box{position:relative;height:300px}
.swap-grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.25fr);gap:24px;align-items:start}
ol.steps,ul.plain{padding-left:20px;margin:0} ol.steps li,ul.plain li{margin:0 0 10px}
.two-col{display:grid;grid-template-columns:1fr 1fr;gap:24px}
.note{font-size:13px;color:var(--muted);margin-top:12px}
.section-head{margin-bottom:6px}
footer{color:var(--muted);text-align:center;padding:30px 0 44px;font-size:13px;letter-spacing:.02em}
code{background:var(--panel-2);border:1px solid var(--line);padding:1px 6px;border-radius:6px;font-size:12.5px}
a{color:var(--accent)}
@media (max-width:960px){
  .grid-hero,.charts,.two-col,.swap-grid{grid-template-columns:1fr}
  .anchor-grid{grid-template-columns:1fr}
  main.wrap{margin-top:-96px}
}
@media (max-width:520px){ .wrap{padding:0 14px} .kpis{grid-template-columns:1fr} .card{padding:20px} header.hero{padding-bottom:140px} }
</style>
</head>
<body>
<header class="hero">
  <div class="wrap">
    <p class="eyebrow">Innodata AI Hackathon 2026 &middot; Visual Task Factory</p>
    <h1>Legend Blindness</h1>
    <p class="lead subtitle">Vision AI reads bar position, not the legend. Same chart, same question: swap which year sits on the left, and Gemini's answer flips from right to wrong.</p>
    <p class="lead">@@QUESTION@@ Same data, same question, same layout. Only the colour of the 2023 bars changes, and each level is measured in CIEDE2000.</p>
    <div class="strip">
      <span>@@CASES@@ paired cases</span>
      <span>Model: @@MODEL@@</span>
      <span>Temperature @@TEMP@@</span>
      <span>Source: US Census Bureau</span>
    </div>
  </div>
</header>

<main class="wrap">
  <section class="findings" aria-label="Key findings">@@KEY_FINDINGS@@</section>

  <section class="card">
    <div class="section-head">
      <h2>The same chart, both year orders</h2>
      <p class="sub">Anchor case VTF-005 at close colours. Only which year sits on the left bar differs. The verified answer comes from the Census numbers.</p>
    </div>
    @@FLORENCE@@
  </section>

  <section class="card">
    <div class="grid-hero">
      <div>
        <h2>One case, three colour levels</h2>
        <p class="sub">Case @@HERO_ID@@. Same bars, same question. Each card shows the verified answer from the source numbers and the model's raw answer.</p>
        <div class="hero-cards">@@HERO_CARDS@@</div>
      </div>
      <aside>
        <h2>Aggregate results</h2>
        <p class="sub">Matched cases only, see the comparison table below.</p>
        <div class="kpis">@@KPIS@@</div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Level</th><th>&Delta;E (CIEDE2000)</th><th>Accuracy</th><th>Scored</th></tr></thead>
            <tbody>@@AGG_ROWS@@</tbody>
          </table>
        </div>
        <p class="note">Measured &Delta;E from the clear baseline: @@DE_NOTE@@. Clear series pair: @@CLEAR_DE@@ apart.</p>
        <p class="note"><b>Dataset:</b> @@DS_NAME@@, retrieved @@DS_DATE@@. <a href="@@DS_URL@@">Source file</a>.</p>
      </aside>
    </div>
  </section>

  <section class="card">
    <h2>Paired comparisons</h2>
    <p class="sub">Clear and variant accuracy on the same matched cases. Correct-to-incorrect rate uses baseline-correct cases as the denominator. Net change uses all matched cases.</p>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Comparison</th><th>Matched n</th><th>Clear</th><th>Variant</th><th>Net change</th>
          <th>Correct to incorrect</th><th>Incorrect to correct</th><th>C-to-I rate</th><th>McNemar p</th></tr></thead>
        <tbody>@@PAIR_ROWS@@</tbody>
      </table>
    </div>
    <div class="charts" style="margin-top:24px">
      <div class="chart-box"><canvas id="accChart" aria-label="Accuracy by colour level"></canvas></div>
      <div class="chart-box"><canvas id="transChart" aria-label="Transition counts"></canvas></div>
    </div>
    <p class="note"><b>Exclusions:</b></p>
    <ul class="plain" style="margin-top:6px">@@EXCLUSIONS@@</ul>
  </section>

  <section class="card">
    <h2>Accuracy by series order</h2>
    <p class="headline">@@HEADLINE@@</p>
    <p class="sub">@@MAIN_SUMMARY@@</p>
    <p class="sub"><b>Accuracy tests</b> (Clear, Close): colours are humanly distinguishable. <b>Position-bias tests</b> (Very close, Extreme): Delta E 4.0 and 2.1 are not humanly distinguishable, so the question is not answerable from the image. At those levels the model defaults to "left bar = 2022".</p>
    @@PARTIAL_BANNER@@
    <p class="sub">Left bar = which series sits on the left. "Wrong = years reversed" counts wrong answers that name the city with the largest increase, which is what the answer would be if the two years were swapped.</p>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Level</th><th>Test</th><th>Left bar</th><th>Scored</th><th>Correct</th><th>Accuracy</th><th>Wrong</th><th>Wrong = years reversed</th></tr></thead>
        <tbody>@@ORDER_ROWS@@</tbody>
      </table>
    </div>
  </section>

  <section class="card">
    @@SWAP_SECTION@@
  </section>

  <section class="two-col">
    <div class="card">
      <h2>Methodology</h2>
      <p class="sub">How the answers are known, without any AI involved.</p>
      <ol class="steps">
        <li><b>Source numbers.</b> Each city's 2022 and 2023 population estimate is read straight from the Census file. Nothing is typed in by hand.</li>
        <li><b>Ground truth by arithmetic.</b> For each group of 4 to 6 similar-sized places, the change is 2023 minus 2022. The expected answer is the city with the most negative change. A model never produces this answer.</li>
        <li><b>Readability rule.</b> Cases are dropped if there is a tie, no decline, duplicate names, or if the gap between the top two declines is below 1.5% of the axis height.</li>
        <li><b>Colour levels.</b> The 2022 series stays dark blue. The 2023 colour is moved toward it in CIELAB until CIEDE2000 hits the target (close about 12, very close about 4, extreme about 2). The measured value is recorded.</li>
        <li><b>Series order.</b> Which series sits on the left bar is drawn at random for each case with a fixed seed, and stays the same across all colour levels of that case. Position therefore carries no year information; the legend colour is the only cue.</li>
        <li><b>Model protocol.</b> One fresh request per image, image plus question only, JSON output, temperature 0, seeded request order. Up to two retries on transient API errors.</li>
        <li><b>Grading.</b> Normalised string match with explicit aliases. Refusals and unparseable answers count as incorrect. Requests that still fail after retries are excluded and reported.</li>
      </ol>
    </div>
    <div class="card">
      <h2>Validation</h2>
      <p class="sub">@@CHECK_SUMMARY@@</p>
      <ul class="plain" style="list-style:none;padding-left:0">@@CHECK_ROWS@@</ul>
      <p class="note">Dataset: @@DS_ROWS@@ rows read, @@DS_PLACES@@ usable place rows. Snapshot SHA-256 <code>@@DS_SHA@@</code>. Fields used: @@DS_FIELDS@@.</p>
      <p class="note">Generated @@GENERATED@@.</p>
    </div>
  </section>
</main>

<footer class="wrap">Built by Neeraj Kumar</footer>

<script>
const DATA = @@CHART_DATA@@;
const css = getComputedStyle(document.documentElement);
const ink = css.getPropertyValue('--ink').trim() || '#121826';
const grid = 'rgba(128,134,150,0.16)';
Chart.defaults.color = ink;
Chart.defaults.font.family = '"Segoe UI", system-ui, sans-serif';
new Chart(document.getElementById('accChart'), {
  type: 'bar',
  data: { labels: DATA.levels, datasets: [{ label: 'Accuracy (%)', data: DATA.acc,
    backgroundColor: ['#16397a', '#6b5ba6', '#c85a14', '#2a9d8f'], borderRadius: 10 }] },
  options: { responsive: true, maintainAspectRatio: false,
    plugins: { legend: { display: false }, title: { display: true, text: 'Accuracy by colour level', align: 'start' } },
    scales: { y: { beginAtZero: true, max: 100, grid: { color: grid } }, x: { grid: { display: false } } } }
});
new Chart(document.getElementById('transChart'), {
  type: 'bar',
  data: { labels: DATA.pairs, datasets: [
    { label: 'Correct to incorrect', data: DATA.c2i.slice(1), backgroundColor: '#9e2f27', borderRadius: 8 },
    { label: 'Incorrect to correct', data: DATA.i2c.slice(1), backgroundColor: '#17683f', borderRadius: 8 } ] },
  options: { responsive: true, maintainAspectRatio: false,
    plugins: { title: { display: true, text: 'Transitions on matched cases', align: 'start' } },
    scales: { y: { beginAtZero: true, grid: { color: grid } }, x: { grid: { display: false } } } }
});
if (DATA.swap && DATA.swap.labels.length && document.getElementById('swapChart')) {
  new Chart(document.getElementById('swapChart'), {
    type: 'bar',
    data: { labels: DATA.swap.labels, datasets: [{ label: 'Accuracy (%)', data: DATA.swap.acc,
      backgroundColor: ['#16397a', '#2a6fd1', '#c85a14', '#9e2f27'], borderRadius: 10 }] },
    options: { responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false }, title: { display: true, text: 'Accuracy by year on the left bar (answered runs)', align: 'start' } },
      scales: { y: { beginAtZero: true, max: 100, grid: { color: grid } }, x: { grid: { display: false } } } }
  });
}
</script>
</body>
</html>
"""
