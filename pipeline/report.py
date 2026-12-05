"""Grading tables, paired statistics, review sheet, results files and the dashboard."""
import base64
import csv
import html
import json
import math
from collections import Counter
from datetime import datetime, timezone

from . import config, vision
from .colour import delta_e_hex
from .dashboard_template import DASHBOARD_TEMPLATE

COMPARISONS = [(lvl, f"{config.LEVEL_LABEL[lvl]} vs Clear") for lvl in config.LEVELS[1:]]


def latest_responses(path):
    """Read responses.jsonl; the last line for each (case, level, prompt hash) wins."""
    latest = {}
    if not path.exists():
        return latest
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                latest[(rec["case_id"], rec["level"], rec["prompt_hash"])] = rec
    return latest


def grade_all(cases, responses):
    """Return {(case_id, level): row}. Missing responses are 'not_run'."""
    ph = vision.prompt_hash()
    rows = {}
    for case in cases:
        for level in config.LEVELS:
            rec = responses.get((case["case_id"], level, ph))
            if rec is None:
                status, answer, raw, finish, attempts, http = "not_run", None, "", None, 0, None
            else:
                status = rec["status"]
                answer = rec.get("answer")
                raw = rec.get("raw_text", "")
                finish = rec.get("finish_reason")
                attempts = rec.get("attempts", 0)
                http = rec.get("http_status")
            g = vision.grade(case["expected_answer"], status, answer)
            rev = reversed_answer(case)
            reversed_match = bool(g["scored"] and not g["correct"] and answer is not None
                                  and vision.normalise_name(answer) == vision.normalise_name(rev))
            rows[(case["case_id"], level)] = {
                "series_left": case["series_left"], "reversed_answer": rev,
                "reversed_match": reversed_match,
                "case_id": case["case_id"], "level": level, "status": status,
                "raw_answer": answer if answer is not None else "",
                "raw_text": raw, "finish_reason": finish or "", "attempts": attempts,
                "http_status": http if http is not None else "",
                "scored": g["scored"], "correct": g["correct"], "reason": g["reason"],
                "expected": case["expected_answer"],
            }
    return rows


