"""Playwright captures for the v2 demo: Census source rows, v1 layout, terminal replay, dashboard sections,
and the pixel check measured over all 60 clear/close pairs. Uses recorded results only; no API calls."""
import csv, html, json, pathlib, subprocess, sys
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
CAP = ROOT / "submission/build/v2/captures"
CAP.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "submission"))
import build_video as bv  # terminal page builder, shared with v1

# ---- pixel check over all recorded clear/close pairs (same rule as the unit test) ----
m = json.loads((ROOT / "tasks/manifest.json").read_text(encoding="utf-8"))
from pipeline import config
bg = np.array([int(config.BACKGROUND.lstrip("#")[i:i+2], 16) for i in (0, 2, 4)], dtype=float)
same_geom = 0; total = 0; differing_px = []
for case in m["cases_list"]:
    a = np.asarray(Image.open(ROOT / case["images"]["clear"]).convert("RGB"), dtype=float)
    b = np.asarray(Image.open(ROOT / case["images"]["close"]).convert("RGB"), dtype=float)
    ma = np.linalg.norm(a - bg, axis=2) > 30; mb = np.linalg.norm(b - bg, axis=2) > 30
    total += 1
    same_geom += int(np.array_equal(ma, mb) and a.shape == b.shape)
    differing_px.append(int(np.any(a != b, axis=2).sum()))
pixcheck = {"pairs": total, "identical_geometry": same_geom, "median_pixels_differ": int(np.median(differing_px)),
            "image_size": f"{Image.open(ROOT / m['cases_list'][0]['images']['clear']).size[0]}x{Image.open(ROOT / m['cases_list'][0]['images']['clear']).size[1]}"}
(ROOT / "submission/build/v2/pixel_check.json").write_text(json.dumps(pixcheck, indent=2), encoding="utf-8")
print("pixel check:", pixcheck)

# ---- Census source rows (real lines from the file) ----
rows = list(csv.DictReader(open(ROOT / "data/sub-est2023.csv", encoding="latin-1", newline="")))
wanted = {"Florence", "Millbrae", "Wooster", "Calabasas"}
pick = [r for r in rows if r["SUMLEV"] == "162" and any(w in r["NAME"] for w in wanted)][:6]
header = "SUMLEV,STATE,PLACE,NAME,POPESTIMATE2022,POPESTIMATE2023".split(",")
body = "".join("<tr>" + "".join(f"<td>{html.escape(r[k])}</td>" for k in header) + "</tr>" for r in pick)
census_html = f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:1920px;height:1080px;background:#0b1224;color:#eef2fb;font-family:'Segoe UI',Arial;padding:90px 120px;box-sizing:border-box}}
.src{{font-size:30px;color:#ffd08a;margin-bottom:12px;font-weight:600}} .file{{font-family:Consolas,monospace;font-size:24px;color:#9fb3d9;margin-bottom:30px}}
table{{border-collapse:collapse;width:100%;font-family:Consolas,monospace;font-size:30px;background:#111a30}}
th,td{{padding:16px 18px;border-bottom:1px solid #26335a;text-align:left}} th{{color:#8fb7ff;font-size:26px}}
td:nth-child(4){{color:#fff;font-weight:700}}
</style></head><body>
<div class="src">U.S. Census Bureau, Vintage 2023 city and town population totals</div>
<div class="file">sub-est2023.csv &middot; place rows (SUMLEV 162) &middot; retrieved 2026-12-04</div>
<table><thead><tr>{''.join(f'<th>{h}</th>' for h in header)}</tr></thead><tbody>{body}</tbody></table>
</body></html>"""
(CAP / "census.html").write_text(census_html, encoding="utf-8")

# ---- v1 layout page (archive, pilot) ----
v1_img = (ROOT / "archive/v1/tasks/images/VTF-001_clear.png").as_uri()
v1_html = f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:1920px;height:1080px;background:#0b1224;color:#eef2fb;font-family:'Segoe UI',Arial;display:flex;flex-direction:column;align-items:center;justify-content:center}}
.lab{{font-size:34px;color:#ffd08a;font-weight:700;margin-bottom:24px}} img{{width:1100px;background:#fff;border-radius:12px}}
</style></head><body><div class="lab">v1 pilot layout: 2022 bar always on the left</div><img src="{v1_img}"></body></html>"""
(CAP / "v1.html").write_text(v1_html, encoding="utf-8")

# ---- terminal replay (real captured output) ----
(CAP / "terminal.html").write_text(bv.terminal_html(), encoding="utf-8")

# ---- pixel-check card (measured numbers) ----
pc = f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:1920px;height:1080px;background:#0b1224;color:#eef2fb;font-family:'Segoe UI',Arial;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:28px}}
.big{{font-size:150px;font-weight:750;color:#9ff0c2}} .t{{font-size:38px;max-width:1300px;text-align:center;line-height:1.35}}
</style></head><body><div class="big">{pixcheck['identical_geometry']} of {pixcheck['pairs']}</div>
<div class="t">clear and close versions have identical bar, label, axis and legend pixels. Only the bar colour differs.</div>
<div class="t" style="font-size:26px;color:#9fb3d9">Pixel check on the recorded chart images. Median pixels that differ: {pixcheck['median_pixels_differ']:,}.</div>
</body></html>"""
(CAP / "pixcheck.html").write_text(pc, encoding="utf-8")

# ---- capture ----
DASH = (ROOT / "results/dashboard/index.html").as_uri()
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    for name in ["census", "v1", "terminal", "pixcheck"]:
        page.goto((CAP / f"{name}.html").as_uri(), wait_until="load")
        page.wait_for_timeout(300)
        page.screenshot(path=str(CAP / f"{name}.png"))
    page.goto(DASH, wait_until="networkidle")
    targets = {"dash_findings": "section.findings", "dash_paired": "h2:has-text('Paired comparisons')",
               "dash_order": "h2:has-text('Accuracy by series order')", "dash_swap": "h2:has-text('Order-swap test')",
               "dash_leftbar": "h3:has-text('By year on the left bar')"}
    for name, sel in targets.items():
        loc = page.locator(sel).first
        loc.evaluate("el => el.scrollIntoView({block:'start'})")
        page.wait_for_timeout(400)
        page.screenshot(path=str(CAP / f"{name}.png"))
    browser.close()
print("captures:", sorted(p.name for p in CAP.glob("*.png")))
