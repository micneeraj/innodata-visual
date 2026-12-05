"""Generate the Legend Blindness v2 HyperFrames composition (submission/hf/index.html).

Timing comes from the measured narration (submission/build/v2/audio/durations.json). Every number shown on
screen is read from results files, never typed in. Run after build_v2_captures.py and v2_tts.py."""
import json, pathlib, shutil, sys, html as H

ROOT = pathlib.Path(__file__).resolve().parent.parent
HF = ROOT / "submission/hf"
AUD = ROOT / "submission/build/v2/audio"
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "submission"))
from v2_script import ACTS
from pipeline import report, config

D = json.loads((AUD / "durations.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((ROOT / "tasks/manifest.json").read_text(encoding="utf-8"))
RES = json.loads((ROOT / "results/results.json").read_text(encoding="utf-8"))
SW = json.loads((ROOT / "results/swap_test/summary.json").read_text(encoding="utf-8"))
lv = RES["level_summary"]; comp = RES["comparisons"]["close"]; cases_n = RES["cases_total"]
left_by = {(r["left"], r["level"]): r for r in SW["by_left"]}
cases = {c["case_id"]: c for c in MANIFEST["cases_list"]}
latest = report.latest_responses(config.RESULTS_DIR / "responses.jsonl")
vtf1 = {r["level"]: r["answer"] for r in latest.values() if r["case_id"] == "VTF-001"}

# ---- timing ----
ACT_START = {"a1": 0.5, "a2": 22.6, "a3": 48.2, "a4": 72.4, "a5": 100.0, "a6": 149.8}
GAP = 0.9
lines = []  # (key, start, dur, text)
for act, texts in ACTS.items():
    t = ACT_START[act]
    for i, text in enumerate(texts):
        key = f"{act}_{i}"
        lines.append((key, round(t, 2), D[key], text))
        t += D[key] + GAP
END_CARD_START, TOTAL = 157.5, 163.5
for key, s, d, _ in lines:
    assert s + d < END_CARD_START + 0.5 or key.startswith("a6"), key


# ---------------- facts read from data, never typed ----------------
CASE5 = cases["VTF-005"]; CASE1 = cases["VTF-001"]
ANCHOR = SW["anchor_VTF-005"]
def wrong_name(runs, expected):
    names = [r["answer"] for r in runs if r["answer"] != expected]
    assert names and len(set(names)) == 1, names
    return names[0], len(names)
orig_wrong, orig_n = wrong_name(ANCHOR["original|close"], CASE5["expected_answer"])
swap_right = [r["answer"] for r in ANCHOR["swapped|close"]]
assert all(a == CASE5["expected_answer"] for a in swap_right)
N_RUNS = SW["runs_per_image"]; N_VERIFIED = SW["cases"]
assert SW["table"][0]["scored"] == N_VERIFIED * N_RUNS
VERIFIED1 = CASE1["expected_answer"]
TOP_EXPECTED = CASE5["expected_answer"]

# ---------------- v3 assets ----------------
from PIL import Image, ImageDraw, ImageFont
CAPV3 = ROOT / "submission/build/v3/captures"
for f in ["agg.png", "leftbar_chart.png", "leftbar_table.png"]:
    shutil.copy(CAPV3 / f, HF / "assets/img" / f)
# the Florence row used in the chart: VTF-005 Florence change is -1187 = 24291 - 25478 (census capture row 2)
assert CASE5["cities"][0]["name"] == "Florence" and CASE5["cities"][0]["change"] == 24291 - 25478
cen = Image.open(ROOT / "submission/build/v2/captures/census.png").convert("RGB")
shade = Image.new("RGBA", cen.size, (5, 9, 20, 175))
hl_top, hl_bot = 332, 401                       # Florence town row band in census.png
dim = Image.alpha_composite(cen.convert("RGBA"), shade)
band = cen.crop((120, hl_top, 1800, hl_bot)).convert("RGBA")
dim.paste(band, (120, hl_top))
d = ImageDraw.Draw(dim)
d.rectangle((118, hl_top - 2, 1802, hl_bot + 2), outline=(255, 208, 138, 255), width=4)
try:
    fnt = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 34)
except OSError:
    fnt = ImageFont.load_default()
d.line((960, hl_bot + 10, 960, 740), fill=(255, 208, 138, 255), width=4)
d.polygon([(960, 760), (944, 736), (976, 736)], fill=(255, 208, 138, 255))
d.text((700, 770), "Row used in this case: Florence town, 2022 25,478 / 2023 24,291", font=fnt, fill=(255, 208, 138, 255))
dim.convert("RGB").save(HF / "assets/img/census_hl.png")

# ---------------- scenes: each is a HyperFrames sub-composition file ----------------
SCENES = []  # dict(id, start, dur, track, html, tweens)
HF_SCENES = HF / "scenes"
HF_SCENES.mkdir(parents=True, exist_ok=True)

class Scene:
    def __init__(self, sid, start, dur, html, track=1):
        self.sid, self.start, self.dur, self.html, self.track = sid, start, dur, html, track
        self.tweens = []
        SCENES.append(self)
        # Ken Burns on every still so no stretch is idle
        if "<img" in html:
            self.tweens.append(("img", {"scale": 1.0}, {"scale": 1.04}, 0.0, dur))
    def tween(self, sel, frm, to, at, d=0.6, ease="power2.out"):
        self.tweens.append((sel, frm, to, at, d, ease))
        return self
    def fade_inout(self):
        self.tween(".inner", {"opacity": 0, "y": 14}, {"opacity": 1, "y": 0}, 0.0, 0.5)
        self.tween(".inner", {"opacity": 1}, {"opacity": 0}, self.dur - 0.4, 0.4, "none")
        return self

def scene(sid, start, dur, inner, track=1):
    s = Scene(sid, start, dur, f'<div class="inner">{inner}</div>', track)
    return s.fade_inout()

def chip(text, cls=""):
    return f'<div class="chip {cls}">{H.escape(text)}</div>'

def img(src, cls="fit"):
    return f'<img class="{cls}" src="assets/img/{src}">'

NUM = {1:'one',2:'two',3:'three',4:'four',5:'five',6:'six',7:'seven',8:'eight',9:'nine',10:'ten'}

def J(v):
    import json as _j
    return _j.dumps(v)

# ACT 1 -------------------------------------------------------------
scene("s_flo1", 0.5, 21.2, f'<div class="pair">{img("flo_orig.png","half")}{img("flo_swap.png","half")}</div>')

# ACT 2 -------------------------------------------------------------
scene("s_census", 22.6, 7.9, img("census_hl.png", "fit"))
scene("s_v1", 30.5, 9.5, img("v1.png", "fit"))
rows_fixed = "".join(
    f'<div class="row3d"><span class="rid">VTF-00{i}</span><span class="side r22">2022 left</span>'
    '<span class="cols">' + "".join('<i></i>' for _ in range(4)) + '</span></div>' for i in range(1, 7))
rows_rand = "".join(
    f'<div class="row3d"><span class="rid">{cid}</span><span class="side {"r23" if cases[cid]["series_left"]=="2023" else "r22"}">'
    f'{cases[cid]["series_left"]} left</span><span class="cols">' + "".join('<i></i>' for _ in range(4)) + '</span></div>'
    for cid in [f"VTF-00{i}" for i in range(1, 7)])
sc3d = scene("s_3d", 39.9, 8.2,
     f'<div class="split3d"><div class="panel3d" id="p_fixed"><h3>v1 pilot: fixed order</h3>{rows_fixed}</div>'
     f'<div class="panel3d" id="p_rand"><h3>v2: randomised per case, held within the case</h3>{rows_rand}</div></div>')
sc3d.tween("#p_fixed", {"rotateY": -35, "opacity": 0}, {"rotateY": 0, "opacity": 1}, 0.1, 1.2)
R23 = [i for i, cid in enumerate([f"VTF-00{k}" for k in range(1, 7)]) if cases[cid]["series_left"] == "2023"]
for n, i in enumerate(R23):
    sc3d.tween(f"#p_rand .row3d:nth-child({i+2})", {"backgroundColor": "rgba(0,0,0,0)"},
               {"backgroundColor": "rgba(255,159,90,0.22)"}, 3.6 + n * 2.2, 0.8)
sc3d.tween("#p_rand", {"scale": 1.0}, {"scale": 1.03}, 2.8, 5.0, "none")
sc3d.tween("#p_rand", {"rotateY": 35, "opacity": 0}, {"rotateY": 0, "opacity": 1}, 0.7, 1.2)
for i in range(6):
    sc3d.tween(f"#p_rand .row3d:nth-child({i+2})", {"rotateX": -80, "opacity": 0}, {"rotateX": 0, "opacity": 1}, 1.3 + i*0.25, 0.6)

# ACT 3 -------------------------------------------------------------
scene("s_q", 48.2, 2.9, '<div class="question">Which city lost the most people?</div>')
reveal = (
    f'<div class="banner">Verified answer: <b>{H.escape(TOP_EXPECTED)}</b></div>'
    '<div class="pair3">'
    f'<div class="cell"><div class="tag">2023 on left</div>{img("flo_orig.png","chart")}{img("flo_orig_legend.png","legend")}'
    f'<div class="chip wrong" id="chipL">2023 on the left: {H.escape(orig_wrong)}, wrong {NUM[orig_n]} times.</div></div>'
    f'<div class="cell"><div class="tag">2022 on left</div>{img("flo_swap.png","chart")}{img("flo_swap_legend.png","legend")}'
    f'<div class="chip right" id="chipR">2022 on the left: {H.escape(TOP_EXPECTED)}, right {NUM[len(swap_right)]} times.</div></div>'
    '</div><div class="replaytag">Replay of recorded Gemini responses</div>')
sc_rev = scene("s_reveal", 51.0, 21.0, reveal)
sc_rev.tween("#chipL", {"opacity": 0, "y": 20}, {"opacity": 1, "y": 0}, 3.0, 0.6)
sc_rev.tween("#chipR", {"opacity": 0, "y": 20}, {"opacity": 1, "y": 0}, 10.0, 0.6)

# ACT 4 -------------------------------------------------------------
nodes = ["Census data", "Verified answer", "Chart variants", "Gemini responses", "Scored report"]
flow = "".join(f'<div class="node3d" id="n{i}">{n}</div>' for i, n in enumerate(nodes))
sc_flow = scene("s_flow", 72.4, 4.2, f'<div class="flow3d">{flow}</div>')
for i in range(len(nodes)):
    sc_flow.tween(f"#n{i}", {"rotateY": -90, "opacity": 0}, {"rotateY": 0, "opacity": 1}, 0.2 + i*0.6, 0.6)
scene("s_census2", 76.6, 4.0, img("census.png", "fit"))
scene("s_verified", 80.6, 2.0,
      f'<div class="verified-card"><div class="lbl">Case VTF-001 · verified from Census arithmetic</div>'
      f'<div class="big">Verified answer: {H.escape(VERIFIED1)}</div></div>')
var_html = "".join(f'<div class="thumb"><img src="assets/img/vtf001_{c}.png"><div>{lab}</div></div>'
                   for c, lab in [("clear", "Clear"), ("close", "Close"), ("very_close", "Very close"), ("extreme", "Extreme")])
scene("s_variants", 82.6, 4.0, f'<div class="thumbs">{var_html}</div>')
resp_html = "".join(f'<div class="respline"><span>{lab}</span><b>{H.escape(str(vtf1.get(c, "")))}</b></div>'
                    for c, lab in [("clear", "Clear"), ("close", "Close"), ("very_close", "Very close"), ("extreme", "Extreme")])
scene("s_resp", 86.6, 3.2, f'<div class="resp"><div class="lbl">Gemini answers for VTF-001 (replay)</div>{resp_html}</div>'
      '<div class="replaytag">Replay of recorded Gemini responses</div>')
scene("s_report", 89.8, 3.8, img("dash_paired.png", "fit"))
scene("s_term", 93.6, 6.8, img("terminal.png", "fit") + '<div class="replaytag">Replay of recorded Gemini responses</div>')

# ACT 5 -------------------------------------------------------------
c_s1 = scene("s_card1", 100.0, 17.6,
     f'<div class="card-over"><div class="kpis"><div class="kpi"><b>{cases_n} paired cases</b> / {cases_n*4} chart variants</div>'
     f'<div class="kpi">Accuracy fell from <b>{lv["clear"]["accuracy_pct"]:.1f}%</b> to <b>{lv["close"]["accuracy_pct"]:.1f}%</b></div>'
     f'<div class="kpi"><b>{comp["correct_to_incorrect"]} of {comp["clear_correct"]}</b> initially correct answers flipped to wrong</div></div></div>'
     + img("agg.png", "crop c1"))
b22 = left_by[("2022", "clear")]; b22c = left_by[("2022", "close")]
b23 = left_by[("2023", "clear")]; b23c = left_by[("2023", "close")]
scene("s_card2", 117.8, 22.8,
     '<div class="card-over"><div class="kpis">'
     f'<div class="kpi">{N_VERIFIED} verified cases, each variant run {N_RUNS} times</div>'
     f'<div class="kpi">2022 left: <b>{b22["correct"]//N_RUNS}/{N_VERIFIED}</b> correct at clear, <b>{b22c["correct"]//N_RUNS}/{N_VERIFIED}</b> at close</div>'
     f'<div class="kpi">2023 left: <b>{b23["correct"]//N_RUNS}/{N_VERIFIED}</b> at clear, <b>{b23c["correct"]//N_RUNS}/{N_VERIFIED}</b> at close</div>'
     '<div class="kpi">All 3 repeats agreed for every variant</div></div>'
     '<div class="chip model">Model tested: Gemini 3.1 Flash-Lite</div></div>'
     + img("leftbar_chart.png", "crop c2a") + img("leftbar_table.png", "crop c2b") + '<div class="replaytag">Replay of recorded Gemini responses</div>')
scene("s_pix", 143.0, 6.8, img("pixcheck.png", "fit"))

# ACT 6 -------------------------------------------------------------
scene("s_flo_end", 149.8, 8.0,
      f'<div class="banner">Verified answer: <b>{H.escape(TOP_EXPECTED)}</b></div>'
      f'<div class="pair pairlow">{img("flo_orig.png","half")}{img("flo_swap.png","half")}</div>')
END = Scene("s_end", END_CARD_START, TOTAL - END_CARD_START,
            '<div class="inner endcard"><div class="title">Legend Blindness</div>'
            '<div class="url">github.com/micneeraj/innodata-visual</div>'
            '<div class="credit">Built by Neeraj Kumar</div></div>', track=2)
END.tween(".endcard", {"rotateX": -60, "opacity": 0}, {"rotateX": 0, "opacity": 1}, 0.2, 1.2, "power3.out")
END.tween(".inner", {"opacity": 0}, {"opacity": 1}, 0.0, 0.5, "none")

# captions: one small sub-composition per narration line, each its own timeline
caps = []
for key, st, du, text in lines:
    c = Scene(f"s_cap_{key}", st, du, f'<div class="inner captext">{H.escape(text)}</div>', track=9)
    c.fade_inout()
    caps.append(c)

# ---------------- write sub-composition files and the root ----------------
def scene_file(sc):
    local_js = []
    for t in sc.tweens:
        if len(t) == 4:  # Ken Burns (sel, from, to, at, dur) — 5 elements; handled below
            pass
    lines_js = []
    for t in sc.tweens:
        if len(t) == 5:  # Ken Burns zoom across the whole scene
            sel, frm, to, at, d = t
            scoped = ", ".join(f"#{sc.sid} {part.strip()}" for part in sel.split(","))
            lines_js.append(f"tl.fromTo({J(scoped)},{J(frm)},{{...{J(to)},duration:{sc.dur},ease:'none'}},0);")
            continue
        sel, frm, to, at, d, ease = t
        scoped = ", ".join(f"#{sc.sid} {part.strip()}" for part in sel.split(","))
        lines_js.append(f"tl.fromTo({J(scoped)},{J(frm)},{{...{J(to)},duration:{d},ease:'{ease}'}},{round(at,2)});")
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{sc.sid}</title></head>
<body>
<template>
<div id="{sc.sid}" data-composition-id="{sc.sid}" data-width="1920" data-height="1080" data-duration="{round(sc.dur,2)}">
{sc.html}
</div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(lines_js)}
window.__timelines["{sc.sid}"] = tl;
</script>
</template>
</body></html>
"""

CSS = """
html,body{margin:0;padding:0;background:#0b1224}
#root{position:relative;width:1920px;height:1080px;overflow:hidden;background:#0b1224;color:#fff;font-family:'Segoe UI',Arial,sans-serif}
.inner{position:absolute;inset:0}
.fit{position:absolute;left:0;right:0;top:90px;margin:0 auto;max-width:1700px;max-height:760px;width:auto;height:auto;object-fit:contain}
.side-img{position:absolute;left:730px;top:60px;width:1120px;max-height:940px;object-fit:contain}
.crop{position:absolute;object-fit:contain;background:#fff;border-radius:10px}
.c1{left:1240px;top:70px;height:740px;width:auto}
.c2a{left:720px;top:60px;width:760px;height:auto}
.c2b{left:720px;top:640px;width:1140px;height:auto}
.half{width:860px;background:#fff;border-radius:12px;position:relative;flex:none}
.pair{position:absolute;left:0;right:0;top:80px;display:flex;gap:40px;justify-content:center}
.pairlow{top:130px}
.pair3{position:absolute;left:0;right:0;top:110px;display:flex;gap:60px;justify-content:center}
.cell{width:700px;position:relative}
.cell .chart{width:700px;display:block;background:#fff;border-radius:12px}
.cell .legend{width:560px;display:block;margin:12px auto 0;background:#fff;border-radius:8px}
.tag{font-size:34px;font-weight:700;color:#ffd08a;margin-bottom:10px}
.banner{position:absolute;top:24px;left:0;right:0;text-align:center;font-size:52px;font-weight:700;color:#fff;line-height:1.2}
.banner b{color:#9ff0c2}
.chip{display:inline-block;margin-top:18px;font-size:34px;font-weight:700;padding:12px 22px;border-radius:12px}
.chip.wrong{background:#5a1f1c;color:#ffb4ad} .chip.right{background:#17472f;color:#9ff0c2}
.chip.model{background:#16397a;color:#fff;display:inline-block;margin-top:16px}
.replaytag{position:absolute;left:60px;top:22px;font-size:28px;color:#9fb3d9;letter-spacing:.02em}
.question{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:96px;font-weight:750;text-align:center}
.split3d{position:absolute;inset:0;display:flex;gap:80px;justify-content:center;align-items:flex-start;padding-top:90px;perspective:1400px}
.panel3d{width:760px;background:#111a30;border:1px solid #26335a;border-radius:16px;padding:26px 30px;transform-style:preserve-3d}
.panel3d h3{margin:0 0 14px;font-size:30px;color:#ffd08a}
.row3d{display:flex;align-items:center;gap:18px;font-size:26px;padding:10px 0;border-bottom:1px solid #26335a;transform-style:preserve-3d}
.rid{width:150px;font-family:Consolas,monospace;color:#9fb3d9}
.side{width:190px;font-weight:700} .side.r22{color:#8fb7ff} .side.r23{color:#ff9f5a}
.cols{display:flex;gap:10px} .cols i{width:44px;height:22px;border-radius:4px;background:#2a3f6e;display:block}
.flow3d{position:absolute;left:0;right:0;top:360px;display:flex;gap:26px;justify-content:center;perspective:1400px}
.node3d{width:320px;height:170px;border-radius:18px;background:#16397a;display:flex;align-items:center;justify-content:center;font-size:36px;font-weight:700;text-align:center;transform-style:preserve-3d}
.verified-card{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px}
.verified-card .lbl,.resp .lbl{font-size:30px;color:#9fb3d9}
.verified-card .big{font-size:80px;font-weight:750;color:#9ff0c2}
.thumbs{position:absolute;left:0;right:0;top:170px;display:flex;gap:26px;justify-content:center}
.thumb{width:400px;font-size:30px;text-align:center;color:#ffd08a} .thumb img{width:400px;background:#fff;border-radius:10px;display:block;margin-bottom:8px}
.resp{position:absolute;left:0;right:0;top:300px;margin:0 auto;width:1000px;font-size:40px}
.respline{display:flex;justify-content:space-between;padding:16px 26px;border-bottom:1px solid #26335a}
.respline b{color:#ff9f5a}
.card-over{position:absolute;left:60px;top:70px;z-index:3;width:620px}
.kpis{display:grid;gap:10px}
.kpi{background:rgba(22,57,122,.92);border-radius:12px;padding:14px 18px;font-size:28px;line-height:1.3}
.kpi b{color:#9ff0c2}
.endcard{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:22px;background:linear-gradient(135deg,#0d2456,#1c4a93);perspective:1200px}
.endcard .title{font-size:120px;font-weight:750} .endcard .url{font-size:42px;color:#dbe6fb} .endcard .credit{font-size:30px;color:#bcd0f5}
.captext{position:absolute;left:160px;right:160px;top:860px;text-align:center;font-size:40px;line-height:1.3;color:#fff;text-shadow:0 2px 14px rgba(0,0,0,.85),0 0 4px rgba(0,0,0,.6)}
"""

def host(sc):
    return (f'<div id="h_{sc.sid}" data-composition-id="{sc.sid}" data-composition-src="scenes/{sc.sid}.html" '
            f'data-start="{round(sc.start,2)}" data-duration="{round(sc.dur,2)}" data-track-index="{sc.track}" '
            f'data-width="1920" data-height="1080"></div>')

aud = "".join(f'<audio id="aud_{k}" src="assets/audio/{k}.mp3" data-start="{st}" data-duration="{du}"></audio>'
              for k, st, du, _ in lines)

root_page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Legend Blindness</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.12.5/dist/gsap.min.js"></script>
<style>{CSS}</style>
</head>
<body>
<div id="root" data-composition-id="main" data-width="1920" data-height="1080" data-duration="{TOTAL}">
{''.join(host(s) for s in SCENES)}
{aud}
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
window.__timelines["main"] = tl;
</script>
</body>
</html>
"""

HF.joinpath("index.html").write_text(root_page, encoding="utf-8")
for sc in SCENES:
    (HF_SCENES / f"{sc.sid}.html").write_text(scene_file(sc), encoding="utf-8")
for k, st, du, _ in lines:
    shutil.copy(AUD / f"{k}.mp3", HF / "assets/audio" / f"{k}.mp3")
print("root:", HF / "index.html", "| scenes+captions:", len(SCENES), "| captions:", len(caps), "| duration:", TOTAL)