def mcnemar_exact_p(b, c):
    """Two-sided exact McNemar test on discordant counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def comparison(cases, grades, variant):
    matched, excluded = [], Counter()
    for case in cases:
        cid = case["case_id"]
        clear, var = grades[(cid, "clear")], grades[(cid, variant)]
        if clear["scored"] and var["scored"]:
            matched.append(cid)
        else:
            for lvl, g in (("clear", clear), (variant, var)):
                if not g["scored"]:
                    excluded[f"{lvl}: {g['reason']}"] += 1
    n = len(matched)
    base_c = sum(grades[(c, "clear")]["correct"] for c in matched)
    var_c = sum(grades[(c, variant)]["correct"] for c in matched)
    c2i = sum(1 for c in matched if grades[(c, "clear")]["correct"] and not grades[(c, variant)]["correct"])
    i2c = sum(1 for c in matched if not grades[(c, "clear")]["correct"] and grades[(c, variant)]["correct"])
    both_c = sum(1 for c in matched if grades[(c, "clear")]["correct"] and grades[(c, variant)]["correct"])
    both_w = n - base_c - i2c
    clear_acc = base_c / n if n else None
    var_acc = var_c / n if n else None
    net_pp = (var_acc - clear_acc) * 100 if n else None
    return {
        "matched_n": n,
        "exclusions": dict(excluded),
        "clear_correct": base_c,
        "variant_correct": var_c,
        "clear_accuracy_pct": round(clear_acc * 100, 2) if n else None,
        "variant_accuracy_pct": round(var_acc * 100, 2) if n else None,
        "net_change_pp": round(net_pp, 2) if n else None,
        "correct_to_incorrect": c2i,
        "incorrect_to_correct": i2c,
        "both_correct": both_c,
        "both_incorrect": both_w,
        "correct_to_incorrect_rate_pct": round(100 * c2i / base_c, 2) if base_c else None,
        "mcnemar_exact_p": round(mcnemar_exact_p(c2i, i2c), 4),
        "reconciles": (n == 0) or abs(net_pp - (i2c - c2i) / n * 100) < 1e-9,
    }


VERIFIED_VALUES = {"verified", "pass", "yes"}


def read_manual_marks(path):
    """Existing manual_check and manual_notes per case, so a rebuild never resets human verification."""
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["case_id"]: (r.get("manual_check", "pending") or "pending", r.get("manual_notes", ""))
                for r in csv.DictReader(f)}


def manual_verification(cases, pilot_ids, marks):
    pilot = [c["case_id"] for c in cases if c["case_id"] in pilot_ids]
    verified = sum(1 for cid in pilot if marks.get(cid, ("pending", ""))[0].strip().lower() in VERIFIED_VALUES)
    return {"pilot_cases": len(pilot), "verified": verified, "pending": len(pilot) - verified}


def reversed_answer(case):
    """Answer if the two years were swapped. Swapping 2022 and 2023 negates every change, so the largest
    decline after the swap is the city with the most positive original change (2023 minus 2022). If no
    city grew, this is still the least-negative change, because the swap is what defines the answer."""
    return max(((c["change"], c["name"]) for c in case["cities"]))[1]


def order_breakdown(cases, grades):
    """Accuracy and wrong-answer counts by colour level and left-bar series order."""
    out = {}
    for lvl in config.LEVELS:
        out[lvl] = {}
        for order in config.SERIES_ORDERS:
            rows = [grades[(c["case_id"], lvl)] for c in cases if c["series_left"] == order]
            sc = [r for r in rows if r["scored"]]
            correct = sum(1 for r in sc if r["correct"])
            wrong = [r for r in sc if not r["correct"]]
            out[lvl][order] = {
                "cases": len(rows), "scored": len(sc), "correct": correct,
                "accuracy_pct": round(100 * correct / len(sc), 2) if sc else None,
                "wrong": len(wrong),
                "wrong_matching_reversed": sum(1 for r in wrong if r["reversed_match"]),
            }
    return out


def headline_sentence(results):
    """Clearly distinguishable colours (close) with 2023 on the left."""
    b = results["order_breakdown"]["close"]["2023"]
    return (f"with clearly distinguishable colours (close, Delta E {results['palette']['close']['measured_delta_e']:.1f}) "
            f"and 2023 on the left, the model was right in {b['correct']} of {b['scored']} complete cases.")


def level_summary(cases, grades):
    out = {}
    for level in config.LEVELS:
        rows = [grades[(c["case_id"], level)] for c in cases]
        scored = [r for r in rows if r["scored"]]
        out[level] = {
            "scored": len(scored),
            "correct": sum(1 for r in scored if r["correct"]),
            "accuracy_pct": round(100 * sum(1 for r in scored if r["correct"]) / len(scored), 2) if scored else None,
            "status_counts": dict(Counter(r["status"] for r in rows)),
        }
    return out


def write_grades_csv(grades, path):
    cols = ["case_id", "level", "series_left", "status", "raw_answer", "expected", "scored",
            "correct", "reason", "reversed_answer", "reversed_match", "finish_reason", "attempts",
            "http_status", "raw_text"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for key in sorted(grades):
            w.writerow({k: grades[key][k] for k in cols})


def build_results(cases, grades, palette, dataset, run_info):
    comps = {variant: comparison(cases, grades, variant) for variant, _ in COMPARISONS}
    complete = [c for c in cases if all(grades[(c["case_id"], l)]["status"] not in ("not_run", "api_error")
                                        for l in config.LEVELS)]
    levels = level_summary(cases, grades)
    for c in comps.values():
        assert c["reconciles"], "transition counts do not reconcile with net change"
    marks = read_manual_marks(config.RESULTS_DIR / "review_sheet.csv")
    pilot_ids = {c["case_id"] for c in cases[:config.PILOT_CASES]}
    return {
        "manual_verification": manual_verification(cases, pilot_ids, marks),
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "run": run_info,
        "dataset": dataset,
        "palette": palette,
        "cases_total": len(cases),
        "level_summary": levels,
        "comparisons": comps,
        "order_breakdown": order_breakdown(complete, grades),
        "complete_cases": len(complete),
        "run_is_partial": len(complete) < len(cases),
    }


def write_results(results, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, indent=2), encoding="utf-8")


def write_results_md(results, path):
    mv = results["manual_verification"]
    lines = ["# Results", "",
             f"**Manual verification (pilot):** {mv['verified']} of {mv['pilot_cases']} cases verified; "
             f"{mv['pending']} pending.", ""]
    if results["run_is_partial"]:
        lines += [f"**PARTIAL RUN:** {results['complete_cases']} of {results['cases_total']} cases have a final "
                  "answer at every level. All figures below cover only the answers recorded so far.", ""]
    lines += [f"Cases: {results['cases_total']}  |  Model: `{results['run']['model']}`  |  "
              f"Temperature: {results['run']['temperature']}", ""]
    lines += ["## Per level", "", "| Level | Delta E (CIEDE2000) | Scored | Correct | Accuracy |",
              "|---|---|---|---|---|"]
    for lvl in config.LEVELS:
        s = results["level_summary"][lvl]
        de = f"{results['palette'][lvl]['measured_delta_e']:.2f}" + (" (baseline)" if lvl == "clear" else "")
        acc = f"{s['accuracy_pct']:.1f}%" if s["accuracy_pct"] is not None else "n/a"
        lines.append(f"| {config.LEVEL_LABEL[lvl]} | {de} | {s['scored']} | {s['correct']} | {acc} |")
    lines += ["", "## Paired comparisons (same matched cases)", "",
              "| Comparison | Matched n | Clear acc | Variant acc | Net change (pp) | Correct to incorrect | "
              "Incorrect to correct | C-to-I rate | McNemar p |", "|---|---|---|---|---|---|---|---|---|"]
    for variant, label in COMPARISONS:
        c = results["comparisons"][variant]
        rate = f"{c['correct_to_incorrect_rate_pct']:.1f}%" if c["correct_to_incorrect_rate_pct"] is not None else "n/a"
        if c["matched_n"] == 0:
            lines.append(f"| {label} | 0 | n/a | n/a | n/a | {c['correct_to_incorrect']} | "
                         f"{c['incorrect_to_correct']} | n/a | n/a |")
            continue
        lines.append(f"| {label} | {c['matched_n']} | {c['clear_accuracy_pct']}% | {c['variant_accuracy_pct']}% | "
                     f"{c['net_change_pp']:+.2f} | {c['correct_to_incorrect']} | {c['incorrect_to_correct']} | "
                     f"{rate} | {c['mcnemar_exact_p']} |")
    partial_note = (f" PARTIAL RUN: breakdown uses {results['complete_cases']} of {results['cases_total']} "
                    "cases with a final answer at every level.") if results["run_is_partial"] else ""
    lines += ["", "## Reading the tests", "",
              "- **Accuracy tests (Clear, Close):** colours are humanly distinguishable (Close Delta E 11.9).",
              "- **Position-bias tests (Very close, Extreme):** Delta E 4.0 and 2.1 are not humanly distinguishable, so the "
              "question is not answerable from the image. The model defaults to 'left bar = 2022'.", "",
              f"**Headline:** {headline_sentence(results)}", ""]
    lines += ["", "## By series order (left bar)" + (" (partial)" if results["run_is_partial"] else ""), "", partial_note.strip(), "",
              "| Level | Left bar | Scored | Correct | Accuracy | Wrong | Wrong = years-reversed answer |",
              "|---|---|---|---|---|---|---|"]
    for lvl in config.LEVELS:
        for order in config.SERIES_ORDERS:
            b = results["order_breakdown"][lvl][order]
            acc = f"{b['accuracy_pct']:.1f}%" if b["accuracy_pct"] is not None else "n/a"
            lines.append(f"| {config.LEVEL_LABEL[lvl]} | {order} | {b['scored']} | {b['correct']} | {acc} | "
                         f"{b['wrong']} | {b['wrong_matching_reversed']} |")
    lines += ["", "Exclusions per comparison:", ""]
    for variant, label in COMPARISONS:
        ex = results["comparisons"][variant]["exclusions"]
        lines.append(f"- {label}: {ex if ex else 'none'}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_review_sheet(cases, grades, palette, pilot_ids, csv_path, html_path):
    """Review sheet for manual checks. Every manual_check starts as 'pending'."""
    levels = config.LEVELS
    cols = (["case_id", "pilot", "question", "expected_answer", "series_left_bar", "cities_2022", "cities_2023"]
            + [f"{l}_image" for l in levels]
            + [f"delta_e_{l}" for l in levels]
            + [f"{l}_{f}" for l in levels for f in ("raw_answer", "status", "grade")]
            + ["manual_check", "manual_notes"])
    rel = lambda level, cid: f"../tasks/images/{cid}_{level}.png"  # noqa: E731
    marks = read_manual_marks(csv_path)
    grade_txt = lambda r: ("correct" if r["correct"] else "incorrect") if r["scored"] else f"unscored ({r['reason']})"  # noqa: E731
    rows = []
    for case in cases:
        cid = case["case_id"]
        g = {lvl: grades[(cid, lvl)] for lvl in levels}
        mark, notes = marks.get(cid, ("pending", ""))
        row = {
            "case_id": cid, "pilot": "yes" if cid in pilot_ids else "no",
            "question": case["question"], "expected_answer": case["expected_answer"],
            "series_left_bar": case["series_left"],
            "cities_2022": "; ".join(f"{c['name']}={c['p2022']}" for c in case["cities"]),
            "cities_2023": "; ".join(f"{c['name']}={c['p2023']}" for c in case["cities"]),
            "manual_check": mark, "manual_notes": notes,
        }
        for lvl in levels:
            row[f"{lvl}_image"] = rel(lvl, cid)
            row[f"delta_e_{lvl}"] = f"{palette[lvl]['measured_delta_e']:.2f}"
            row[f"{lvl}_raw_answer"] = g[lvl]["raw_answer"]
            row[f"{lvl}_status"] = g[lvl]["status"]
            row[f"{lvl}_grade"] = grade_txt(g[lvl])
        rows.append(row)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    esc = lambda s: html.escape(str(s))  # noqa: E731
    body = []
    for row in rows:
        imgs = "".join(
            f'<figure><img src="{esc(row[l + "_image"])}" alt="{l}"><figcaption>{config.LEVEL_LABEL[l]}</figcaption></figure>'
            for l in levels)
        head_cells = "".join(f"<th>{config.LEVEL_LABEL[l]} (&Delta;E {esc(row['delta_e_' + l])})</th>" for l in levels)
        raw_cells = "".join(f"<td>{esc(row[l + '_raw_answer'])}</td>" for l in levels)
        grade_cells = "".join(f"<td>{esc(row[l + '_grade'])}</td>" for l in levels)
        body.append(
            f'<section class="case"><header><h2>{esc(row["case_id"])}</h2>'
            f'<span class="pill">{"pilot" if row["pilot"] == "yes" else "scaled"}</span>'
            f'<span class="pill">left bar = {esc(row["series_left_bar"])}</span>'
            f'<span class="pill{" verified" if row["manual_check"] == "verified" else " pending"}">'
            f'manual check: {esc(row["manual_check"])}</span></header>'
            f'<p class="q">{esc(row["question"])}</p>'
            f'<p><b>Expected (from source values):</b> {esc(row["expected_answer"])}</p>'
            f'<p class="small"><b>2022:</b> {esc(row["cities_2022"])}<br><b>2023:</b> {esc(row["cities_2023"])}</p>'
            f'<div class="imgs">{imgs}</div>'
            f'<table><tr><th></th>{head_cells}</tr>'
            f'<tr><th>Raw answer</th>{raw_cells}</tr>'
            f'<tr><th>Grade</th>{grade_cells}</tr></table></section>')
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Legend Blindness · Manual review sheet</title>
<style>
:root{{--bg:#f5f6fa;--panel:#fff;--ink:#121826;--muted:#5b6578;--line:#e4e8f0;--brand:#16397a;--ok:#17683f;--ok-bg:#e3f4eb;--warn:#8a5a00;--warn-bg:#fff3dc}}
@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{--bg:#0a0f1d;--panel:#131b2e;--ink:#e8edf7;--muted:#97a3b8;--line:#243050;--brand:#9dbfff;--ok:#6fe0a6;--ok-bg:#133227;--warn:#ffc978;--warn-bg:#3a2e14}}}}
*{{box-sizing:border-box}}
body{{font-family:"Segoe UI Variable","Segoe UI",system-ui,Arial,sans-serif;margin:0;padding:0;background:var(--bg);color:var(--ink);line-height:1.55}}
.top{{background:linear-gradient(135deg,#0d2456,#1c4a93);color:#fff;padding:36px 0 56px}}
.wrap{{max-width:1100px;margin:0 auto;padding:0 20px}}
.top .eyebrow{{letter-spacing:.14em;text-transform:uppercase;font-size:11.5px;opacity:.75;margin:0 0 10px;font-weight:600}}
.top h1{{margin:0 0 8px;font-size:32px;letter-spacing:-.01em}} .top .lead{{margin:0;opacity:.88;max-width:760px}}
main{{margin-top:-30px;padding-bottom:40px}}
.case{{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:24px;margin:0 0 18px;box-shadow:0 1px 2px rgba(16,24,40,.05),0 8px 24px rgba(16,24,40,.06)}}
.case header{{display:flex;gap:8px;align-items:center;flex-wrap:wrap}} .case h2{{margin:0 8px 0 0;font-size:20px}}
.pill{{font-size:12px;background:#e8eefc;color:var(--brand);padding:3px 11px;border-radius:999px;font-weight:600}}
.pill.pending{{background:var(--warn-bg);color:var(--warn)}}
.pill.verified{{background:var(--ok-bg);color:var(--ok)}}
.q{{font-weight:650;margin:14px 0 6px}} .small{{font-size:13px;color:var(--muted)}}
.imgs{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin:14px 0}}
.imgs figure{{margin:0;background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden}}
.imgs img{{width:100%;display:block;background:#fff}} figcaption{{font-size:12.5px;color:var(--muted);text-align:center;padding:8px}}
table{{border-collapse:collapse;width:100%;font-size:14px;margin-top:8px}} th,td{{border-top:1px solid var(--line);padding:9px 8px;text-align:left;font-variant-numeric:tabular-nums}}
tr:first-child th{{border-top:none;font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}}
.table-wrap{{overflow-x:auto}}
</style></head><body>
<header class="top"><div class="wrap">
<p class="eyebrow">Visual Task Factory &middot; Manual review</p>
<h1>Legend Blindness &middot; Manual review sheet</h1>
<p class="lead">Source values, expected answers, all colour versions, raw model answers and grader decisions. Each case shows its current manual check mark.</p>
</div></header>
<main class="wrap">
{''.join(body)}
</main>
<footer class="small wrap" style="text-align:center;padding:20px 0 40px">Built by Neeraj Kumar</footer>
</body></html>"""
    html_path.write_text(page, encoding="utf-8")


