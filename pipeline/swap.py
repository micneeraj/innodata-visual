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


def load_summary(summary_path=None):
    path = summary_path or (SWAP_DIR / "summary.json")
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _img_uri(path):
    import base64
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def _answers_html(runs):
    import html as h
    return "".join(
        f"<li><span class='run'>Run {x['run']}</span> <b>{h.escape(str(x['answer'] or x['status']))}</b></li>"
        for x in runs)


def florence_hero_html(s, anchor="VTF-005"):
    """Hero block: the same chart in both year orders at close colours, with the verified answer and all 3 runs."""
    import html as h
    expected = h.escape(s["expected"][anchor])
    sides = []
    for order, title, left in (("original", "Original order", "2023 on the left"),
                               ("swapped", "Swapped order", "2022 on the left")):
        img = config.TASK_DIR / "swap_images" / f"{anchor}_{order}_close.png"
        runs = s["anchor_VTF-005"][f"{order}|close"]
        sides.append(
            f"<figure class='anchor-card'><figcaption class='anchor-head'><span>{title}</span>"
            f"<em>{left} &middot; close colours</em></figcaption>"
            f"<img src='{_img_uri(img)}' alt='{anchor} {title}, close colours'>"
            f"<div class='anchor-answers'><div class='lbl'>Model answers, 3 runs</div>"
            f"<ul class='runs'>{_answers_html(runs)}</ul></div></figure>")
    return (
        "<div class='anchor'>"
        f"<div class='anchor-meta'><span class='lbl'>Anchor case {anchor} &middot; Florence</span>"
        f"<span class='verified'>Verified answer: <b>{expected}</b></span></div>"
        f"<div class='anchor-grid'>{''.join(sides)}</div></div>")


def key_findings_items(results, s):
    """Key-findings strip. Every figure comes from results.json and the swap summary."""
    lv = results["level_summary"]
    comp = results["comparisons"]["close"]
    cases = results["cases_total"]
    items = [
        (f"{cases} paired cases / {cases * 4} charts", "Main run, all answered"),
        (f"{lv['clear']['accuracy_pct']:.1f}% to {lv['close']['accuracy_pct']:.1f}%",
         "Clear to close accuracy"),
        (f"{comp['correct_to_incorrect']} of {comp['clear_correct']} flipped",
         f"Baseline-correct answers that became incorrect, McNemar p = {comp['mcnemar_exact_p']}"),
    ]
    if s:
        by = {(r["left"], r["level"]): r for r in s["by_left"]}
        a = by[("2022", "clear")]["correct"] + by[("2022", "close")]["correct"]
        n = by[("2022", "clear")]["scored"] + by[("2022", "close")]["scored"]
        c = by[("2023", "close")]
        agree = all(r["pairwise_agreement_pct"] == 100.0 for r in s["table"] if r["pairwise_agreement_pct"] is not None)
        items += [
            (f"{a}/{n}", "Swap test, 2022 on the left (clear and close)"),
            (f"{c['correct']}/{c['scored']}", "Swap test, 2023 on the left at close colours"),
            ("Agree 100%" if agree else "Agree varies", "Run-to-run agreement, every swap cell"),
        ]
    return "".join(f"<div class='finding'><div class='fv'>{h_(v)}</div><div class='fk'>{h_(k)}</div></div>"
                   for v, k in items)


def h_(text):
    import html as h
    return h.escape(str(text))


def section_html(summary_path=None):
    """HTML for the dashboard's order-swap section. Empty note if the test has not been summarised yet."""
    s = load_summary(summary_path)
    if s is None:
        return "<p class='note'>Order-swap test not run yet.</p>"

    def pct(v):
        return "n/a" if v is None else f"{v:.1f}%"

    rows = "".join(
        f"<tr><td>{'Original' if r['order'] == 'original' else 'Swapped'}</td>"
        f"<td>{'Clear' if r['level'] == 'clear' else 'Close'}</td><td>{r['scored']}</td>"
        f"<td>{r['correct']}</td><td>{pct(r['accuracy_pct'])}</td>"
        f"<td>{r['wrong']}</td><td>{r['wrong_matching_reversed']}</td>"
        f"<td>{pct(r['pairwise_agreement_pct'])}</td></tr>"
        for r in s["table"])
    left_rows = "".join(
        f"<tr><td>{r['left']}-left</td><td>{'Clear' if r['level'] == 'clear' else 'Close'}</td>"
        f"<td>{r['scored']}</td><td>{r['correct']}</td><td>{pct(r['accuracy_pct'])}</td>"
        f"<td>{r['wrong']}</td><td>{r['wrong_matching_reversed']}</td></tr>"
        for r in s.get("by_left", []))
    done = s["status_counts"].get("ok", 0)
    total = s["run"].get("total", done) if s.get("run") else done
    status = (f"{done} of {total} requests answered" if done == total
              else f"{done} of {total} requests answered (partial)")
    return (
        "<div class='section-head'><h2>Order-swap test</h2>"
        f"<p class='sub'>The same ten pilot charts in both year orders, at Clear and Close colours, three fresh "
        f"requests per image. {h_(status)}. Model {h_(s['model'])}, temperature {s['temperature']}. "
        f"Structure check: {h_(s['structure_check'])}.</p></div>"
        "<div class='swap-grid'>"
        "<div><h3>Accuracy by year on the left bar</h3><div class='chart-box'><canvas id='swapChart' aria-label='Swap test accuracy by left-bar year'></canvas></div></div>"
        "<div><h3>Original vs swapped order</h3><div class='table-wrap'><table><thead><tr><th>Order</th><th>Colour</th>"
        "<th>Scored</th><th>Correct</th><th>Accuracy</th><th>Wrong</th><th>Wrong = years reversed</th><th>Run agreement</th>"
        f"</tr></thead><tbody>{rows}</tbody></table></div></div></div>"
        "<h3>By year on the left bar</h3>"
        "<div class='table-wrap'><table><thead><tr><th>Left bar</th><th>Colour</th><th>Scored</th><th>Correct</th>"
        "<th>Accuracy</th><th>Wrong</th><th>Wrong = years reversed</th></tr></thead>"
        f"<tbody>{left_rows}</tbody></table></div>"
        "<h3>Anchor case VTF-005 (Florence), all runs</h3>"
        f"{florence_hero_html(s)}")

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
