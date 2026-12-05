"""v3 close captures from the real dashboard at 2x scale: card-1 accuracy by level, card-2 left-bar chart and table."""
import pathlib
from playwright.sync_api import sync_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "submission/build/v3/captures"
OUT.mkdir(parents=True, exist_ok=True)
DASH = (ROOT / "results/dashboard/index.html").as_uri()
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1400, "height": 1000}, device_scale_factor=2)
    pg.goto(DASH, wait_until="networkidle")
    for name, sel in {
        "agg": "h2:has-text('Aggregate results')",
        "leftbar_chart": "h3:has-text('Accuracy by year on the left bar')",
        "leftbar_table": "h3:text-is('By year on the left bar')",
    }.items():
        el = pg.locator(sel).first.locator("xpath=following::table[1]") if name == "leftbar_table" else pg.locator(sel).first.locator("xpath=..")
        el.evaluate("e => e.scrollIntoView({block:'start'})")
        pg.wait_for_timeout(300)
        el.screenshot(path=str(OUT / f"{name}.png"))
        print(name, el.bounding_box())
    b.close()