def _b64_png(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def pick_hero(cases, grades):
    """Rule chosen before results were inspected: the first case in run order where all three levels were scored."""
    for case in cases:
        if all(grades[(case["case_id"], lvl)]["scored"] for lvl in config.LEVELS):
            return case
    return None


def build_dashboard(cases, grades, results, validation, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    hero = pick_hero(cases, grades)
    hero_block = ""
    if hero:
        cards = []
        for lvl in config.LEVELS:
            g = grades[(hero["case_id"], lvl)]
            img = config.IMAGE_DIR / f"{hero['case_id']}_{lvl}.png"
            de = (f"&Delta;E {results['palette'][lvl]['measured_delta_e']:.1f}"
                  + (" (baseline)" if lvl == "clear" else ""))
            badge = ("ok", "Correct") if g["correct"] else ("bad", "Incorrect" if g["scored"] else "Unscored")
            cards.append(
                f'<figure class="hero-card"><div class="hero-tag">{config.LEVEL_LABEL[lvl]} <span>{de}</span></div>'
                f'<img src="{_b64_png(img)}" alt="{html.escape(config.LEVEL_LABEL[lvl])} colour version of the chart">'
                f'<figcaption><div><span class="lbl">Verified answer</span>{html.escape(hero["expected_answer"])}</div>'
                f'<div><span class="lbl">Model answer</span>{html.escape(g["raw_answer"] or "(none)")}</div>'
                f'<span class="badge {badge[0]}">{badge[1]}</span></figcaption></figure>')
        hero_block = "".join(cards)
    hero_id = hero["case_id"] if hero else "n/a"

    comp = results["comparisons"]
    lv = results["level_summary"]
    ds = results["dataset"]
    palette = results["palette"]

    def stat(v, suffix=""):
        return "n/a" if v is None else f"{v:.1f}{suffix}"

    def pp(v):
        return "n/a" if v is None else f"{v:+.1f} pp"

    def de_cell(level):
        suffix = " (baseline)" if level == "clear" else ""
        return f"{palette[level]['measured_delta_e']:.2f}{suffix}"

    agg_rows = "".join(
        f"<tr><td>{config.LEVEL_LABEL[l]}</td><td>{de_cell(l)}</td>"
        f"<td>{stat(lv[l]['accuracy_pct'], '%')}</td><td>{lv[l]['scored']}</td></tr>"
        for l in config.LEVELS)
    kpis = "".join(
        f'<div class="kpi"><div class="v">{stat(lv[l]["accuracy_pct"], "%")}</div>'
        f'<div class="k">{config.LEVEL_LABEL[l]} accuracy</div></div>' for l in config.LEVELS)
    kpis += "".join(
        f'<div class="kpi"><div class="v">{pp(comp[v]["net_change_pp"])}</div>'
        f'<div class="k">Net change, {config.LEVEL_LABEL[v].lower()} vs clear</div></div>'
        for v, _ in COMPARISONS)
    de_note = ", ".join(f"{config.LEVEL_LABEL[l].lower()} {palette[l]['measured_delta_e']:.1f}"
                        for l in config.LEVELS[1:])
    pair_rows = "".join(
        f"<tr><td>{label}</td><td>{c['matched_n']}</td><td>{stat(c['clear_accuracy_pct'], '%')}</td>"
        f"<td>{stat(c['variant_accuracy_pct'], '%')}</td><td>{pp(c['net_change_pp'])}</td>"
        f"<td>{c['correct_to_incorrect']}</td><td>{c['incorrect_to_correct']}</td>"
        f"<td>{stat(c['correct_to_incorrect_rate_pct'], '%')}</td><td>{c['mcnemar_exact_p']}</td></tr>"
        for variant, label in COMPARISONS for c in [comp[variant]])
    ex_items = "".join(
        f"<li><b>{label}:</b> {html.escape(json.dumps(comp[variant]['exclusions']) if comp[variant]['exclusions'] else 'none')}</li>"
        for variant, label in COMPARISONS)
    checks = validation or {}
    check_rows = "".join(
        f"<li><span class='badge {'ok' if ok else 'bad'}'>{'PASS' if ok else 'FAIL'}</span> {html.escape(name)}</li>"
        for name, ok in checks.get("checks", []))
    from . import swap as _swap
    sw = _swap.load_summary()
    swap_chart = {"labels": [], "acc": []}
    if sw:
        for r in sw["by_left"]:
            swap_chart["labels"].append(f"{r['left']} left, {'clear' if r['level'] == 'clear' else 'close'}")
            swap_chart["acc"].append(r["accuracy_pct"] or 0)
    chart_data = json.dumps({
        "swap": swap_chart,
        "levels": [config.LEVEL_LABEL[l] for l in config.LEVELS],
        "acc": [lv[l]["accuracy_pct"] or 0 for l in config.LEVELS],
        "c2i": [None] + [comp[v]["correct_to_incorrect"] for v, _ in COMPARISONS],
        "i2c": [None] + [comp[v]["incorrect_to_correct"] for v, _ in COMPARISONS],
        "pairs": [label for _, label in COMPARISONS],
    })
    ob = results["order_breakdown"]
    partial_banner = (f'<p class="note"><b>PARTIAL RUN:</b> this breakdown uses {results["complete_cases"]} of '
                      f'{results["cases_total"]} cases with a final answer at every level.</p>') if results["run_is_partial"] else ""
    test_kind = {"clear": "Accuracy", "close": "Accuracy", "very_close": "Position bias", "extreme": "Position bias"}
    order_rows = "".join(
        f"<tr><td>{config.LEVEL_LABEL[l]}</td><td>{test_kind[l]}</td><td>{order}</td><td>{ob[l][order]['scored']}</td>"
        f"<td>{ob[l][order]['correct']}</td><td>{stat(ob[l][order]['accuracy_pct'], '%')}</td>"
        f"<td>{ob[l][order]['wrong']}</td><td>{ob[l][order]['wrong_matching_reversed']}</td></tr>"
        for l in config.LEVELS for order in config.SERIES_ORDERS)
    hb = ob["close"]["2023"]
    headline = (f"With clearly distinguishable colours (close, &Delta;E {palette['close']['measured_delta_e']:.1f}) "
                f"and 2023 on the left, the model was right in <b>{hb['correct']} of {hb['scored']}</b> complete cases.")
    c = comp["close"]
    wrong_close23 = ob["close"]["2023"]
    main_summary = (
        f"Clear to close: accuracy {lv['clear']['accuracy_pct']:.1f}% to {lv['close']['accuracy_pct']:.1f}% "
        f"({c['net_change_pp']:+.1f} pp) on {c['matched_n']} paired cases ({c['matched_n'] * 4} charts). "
        f"{c['correct_to_incorrect']} of {c['clear_correct']} baseline-correct answers became incorrect "
        f"({c['correct_to_incorrect_rate_pct']:.1f}%); {c['incorrect_to_correct']} incorrect answers became correct; "
        f"McNemar p = {c['mcnemar_exact_p']}. With close colours and 2023 on the left, "
        f"{wrong_close23['wrong_matching_reversed']} of {wrong_close23['wrong']} wrong answers matched the years-reversed result.")
    try:
        swap_html = _swap.section_html()
    except Exception as exc:  # the dashboard must still build if the swap test is missing
        swap_html = f"<p class='note'>Order-swap test unavailable: {html.escape(str(exc))}</p>"
    values = dict(
        main_summary=html.escape(main_summary),
        swap_section=swap_html,
        florence=_swap.florence_hero_html(sw) if sw else "",
        key_findings=_swap.key_findings_items(results, sw),
        headline=headline,
        order_rows=order_rows,
        partial_banner=partial_banner,
        hero_id=html.escape(hero_id),
        hero_cards=hero_block,
        question=html.escape(config.QUESTION),
        cases=results["cases_total"],
        model=html.escape(results["run"]["model"]),
        temp=results["run"]["temperature"],
        agg_rows=agg_rows,
        pair_rows=pair_rows,
        exclusions=ex_items,
        kpis=kpis,
        de_note=de_note,
        ds_name=html.escape(ds["name"]),
        ds_url=html.escape(ds["url"]),
        ds_date=html.escape(ds["retrieved_date"]),
        ds_sha=html.escape(ds["sha256"]),
        ds_fields=html.escape(", ".join(ds["fields_used"])),
        ds_rows=ds["rows_read"],
        ds_places=ds["place_rows_usable"],
        check_rows=check_rows or "<li>Not run yet.</li>",
        check_summary=html.escape(checks.get("summary", "not run") + f"; manual verification (pilot): "
                                  f"{results['manual_verification']['verified']} of "
                                  f"{results['manual_verification']['pilot_cases']} cases"),
        chart_data=chart_data,
        generated=html.escape(results["generated_utc"]),
        clear_de=f"{palette['clear']['measured_delta_e']:.1f}",
    )
    page = DASHBOARD_TEMPLATE
    for key, value in values.items():
        page = page.replace(f"@@{key.upper()}@@", str(value))
    (out_dir / "index.html").write_text(page, encoding="utf-8")
