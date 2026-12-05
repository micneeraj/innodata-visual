"""Build the Legend Blindness demo video, fully automated.

Narration: edge-tts (Microsoft neural voice). Screen capture: Playwright records the real dashboard and
two scene pages. Mixing: ffmpeg. Nothing is recorded by hand. Uses recorded answers only (no API calls).

Run from the repository root:  python submission/build_video.py
"""
import asyncio
import html
import json
import pathlib
import shutil
import subprocess
import time

import edge_tts
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
BUILD = ROOT / "submission" / "build"
AUDIO = BUILD / "audio"
SCENES = BUILD / "scenes"
OUT = ROOT / "submission" / "Legend_Blindness_Demo.mp4"
VOICE = "en-US-JennyNeural"
W, H = 1920, 1080

OPENING = ("Which city lost the most population? The verified answer is Florence. "
           "With 2023 on the left, Gemini answered Millbrae three times. "
           "We swapped the bars, keeping the data, colors, and question the same. "
           "Gemini answered Florence three times. "
           "Legend Blindness turns that chart swap into a repeatable test for AI chart reading.")
TERMINAL = ("This is the replay command. It rebuilds every table, chart and check from the 240 recorded answers, "
            "with no API calls. All checks pass.")
DASHBOARD = [
    ("main", "section.findings",
     "This is the main benchmark, a separate experiment. It has 60 paired cases, which is 240 chart variants. "
     "Accuracy fell from 71.7 percent at clear colours to 58.3 percent at close colours. "
     "Eight of the 43 answers that were correct at clear colours flipped to wrong. None flipped the other way. "
     "The McNemar p value is 0.0078."),
    ("main", "h2:has-text('Paired comparisons')",
     "The paired comparison uses the same cases on both sides. Net change is minus 13.3 percentage points, "
     "and no answer flipped from wrong to right."),
    ("main", "h2:has-text('Accuracy by series order')",
     "Within the main run, the left bar matters too. With 2023 on the left and close colours, "
     "the model was right in 0 of 25 complete cases."),
    ("swap", "h2:has-text('Order-swap test')",
     "Now the separate order-swap test. Ten hand-verified cases, four variants per case, three runs per variant, "
     "120 calls. Each chart is shown in both year orders, at clear and close colours."),
    ("swap", "h3:has-text('Original vs swapped order')",
     "With 2022 on the left, the model was right in 10 of 10 cases at both colour levels. "
     "With 2023 on the left, it was right in 3 of 10 cases at clear colours, and 0 of 10 at close. "
     "On screen, 9 of 30 means 3 of 10 cases, each run three times."),
    ("swap", "h3:has-text('Anchor case VTF-005')",
     "The anchor case shows it directly. Millbrae three times with 2023 on the left. "
     "Florence three times with 2022 on the left. The three runs agreed within every variant."),
]
CLOSING = "If an AI reads a chart, swap the series order. If the answer changes, check the source data."

BADGE = {
    "main": "MAIN BENCHMARK &middot; 60 paired cases &middot; 240 chart variants",
    "swap": "ORDER-SWAP TEST &middot; 10 cases &middot; 4 variants &middot; 3 runs &middot; 120 calls",
}


def uri(path):
    return pathlib.Path(path).resolve().as_uri()


def opening_html():
    left = uri(ROOT / "tasks/swap_images/VTF-005_original_close.png")
    right = uri(ROOT / "tasks/swap_images/VTF-005_swapped_close.png")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:{W}px;height:{H}px;background:#0b1224;color:#eef2fb;font-family:'Segoe UI',Arial,sans-serif;overflow:hidden}}
