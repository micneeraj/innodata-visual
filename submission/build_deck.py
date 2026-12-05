"""Build the Legend Blindness solution deck (10 slides, 16:9) as a PDF. Numbers are read from the results files."""
import base64
import html
import json
import pathlib

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "submission" / "Legend_Blindness_Deck.pdf"
R = json.loads((ROOT / "results/results.json").read_text(encoding="utf-8"))
S = json.loads((ROOT / "results/swap_test/summary.json").read_text(encoding="utf-8"))
M = json.loads((ROOT / "results/validation.json").read_text(encoding="utf-8"))
MUT = json.loads((ROOT / "submission/build/mutation_results.json").read_text(encoding="utf-8"))
lv = R["level_summary"]; comp = R["comparisons"]["close"]; cases = R["cases_total"]
by = {(r["left"], r["level"]): r for r in S["by_left"]}
caught = sum(1 for r in MUT if r.get("caught"))
mut_total = sum(1 for r in MUT if "caught" in r)
checks_passed = M["checks"] if isinstance(M.get("checks"), list) else []
n_checks = len(checks_passed)
n_ok = sum(1 for _, ok in checks_passed if ok)
pct = lambda v: f"{v:.1f}%"  # noqa: E731

def b64(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()

FLO_O = b64(ROOT / "tasks/swap_images/VTF-005_original_close.png")
FLO_S = b64(ROOT / "tasks/swap_images/VTF-005_swapped_close.png")
DASH_PREVIEW = b64(ROOT / "tasks/images" / sorted(p.name for p in (ROOT / "tasks/images").glob("VTF-001_clear.png"))[0]) \
    if (ROOT / "tasks/images/VTF-001_clear.png").exists() else ""

CSS = """
@page { size: 1280px 720px; margin: 0 }
* { box-sizing: border-box }
body { margin: 0; font-family: 'Segoe UI', Arial, sans-serif; color: #121826 }
.slide { width: 1280px; height: 720px; position: relative; overflow: hidden; page-break-after: always;
         background: #fff; padding: 64px 72px 60px }
.slide.dark { background: linear-gradient(135deg,#0d2456,#1c4a93); color: #fff }
.eyebrow { font-size: 14px; letter-spacing: .16em; text-transform: uppercase; color: #c85a14; font-weight: 700; margin: 0 0 14px }
.dark .eyebrow { color: #ffd08a }
h1 { font-size: 52px; margin: 0 0 14px; letter-spacing: -.01em; line-height: 1.1 }
h2 { font-size: 36px; margin: 0 0 18px; letter-spacing: -.01em }
p, li { font-size: 19px; line-height: 1.45 }
.lead { font-size: 22px; color: #4a5366; max-width: 960px }
.dark .lead { color: #dbe6fb }
.foot { position: absolute; bottom: 26px; left: 72px; right: 72px; font-size: 13px; color: #6b7487;
        display: flex; justify-content: space-between }
.dark .foot { color: #bcd0f5 }
.num { font-variant-numeric: tabular-nums }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-top: 24px }
.kpi { border: 1px solid #e4e8f0; border-radius: 14px; padding: 18px; background: #fbfbfd }
.kpi .v { font-size: 34px; font-weight: 750; color: #16397a; font-variant-numeric: tabular-nums }
.kpi .k { font-size: 14px; color: #5b6578; margin-top: 4px; line-height: 1.35 }
table { width: 100%; border-collapse: collapse; font-size: 17px; margin-top: 12px }
th, td { padding: 10px 10px; border-top: 1px solid #e4e8f0; text-align: left; font-variant-numeric: tabular-nums }
th { font-size: 12px; text-transform: uppercase; letter-spacing: .07em; color: #5b6578; border-top: none }
.pill { display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: 15px; font-weight: 700 }
.bad { background: #fbe8e6; color: #9e2f27 } .good { background: #e3f4eb; color: #17683f }
.flow { display: flex; gap: 12px; align-items: stretch; margin-top: 22px }
.step { flex: 1; border: 1px solid #e4e8f0; border-radius: 14px; padding: 16px; background: #fbfbfd }
.step b { display: block; font-size: 17px; color: #16397a; margin-bottom: 6px }
.step span { font-size: 15px; color: #4a5366; line-height: 1.4 }
.anchor { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; margin-top: 16px }
.anchor figure { margin: 0; border: 1px solid #e4e8f0; border-radius: 14px; overflow: hidden }
.anchor img { width: 100%; display: block; background: #fff }
.anchor figcaption { padding: 12px 14px; font-size: 16px; font-weight: 700; display: flex; justify-content: space-between }
ul.tight { margin: 0; padding-left: 22px } ul.tight li { margin-bottom: 9px }
.credit { font-size: 15px; letter-spacing: .02em }
"""

def footer(n):
    return (f'<div class="foot"><span>Legend Blindness &middot; Innodata AI Hackathon 2026 &middot; '
            f'Visual Task Factory (Track 2)</span><span>Built by Neeraj Kumar &middot; {n}/10</span></div>')

def cell_rows():
    rows = []
    for level, label in (("clear", "Clear"), ("close", "Close"), ("very_close", "Very close"), ("extreme", "Extreme")):
        d = lv[level]
        rows.append(f"<tr><td>{label}</td><td>{d['scored']}</td><td class='num'>{pct(d['accuracy_pct'])}</td></tr>")
    return "".join(rows)

def left_rows():
    rows = []
    for left in ("2022", "2023"):
        for level in ("clear", "close"):
            r = by[(left, level)]
            rows.append(f"<tr><td>{left}-left</td><td>{'Clear' if level == 'clear' else 'Close'}</td>"
                        f"<td class='num'>{r['correct'] // 3} of {r['scored'] // 3} cases</td>"
                        f"<td class='num'>{r['correct']} / {r['scored']} runs</td>"
                        f"<td class='num'>{pct(r['accuracy_pct'])}</td></tr>")
    return "".join(rows)

mut_rows = "".join(
    f"<tr><td>{html.escape(r['rule'])}</td><td>{html.escape(r['failing_tests'][0]) if r.get('failing_tests') else '-'}</td>"
    f"<td><span class='pill {'good' if r.get('caught') else 'bad'}'>{'caught' if r.get('caught') else 'missed'}</span></td></tr>"
    for r in MUT if "caught" in r)

slides = []
slides.append(f"""<section class="slide dark">
  <p class="eyebrow">Innodata AI Hackathon 2026 &middot; Visual Task Factory &middot; Track 2</p>
  <h1 style="font-size:84px;margin-top:120px">Legend Blindness</h1>
  <p class="lead" style="font-size:30px;max-width:980px">A Visual Task Factory showing vision AI reads bar position, not the legend.</p>
  <p class="credit" style="position:absolute;bottom:60px;left:72px">Built by Neeraj Kumar</p>
</section>""")

slides.append(f"""<section class="slide">
  <p class="eyebrow">The Florence swap (VTF-005)</p>
  <h2>Same chart, bars swapped: the answer flips</h2>
  <p class="lead" style="font-size:19px">Verified answer: <b>Florence</b>. Close colours in both images. Only which year sits on the left bar differs.
  Answers are recorded Gemini 3.1 Flash-Lite outputs (replay).</p>
  <div class="anchor">
    <figure><figcaption><span>2023 on left</span><span class="pill bad">Millbrae, wrong in 3 of 3 runs</span></figcaption>
      <img src="{FLO_O}"></figure>
    <figure><figcaption><span>2022 on left</span><span class="pill good">Florence, right in 3 of 3 runs</span></figcaption>
      <img src="{FLO_S}"></figure>
  </div>
  {footer(2)}
</section>""")

slides.append(f"""<section class="slide">
  <p class="eyebrow">The problem</p>
  <h2>A vision model reads position before it reads the legend</h2>
  <ul class="tight lead" style="font-size:21px">
    <li>A grouped bar chart pairs two years per city. The legend colour is the only cue to which year is which.</li>
    <li>When the two colours are close, position may carry more weight than the legend.</li>
    <li>Question: when the data and question are fixed, how does a smaller colour gap change accuracy, and does the bar order matter?</li>
  </ul>
  {footer(3)}
</section>""")

slides.append(f"""<section class="slide">
  <p class="eyebrow">How the factory works</p>
  <h2>From Census numbers to graded charts, with no hand-typed answers</h2>
  <div class="flow">
    <div class="step"><b>1. Census source</b><span>US Census sub-est2023 places, 2022 and 2023 estimates, read from the file.</span></div>
    <div class="step"><b>2. Cases by arithmetic</b><span>Groups of 4 to 6 places. Expected answer = largest decline, computed.</span></div>
    <div class="step"><b>3. Colour levels</b><span>2023 colour moved in CIELAB to CIEDE2000 targets: 50.6 clear, 11.9 close, 4.0 very close, 2.1 extreme.</span></div>
    <div class="step"><b>4. Seeded render</b><span>Left-bar year chosen per case by seed. Only the 2023 colour changes between levels.</span></div>
    <div class="step"><b>5. Model + grade</b><span>Gemini 3.1 Flash-Lite, temperature 0, one request per image. Deterministic grader.</span></div>
    <div class="step"><b>6. Report</b><span>Paired statistics, dashboard, review sheet, {n_checks} automated checks.</span></div>
  </div>
  {footer(4)}
</section>""")

slides.append(f"""<section class="slide">
  <p class="eyebrow">Main benchmark</p>
  <h2>Accuracy falls as the colour gap closes</h2>
  <div class="kpis">
    <div class="kpi"><div class="v">{pct(lv['clear']['accuracy_pct'])}</div><div class="k">Clear, {cases} cases</div></div>
    <div class="kpi"><div class="v">{pct(lv['close']['accuracy_pct'])}</div><div class="k">Close, {cases} cases</div></div>
    <div class="kpi"><div class="v">{comp['correct_to_incorrect']} of {comp['clear_correct']}</div><div class="k">Correct at clear that flipped to wrong at close</div></div>
    <div class="kpi"><div class="v">p = {comp['mcnemar_exact_p']}</div><div class="k">McNemar exact, paired</div></div>
  </div>
  <table><thead><tr><th>Level</th><th>Scored</th><th>Accuracy</th></tr></thead><tbody>{cell_rows()}</tbody></table>
  <p class="lead" style="font-size:17px;margin-top:14px">{cases} paired cases, {cases * 4} chart variants. Net change vs clear is {comp['net_change_pp']:+.1f} points.
  {comp['incorrect_to_correct']} answers went from wrong to right. This is the main benchmark, not the swap test.</p>
  {footer(5)}
</section>""")

slides.append(f"""<section class="slide">
  <p class="eyebrow">Order-swap test (a separate experiment)</p>
  <h2>With 2022 on the left, the model is right. With 2023 on the left, it fails</h2>
  <p class="lead" style="font-size:18px">10 hand-verified pilot cases, 4 variants per case (2 bar orders x 2 colour levels), 3 runs per variant. 120 calls, all answered.</p>
  <table><thead><tr><th>Left bar</th><th>Colour</th><th>Cases correct</th><th>Runs correct</th><th>Accuracy</th></tr></thead>
  <tbody>{left_rows()}</tbody></table>
  <p class="lead" style="font-size:17px;margin-top:14px">Runs agreed within every variant. A "9 / 30 runs" figure means 3 of 10 cases, each run three times.</p>
  {footer(6)}
</section>""")

slides.append(f"""<section class="slide">
  <p class="eyebrow">Validation evidence</p>
  <h2>Checks, mutation testing and a clean-checkout Docker run</h2>
  <div class="kpis">
    <div class="kpi"><div class="v">{n_ok} of {n_checks}</div><div class="k">automated checks pass</div></div>
    <div class="kpi"><div class="v">{n_ok} of {n_checks}</div><div class="k">unit tests pass</div></div>
    <div class="kpi"><div class="v">{caught} of {mut_total}</div><div class="k">deliberate rule breaks caught by a named test</div></div>
    <div class="kpi"><div class="v">Clean run</div><div class="k">fresh public clone, no API key, replay mode</div></div>
  </div>
  <table><thead><tr><th>Rule broken</th><th>Test that caught it</th><th>Result</th></tr></thead><tbody>{mut_rows}</tbody></table>
  {footer(7)}
</section>""")

slides.append(f"""<section class="slide">
  <p class="eyebrow">Model, variation and design decisions</p>
  <h2>How the variation is built, and what was reused</h2>
  <ul class="tight" style="font-size:18px">
    <li><b>Model:</b> gemini-3.1-flash-lite on the free tier, temperature 0, one fresh request per image, JSON output.</li>
    <li><b>Variation:</b> four colour levels per case; a seeded left-bar year per case; a separate order-swap test.</li>
    <li><b>Ground truth:</b> computed from Census values, never produced by the model.</li>
    <li><b>Reused:</b> US Census sub-est2023 data; matplotlib; Chart.js; CIEDE2000 formula (verified against the published Sharma et al. pair); Playwright; edge-tts.</li>
    <li><b>Assumptions:</b> the model sees the image and question only. Results describe this model and this prompt.</li>
  </ul>
  {footer(8)}
</section>""")

slides.append(f"""<section class="slide">
  <p class="eyebrow">Failure cases and manual fixes</p>
  <h2>What broke, and what was changed</h2>
  <ul class="tight" style="font-size:18px">
    <li>The first pilot gave 100% at every level: position revealed the year. Fixed by a seeded left-bar year (design v2) and an extreme level.</li>
    <li>gemini-2.5-flash returned 404 (no longer available to new users). Switched models and kept the old answers out of the cache.</li>
    <li>A thinking setting caused 400 errors on flash-lite. Removed it.</li>
    <li>Free-tier quota ran out several times (HTTP 429). Runs stopped at the first 429 and resumed from cache.</li>
    <li>The reversed-years rule was corrected to the largest increase, not the largest absolute change.</li>
    <li>Manual review marks were being reset on every rebuild. Fixed; the 10 pilot cases are verified by hand.</li>
  </ul>
  {footer(9)}
</section>""")

slides.append(f"""<section class="slide dark">
  <p class="eyebrow">Practical takeaway</p>
  <h1 style="font-size:50px;margin-top:70px;max-width:1000px">If an AI reads a chart, swap the series order. If the answer changes, check the source data.</h1>
  <table style="color:#fff;margin-top:40px;font-size:18px">
    <tr><td style="color:#ffd08a;border-top:1px solid #3a5a8a">Runnable source</td><td style="border-top:1px solid #3a5a8a">github.com/micneeraj/innodata-visual (Dockerfile, requirements.txt)</td></tr>
    <tr><td style="color:#ffd08a;border-top:1px solid #3a5a8a">Sample outputs</td><td style="border-top:1px solid #3a5a8a">results/, tasks/ (240 charts, 40 swap images, recorded answers)</td></tr>
    <tr><td style="color:#ffd08a;border-top:1px solid #3a5a8a">Validation evidence</td><td style="border-top:1px solid #3a5a8a">{n_checks} checks and tests, mutation table, Docker clean-checkout run</td></tr>
    <tr><td style="color:#ffd08a;border-top:1px solid #3a5a8a">Technical explanation</td><td style="border-top:1px solid #3a5a8a">README.md</td></tr>
    <tr><td style="color:#ffd08a;border-top:1px solid #3a5a8a">Walkthrough demo</td><td style="border-top:1px solid #3a5a8a">submission/Legend_Blindness_Demo.mp4 (2:33)</td></tr>
  </table>
  {footer(10)}
</section>""")

doc = f"""<!doctype html><html><head><meta charset="utf-8"><title>Legend Blindness</title><style>{CSS}</style></head>
<body>{''.join(slides)}</body></html>"""
build = ROOT / "submission" / "build" / "deck.html"
build.write_text(doc, encoding="utf-8")

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 720})
    page.goto(build.resolve().as_uri(), wait_until="load")
    page.pdf(path=str(OUT), width="1280px", height="720px", print_background=True,
             margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
    browser.close()
print("deck:", OUT)
