"""HTML template for the results dashboard. Tokens of the form @@NAME@@ are replaced by report.build_dashboard."""

DASHBOARD_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Colour Gap and Chart Reading | Visual Task Factory</title>
<meta name="description" content="How reducing the colour difference between two chart series changes a vision model's accuracy.">
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<style>
:root{
  --bg:#f4f5f9; --panel:#ffffff; --ink:#151b2b; --muted:#5d6678; --line:#e3e7ef;
  --brand:#1f4e8c; --brand-2:#d95f02; --ok:#1f7a4d; --ok-bg:#e4f5ec; --bad:#a3322a; --bad-bg:#fbe7e5;
  --shadow:0 1px 2px rgba(16,24,40,.06),0 8px 24px rgba(16,24,40,.06);
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    --bg:#0e1322; --panel:#161d30; --ink:#e9edf6; --muted:#9aa4b8; --line:#26304a;
    --brand:#7fb0ff; --brand-2:#ff9a4d; --ok:#5fd39a; --ok-bg:#15332a; --bad:#ff8a80; --bad-bg:#3a1d1d;
    --shadow:0 1px 2px rgba(0,0,0,.4),0 10px 30px rgba(0,0,0,.35);
  }
}
:root[data-theme="dark"]{
  --bg:#0e1322; --panel:#161d30; --ink:#e9edf6; --muted:#9aa4b8; --line:#26304a;
  --brand:#7fb0ff; --brand-2:#ff9a4d; --ok:#5fd39a; --ok-bg:#15332a; --bad:#ff8a80; --bad-bg:#3a1d1d;
  --shadow:0 1px 2px rgba(0,0,0,.4),0 10px 30px rgba(0,0,0,.35);
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font:15px/1.55 "Segoe UI",system-ui,-apple-system,Roboto,Helvetica,Arial,sans-serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:1180px;margin:0 auto;padding:0 16px}
header.hero-top{background:linear-gradient(135deg,#14306a 0%,#1f4e8c 55%,#2d6cb5 100%);color:#fff;padding:52px 0 96px}
header.hero-top .eyebrow{letter-spacing:.14em;text-transform:uppercase;font-size:12px;opacity:.8;margin:0 0 14px}
header.hero-top h1{font-size:clamp(26px,4.2vw,42px);line-height:1.15;margin:0 0 14px;font-weight:700;max-width:820px}
header.hero-top p.lead{margin:0;max-width:760px;opacity:.9;font-size:16px}
.strip{display:flex;flex-wrap:wrap;gap:10px;margin-top:26px}
.strip span{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.22);padding:6px 12px;border-radius:999px;font-size:13px}
main{margin-top:-64px;position:relative;padding-bottom:40px}
section{margin-bottom:28px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow);padding:24px}
.card h2{margin:0 0 4px;font-size:19px}
.card .sub{color:var(--muted);margin:0 0 18px;font-size:14px}
.grid-hero{display:grid;grid-template-columns:minmax(0,1.65fr) minmax(0,1fr);gap:22px;align-items:start}
.hero-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px}
.hero-card{margin:0;background:var(--bg);border:1px solid var(--line);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
.hero-tag{display:flex;justify-content:space-between;align-items:center;padding:10px 12px;font-weight:600;font-size:13px;border-bottom:1px solid var(--line)}
.hero-tag span{color:var(--brand-2);font-variant-numeric:tabular-nums}
.hero-card img{width:100%;display:block;background:#fff}
.hero-card figcaption{padding:12px;font-size:13px;display:grid;gap:6px}
.lbl{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
.badge{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:600;justify-self:start}
.headline{font-size:17px;font-weight:600;margin:0 0 12px;padding:12px 14px;border-left:4px solid var(--brand-2);background:var(--bg);border-radius:10px}
.badge.ok{background:var(--ok-bg);color:var(--ok)} .badge.bad{background:var(--bad-bg);color:var(--bad)}
.kpis{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:0 0 16px}
.kpi{background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:12px}
.kpi .v{font-size:22px;font-weight:700;font-variant-numeric:tabular-nums;color:var(--brand)}
.kpi .k{font-size:12px;color:var(--muted);margin-top:2px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:9px 8px;border-top:1px solid var(--line);text-align:left;font-variant-numeric:tabular-nums}
th{font-weight:600;color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.06em;border-top:none}
.table-wrap{overflow-x:auto}
.charts{display:grid;grid-template-columns:1fr 1fr;gap:22px}
.chart-box{position:relative;height:300px}
ol.steps,ul.plain{padding-left:20px;margin:0} ol.steps li,ul.plain li{margin:0 0 10px}
.two-col{display:grid;grid-template-columns:1fr 1fr;gap:22px}
.note{font-size:13px;color:var(--muted);margin-top:12px}
footer{color:var(--muted);text-align:center;padding:24px 0 40px;font-size:13px}
code{background:var(--bg);border:1px solid var(--line);padding:1px 6px;border-radius:6px;font-size:13px}
@media (max-width:900px){
  .grid-hero,.charts,.two-col{grid-template-columns:1fr}
  .hero-cards{grid-template-columns:repeat(auto-fit,minmax(200px,1fr))}
}
@media (max-width:420px){ .wrap{padding:0 12px} .kpis{grid-template-columns:1fr} }
</style>
</head>
<body>
<header class="hero-top">
  <div class="wrap">
    <p class="eyebrow">Innodata AI Hackathon 2026 &middot; Visual Task Factory</p>
    <h1>Does a smaller colour gap make a vision model misread a chart?</h1>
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
    <div class="charts" style="margin-top:22px">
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
const ink = css.getPropertyValue('--ink').trim() || '#151b2b';
const grid = 'rgba(128,134,150,0.18)';
Chart.defaults.color = ink;
Chart.defaults.font.family = '"Segoe UI", system-ui, sans-serif';
new Chart(document.getElementById('accChart'), {
  type: 'bar',
  data: { labels: DATA.levels, datasets: [{ label: 'Accuracy (%)', data: DATA.acc,
    backgroundColor: ['#1f4e8c', '#7a6aa8', '#d95f02', '#2a9d8f'], borderRadius: 8 }] },
  options: { responsive: true, maintainAspectRatio: false,
    plugins: { legend: { display: false }, title: { display: true, text: 'Accuracy by colour level', align: 'start' } },
    scales: { y: { beginAtZero: true, max: 100, grid: { color: grid } }, x: { grid: { display: false } } } }
});
new Chart(document.getElementById('transChart'), {
  type: 'bar',
  data: { labels: DATA.pairs, datasets: [
    { label: 'Correct to incorrect', data: DATA.c2i.slice(1), backgroundColor: '#a3322a', borderRadius: 6 },
    { label: 'Incorrect to correct', data: DATA.i2c.slice(1), backgroundColor: '#1f7a4d', borderRadius: 6 } ] },
  options: { responsive: true, maintainAspectRatio: false,
    plugins: { title: { display: true, text: 'Transitions on matched cases', align: 'start' } },
    scales: { y: { beginAtZero: true, grid: { color: grid } }, x: { grid: { display: false } } } }
});
</script>
</body>
</html>
"""