.top{{height:150px;display:flex;align-items:center;justify-content:center;background:#16397a;font-size:58px;font-weight:700}}
.row{{display:flex;gap:60px;justify-content:center;margin-top:44px}}
.col{{width:820px}}
.tag{{font-size:34px;font-weight:700;color:#ffd08a;margin-bottom:14px}}
.chart{{background:#fff;border-radius:14px;padding:10px}} .chart img{{width:100%;display:block}}
.ans{{margin-top:22px;font-size:42px;font-weight:700;padding:16px 22px;border-radius:12px;text-align:center}}
.bad{{background:#5a1f1c;color:#ffb4ad}} .good{{background:#17472f;color:#9ff0c2}}
.src{{position:absolute;bottom:28px;width:100%;text-align:center;font-size:28px;opacity:.8}}
</style></head><body>
<div class="top">Verified answer: Florence</div>
<div class="row">
 <div class="col"><div class="tag">2023 on left</div><div class="chart"><img src="{left}"></div>
  <div class="ans bad">Millbrae, wrong in 3 of 3 runs</div></div>
 <div class="col"><div class="tag">2022 on left</div><div class="chart"><img src="{right}"></div>
  <div class="ans good">Florence, right in 3 of 3 runs</div></div>
</div>
<div class="src">Recorded Gemini 3.1 Flash-Lite outputs (replay)</div>
</body></html>"""


def terminal_html():
    out = (BUILD / "terminal_output.txt").read_text(encoding="utf-8")
    body = html.escape(out)
    cmd = html.escape("PS C:\\Users\\neeraj\\Desktop\\innodata-visual> python -u run_pipeline.py --replay --cases 60")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:{W}px;height:{H}px;background:#0c0f14;color:#d7dde8;font-family:Consolas,'Cascadia Mono',monospace;overflow:hidden}}
.bar{{height:52px;background:#1d232e;display:flex;align-items:center;padding:0 24px;font-size:24px;color:#9aa6b8;font-family:'Segoe UI',Arial}}
.dot{{width:16px;height:16px;border-radius:50%;margin-right:10px;display:inline-block}}
pre{{margin:40px 56px;font-size:34px;line-height:1.5;white-space:pre-wrap}}
.cmd{{color:#8fd3ff}} .ok{{color:#9ff0c2}}
</style></head><body>
<div class="bar"><span class="dot" style="background:#ff5f56"></span><span class="dot" style="background:#ffbd2e"></span>
<span class="dot" style="background:#27c93f"></span>&nbsp;&nbsp;Legend Blindness &middot; replay mode, no API calls</div>
<pre><span class="cmd">{cmd}</span>
{body}
<span class="cmd">PS C:\\Users\\neeraj\\Desktop\\innodata-visual&gt;</span> <span style="opacity:.5">_</span></pre>
</body></html>"""


def closing_html():
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:{W}px;height:{H}px;background:linear-gradient(135deg,#0d2456,#1c4a93);color:#fff;font-family:'Segoe UI',Arial,sans-serif;
display:flex;flex-direction:column;align-items:center;justify-content:center;overflow:hidden}}
h1{{font-size:96px;margin:0 0 40px;letter-spacing:-.01em}} p{{font-size:46px;max-width:1500px;text-align:center;line-height:1.35;margin:0}}
.foot{{position:absolute;bottom:40px;font-size:30px;opacity:.85}}
</style></head><body><h1>Legend Blindness</h1><p>{html.escape(CLOSING)}</p>
<div class="foot">github.com/micneeraj/innodata-visual &middot; Built by Neeraj Kumar</div></body></html>"""


async def synth(text, name):
    path = AUDIO / f"{name}.mp3"
    await edge_tts.Communicate(text, VOICE).save(str(path))
    return path


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                          "default=nw=1:nk=1", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def main():
    shutil.rmtree(AUDIO, ignore_errors=True)
    AUDIO.mkdir(parents=True, exist_ok=True)
    SCENES.mkdir(parents=True, exist_ok=True)
    (SCENES / "opening.html").write_text(opening_html(), encoding="utf-8")
    (SCENES / "terminal.html").write_text(terminal_html(), encoding="utf-8")
    (SCENES / "closing.html").write_text(closing_html(), encoding="utf-8")

    clips = [("opening", OPENING, 1.5), ("terminal", TERMINAL, 2.5)]
    clips += [(f"dash{i}", text, 1.0) for i, (_, _, text) in enumerate(DASHBOARD)]
    clips += [("closing", CLOSING, 4.0)]
    texts = {"opening": OPENING, "terminal": TERMINAL, "closing": CLOSING}
    texts.update({f"dash{i}": t for i, (_, _, t) in enumerate(DASHBOARD)})
    audio = {}
    for name, text in texts.items():
        audio[name] = asyncio.run(synth(text, name))
    dur = {n: duration(p) for n, p in audio.items()}

    # planned schedule: each scene holds for its narration plus a pad
    plan = []
    t = 0.0
    def add(name, hold, kind):
        nonlocal t
        plan.append({"name": name, "start": t, "hold": hold, "kind": kind})
        t += hold
    add("opening", max(dur["opening"] + 1.5, 20.0), "opening")
    add("terminal", max(dur["terminal"] + 2.5, 15.0), "terminal")
    for i, (kind, sel, _) in enumerate(DASHBOARD):
        add(f"dash{i}", max(dur[f"dash{i}"] + 1.0, 9.0), kind)
    add("closing", dur["closing"] + 4.0, "closing")
    total = t

    # Playwright screen recording
    video_dir = BUILD / "video"
    shutil.rmtree(video_dir, ignore_errors=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": W, "height": H}, record_video_dir=str(video_dir),
                                  record_video_size={"width": W, "height": H})
        page = ctx.new_page()
        t0 = time.monotonic()

        def wait_until(offset):
            remaining = offset - (time.monotonic() - t0)
            if remaining > 0:
                time.sleep(remaining)

        page.goto(uri(SCENES / "opening.html"))
        page.wait_for_timeout(300)
        wait_until(plan[1]["start"])
        page.goto(uri(SCENES / "terminal.html"))
        wait_until(plan[2]["start"])
        page.goto(uri(ROOT / "results/dashboard/index.html"), wait_until="networkidle")
        page.add_style_tag(content=".legend-badge{position:fixed;top:18px;right:18px;z-index:9999;background:#0d2456;color:#fff;"
                                   "padding:12px 20px;border-radius:12px;font:600 20px 'Segoe UI',Arial;box-shadow:0 6px 20px rgba(0,0,0,.35)}")
        for i, (kind, sel, _) in enumerate(DASHBOARD):
            entry = plan[2 + i]
            wait_until(entry["start"])
            page.evaluate("(txt) => { let b=document.getElementById('lbadge'); if(!b){b=document.createElement('div');"
                          "b.id='lbadge';b.className='legend-badge';document.body.appendChild(b);} b.innerHTML=txt; }",
                          BADGE[kind])
            page.locator(sel).first.evaluate(
                "el => el.scrollIntoView({behavior: 'smooth', block: 'start'})")
        wait_until(plan[-1]["start"])
        page.goto(uri(SCENES / "closing.html"))
        wait_until(total)
        video_path = page.video.path()
        ctx.close()
        browser.close()
    video_file = pathlib.Path(video_path)

    # audio mix at scheduled offsets
    names = list(audio.keys())
    starts = {}
    order = ["opening", "terminal"] + [f"dash{i}" for i in range(len(DASHBOARD))] + ["closing"]
    for entry in plan:
        starts[entry["name"]] = entry["start"]
    inputs = []
    filt = []
    for idx, name in enumerate(order):
        inputs += ["-i", str(audio[name])]
        ms = int(round(starts[name] * 1000)) + 0
        filt.append(f"[{idx}:a]adelay={ms}|{ms},volume=1.0[a{idx}]")
    mix_in = "".join(f"[a{i}]" for i in range(len(order)))
    filt.append(f"{mix_in}amix=inputs={len(order)}:normalize=0,atrim=0:{total:.2f}[aout]")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filt),
                    "-map", "[aout]", "-c:a", "aac", "-b:a", "192k", str(BUILD / "narration.m4a")], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_file), "-i", str(BUILD / "narration.m4a"),
                    "-filter_complex", f"[0:v]scale={W}:{H},fps=30,format=yuv420p[v]",
                    "-map", "[v]", "-map", "1:a", "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(OUT)], check=True)
    final = duration(OUT)
    (BUILD / "video_plan.json").write_text(json.dumps({"plan": plan, "narration_seconds": dur,
                                                       "total_planned": total, "final_duration": final}, indent=2),
                                           encoding="utf-8")
    print(f"video: {OUT}  duration {final:.2f}s  (planned {total:.2f}s)")


if __name__ == "__main__":
    main()
