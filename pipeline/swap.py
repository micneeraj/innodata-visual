"""Order-swap test: the same chart in both year orders, at two colour levels, three fresh runs each.

Separate from the main 60-case run. Own image folder, own response cache, own summary."""
import csv
import hashlib
import json
import random
from collections import Counter
from datetime import datetime, timezone

from . import config, census, render, report, vision

SWAP_DIR = config.RESULTS_DIR / "swap_test"
SWAP_IMAGE_DIR = config.TASK_DIR / "swap_images"
SWAP_RESPONSES = SWAP_DIR / "responses.jsonl"
SWAP_LEVELS = ["clear", "close"]
ORDERS = ["original", "swapped"]
RUNS = 3
DESIGN = "order-swap-test-v1"
SWAP_CASES = 10


def other_year(year):
    return "2023" if year == "2022" else "2022"


def swap_variants(manifest_cases):
    """Yield (case_id, order, case_dict) for the first 10 cases in both orders."""
    for case in manifest_cases[:SWAP_CASES]:
        for order, left in (("original", case["series_left"]),
                            ("swapped", other_year(case["series_left"]))):
            variant = dict(case)
            variant["series_left"] = left
            yield case["case_id"], order, variant


def render_swap_images(manifest, palette):
    """Render 2 orders x 2 levels for each pilot case. Returns {(case_id, order, level): relative path}."""
    paths = {}
    SWAP_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    for cid, order, variant in swap_variants(manifest["cases_list"]):
        for level in SWAP_LEVELS:
            out = SWAP_IMAGE_DIR / f"{cid}_{order}_{level}.png"
            render.render_case(variant, palette[level]["2023"], out)
            paths[(cid, order, level)] = out
    return paths


def structure_check(paths, palette):
    """For each case and level, the two orders may differ only at bar pixels, in colour that belongs to a palette
    colour or a blend with the background. Returns a list of failures (empty means pass)."""
    import numpy as np
    from PIL import Image
    from tests.test_pipeline import _segment_fit, _rgb  # shared helper, same rule as the main invariance test

    failures = []
    cids = sorted({k[0] for k in paths})
    for cid in cids:
        for level in SWAP_LEVELS:
            a = np.asarray(Image.open(paths[(cid, "original", level)]).convert("RGB"), dtype=float)
            b = np.asarray(Image.open(paths[(cid, "swapped", level)]).convert("RGB"), dtype=float)
            if a.shape != b.shape:
                failures.append(f"{cid} {level}: size differs")
                continue
            diff = np.any(a != b, axis=2)
            if not diff.any():
                failures.append(f"{cid} {level}: orders render identically")
                continue
            bases = [_rgb(config.BACKGROUND), _rgb(config.GRID_COLOUR), _rgb(config.SERIES_2022)]
            targets = [_rgb(config.SERIES_2022), _rgb(palette[level]["2023"])]
            if not _segment_fit(a[diff], bases, targets).all() or not _segment_fit(b[diff], bases, targets).all():
                failures.append(f"{cid} {level}: non-bar pixel differs")
    return failures


def _key(cid, order, level, run, prompt_hash):
    return (cid, order, level, run, prompt_hash)


def swap_prompt_hash():
    return f"{vision.prompt_hash()}:{DESIGN}"


def load_swap_responses():
    latest = {}
    if not SWAP_RESPONSES.exists():
        return latest
    with open(SWAP_RESPONSES, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                latest[_key(r["case_id"], r["order"], r["level"], r["run"], r["prompt_hash"])] = r
    return latest


def request_plan(cases_by_id):
    """All (case, order, level, run) jobs in a fixed shuffled order."""
    jobs = []
    for cid, order, variant in swap_variants(cases_by_id):
        for level in SWAP_LEVELS:
            for run in range(1, RUNS + 1):
                jobs.append((cid, order, level, run, variant))
    random.Random(config.SEED).shuffle(jobs)
    return jobs


def run_live(manifest, paths):
    """One request at a time. Stops at the first api_error (quota or other failure after retries)."""
    key_name, api_key, key_source = vision.load_api_key()
    if not key_name.startswith("GEMINI"):
        raise RuntimeError(f"Found {key_name}; this test is wired for Gemini only.")
    SWAP_DIR.mkdir(parents=True, exist_ok=True)
    done = load_swap_responses()
    ph = swap_prompt_hash()
    jobs = request_plan(manifest["cases_list"])
    todo = [j for j in jobs if done.get(_key(j[0], j[1], j[2], j[3], ph), {}).get("status") not in
            ("ok", "refusal", "unparseable")]
    print(f"Key from {key_name} ({key_source}). Requests to send: {len(todo)} of {len(jobs)}.", flush=True)
    stopped_at = None
    with open(SWAP_RESPONSES, "a", encoding="utf-8") as f:
        for n, (cid, order, level, run, variant) in enumerate(todo, 1):
            image = paths[(cid, order, level)]
            result = vision.ask_model(image, variant["question"], api_key)
            rec = vision.new_record(variant, level, result)
            rec.update({
                "case_id": cid, "order": order, "run": run, "design": DESIGN,
                "prompt_hash": ph, "image": str(image.relative_to(config.ROOT)).replace("\\", "/"),
                "image_sha256": census.sha256_file(image), "series_left": variant["series_left"],
                "request_order": n,
            })
            f.write(json.dumps(rec) + "\n")
            f.flush()
            print(f"[{n}/{len(todo)}] {cid} {order:<8} {level:<6} run{run} -> {rec['status']:<11} "
                  f"{rec.get('answer')!r}", flush=True)
            if rec["status"] == "api_error":
                stopped_at = n
                break
    remaining = len(jobs) - sum(1 for j in jobs if load_swap_responses().get(
        _key(j[0], j[1], j[2], j[3], ph), {}).get("status") in ("ok", "refusal", "unparseable"))
    return {"stopped_at_request": stopped_at, "requests_remaining": remaining, "total": len(jobs)}


def summarise(manifest, responses):
    ph = swap_prompt_hash()
    cases = {c["case_id"]: c for c in manifest["cases_list"][:SWAP_CASES]}
    cells = {}
    for cid, case in cases.items():
        for order in ORDERS:
            for level in SWAP_LEVELS:
                recs = [responses.get(_key(cid, order, level, r, ph)) for r in range(1, RUNS + 1)]
                cells.setdefault((order, level), []).append((cid, case, recs))

    table = []
    for order in ORDERS:
        for level in SWAP_LEVELS:
            scored = correct = wrong = wrong_rev = errors = not_run = 0
            agree_pairs = total_pairs = all_agree = 0
            for cid, case, recs in cells[(order, level)]:
                answers = []
                for r in recs:
                    if r is None:
                        not_run += 1
                        answers.append(None)
                        continue
                    if r["status"] == "api_error":
                        errors += 1
                        answers.append(None)
                        continue
                    scored += 1
                    ok = r["status"] == "ok" and vision.normalise_name(r.get("answer") or "") == \
                        vision.normalise_name(case["expected_answer"])
                    if ok:
                        correct += 1
                    else:
                        wrong += 1
                        if r["status"] == "ok" and vision.normalise_name(r.get("answer") or "") == \
                                vision.normalise_name(report.reversed_answer(case)):
                            wrong_rev += 1
                    answers.append((r.get("answer") or "").strip().lower() if r["status"] == "ok" else r["status"])
                valid = [a for a in answers if a is not None]
                for i in range(len(valid)):
                    for j in range(i + 1, len(valid)):
                        total_pairs += 1
                        agree_pairs += valid[i] == valid[j]
                if len(valid) == RUNS and len(set(valid)) == 1:
                    all_agree += 1
            table.append({
                "order": order, "level": level, "requests": len(cells[(order, level)]) * RUNS,
                "scored": scored, "correct": correct,
                "accuracy_pct": round(100 * correct / scored, 2) if scored else None,
                "wrong": wrong, "wrong_matching_reversed": wrong_rev, "api_errors": errors, "not_run": not_run,
                "pairwise_agreement_pct": round(100 * agree_pairs / total_pairs, 2) if total_pairs else None,
                "cases_all_runs_agree": all_agree, "cases": len(cells[(order, level)]),
            })

    anchor = {}
    for order in ORDERS:
        for level in SWAP_LEVELS:
            rec_list = [responses.get(_key("VTF-005", order, level, r, ph)) for r in range(1, RUNS + 1)]
            anchor[f"{order}|{level}"] = [
                {"run": r, "answer": (x or {}).get("answer"), "status": (x or {}).get("status", "not_run")}
                for r, x in enumerate(rec_list, 1)]
    return {"generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "design": DESIGN, "model": config.MODEL_ID, "temperature": config.TEMPERATURE,
            "cases": SWAP_CASES, "runs_per_image": RUNS, "table": table, "anchor_VTF-005": anchor,
            "expected": {cid: c["expected_answer"] for cid, c in cases.items()},
            "status_counts": dict(Counter(r["status"] for r in responses.values() if r.get("prompt_hash") == ph))}


def write_summary(summary):
    SWAP_DIR.mkdir(parents=True, exist_ok=True)
    (SWAP_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def section_html(summary_path=None):
    """HTML for the dashboard's order-swap section. Empty note if the test has not been summarised yet."""
    import base64
    import html as h
    path = summary_path or (SWAP_DIR / "summary.json")
    if not path.exists():
        return "<p class='note'>Order-swap test not run yet.</p>"
    s = json.loads(path.read_text(encoding="utf-8"))
    def pct(v):
        return "n/a" if v is None else f"{v:.1f}%"

    rows = "".join(
        f"<tr><td>{'Original order' if r['order'] == 'original' else 'Swapped order'}</td>"
        f"<td>{'Clear' if r['level'] == 'clear' else 'Close'}</td><td>{r['requests']}</td>"
        f"<td>{r['correct']} / {r['scored']}</td><td>{pct(r['accuracy_pct'])}</td>"
        f"<td>{r['wrong']}</td><td>{r['wrong_matching_reversed']}</td>"
        f"<td>{pct(r['pairwise_agreement_pct'])}</td>"
        f"<td>{r['cases_all_runs_agree']} / {r['cases']}</td></tr>"
        for r in s["table"])
    left_rows = "".join(
        f"<tr><td>{r['left']}-left</td><td>{'Clear' if r['level'] == 'clear' else 'Close'}</td>"
        f"<td>{r['correct']} / {r['scored']}</td><td>{pct(r['accuracy_pct'])}</td>"
        f"<td>{r['wrong']}</td><td>{r['wrong_matching_reversed']}</td></tr>"
        for r in s.get("by_left", []))
    expected = s["expected"]
    anchor = "VTF-005"
    cards = []
    for order, label in (("original", "Original order"), ("swapped", "Swapped order")):
        for level, lname in (("clear", "Clear"), ("close", "Close")):
            img = config.ROOT / "tasks" / "swap_images" / f"{anchor}_{order}_{level}.png"
            b64 = base64.b64encode(img.read_bytes()).decode()
            runs = s["anchor_VTF-005"][f"{order}|{level}"]
            run_list = "".join(f"<li>run {x['run']}: <b>{h.escape(str(x['answer'] or x['status']))}</b></li>" for x in runs)
            cards.append(
                f"<figure class='hero-card'><div class='hero-tag'>{label} &middot; {lname}</div>"
                f"<img src='data:image/png;base64,{b64}' alt='{anchor} {label} {lname}'>"
                f"<figcaption><div><span class='lbl'>Verified answer</span>{h.escape(expected[anchor])}</div>"
                f"<div><span class='lbl'>Model answers</span><ul class='plain'>{run_list}</ul></div></figcaption></figure>")
    return (
        "<h2>Order-swap test</h2>"
        f"<p class='sub'>The same charts in both year orders, at Clear and Close colours, three fresh requests each "
        f"(model {h.escape(s['model'])}, temperature {s['temperature']}). Structure check: {h.escape(str(s['structure_check']))}.</p>"
        f"<div class='table-wrap'><table><thead><tr><th>Order</th><th>Colour</th><th>Requests</th><th>Correct</th>"
        f"<th>Accuracy</th><th>Wrong</th><th>Wrong = years reversed</th><th>Run-to-run agreement</th><th>Cases where all 3 runs agree</th>"
        f"</tr></thead><tbody>{rows}</tbody></table></div>"
        f"<h3>By year on the left bar</h3>"
        f"<div class='table-wrap'><table><thead><tr><th>Left bar</th><th>Colour</th><th>Correct</th>"
        f"<th>Accuracy</th><th>Wrong</th><th>Wrong = years reversed</th></tr></thead><tbody>{left_rows}</tbody></table></div>"
        f"<p class='sub'>Anchor case {anchor} (Florence). Its original order is 2023 on the left.</p>"
        f"<div class='hero-cards'>{''.join(cards)}</div>")



def left_summary(manifest, responses):
    """Accuracy grouped by which year is on the left bar, at each colour level (answered runs only)."""
    ph = swap_prompt_hash()
    cases = {c["case_id"]: c for c in manifest["cases_list"][:SWAP_CASES]}
    cells = {}
    for rec in responses.values():
        if rec.get("prompt_hash") != ph or rec.get("status") != "ok":
            continue
        case = cases[rec["case_id"]]
        ans = vision.normalise_name(rec.get("answer") or "")
        ok = ans == vision.normalise_name(case["expected_answer"])
        rev = ans == vision.normalise_name(report.reversed_answer(case))
        cells.setdefault((rec["series_left"], rec["level"]), []).append((ok, rev))
    out = []
    for left in ("2022", "2023"):
        for level in SWAP_LEVELS:
            res = cells.get((left, level), [])
            correct = sum(1 for ok, _ in res if ok)
            out.append({"left": left, "level": level, "scored": len(res), "correct": correct,
                        "accuracy_pct": round(100 * correct / len(res), 2) if res else None,
                        "wrong": len(res) - correct,
                        "wrong_matching_reversed": sum(1 for ok, rev in res if not ok and rev)})
    return out
