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

COMPARISONS = [("close", "Close vs Clear"), ("very_close", "Very close vs Clear")]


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
            rows[(case["case_id"], level)] = {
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
    cols = ["case_id", "level", "status", "raw_answer", "expected", "scored",
            "correct", "reason", "finish_reason", "attempts", "http_status", "raw_text"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for key in sorted(grades):
            w.writerow({k: grades[key][k] for k in cols})


def build_results(cases, grades, palette, dataset, run_info):
    comps = {variant: comparison(cases, grades, variant) for variant, _ in COMPARISONS}
    levels = level_summary(cases, grades)
    for c in comps.values():
        assert c["reconciles"], "transition counts do not reconcile with net change"
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "run": run_info,
        "dataset": dataset,
        "palette": palette,
        "cases_total": len(cases),
        "level_summary": levels,
        "comparisons": comps,
    }


def write_results(results, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, indent=2), encoding="utf-8")


def write_results_md(results, path):
    lines = ["# Results", "", f"Cases: {results['cases_total']}  |  Model: `{results['run']['model']}`  |  "
             f"Temperature: {results['run']['temperature']}", ""]
    lines += ["## Per level", "", "| Level | Delta E (CIEDE2000) | Scored | Correct | Accuracy |",
              "|---|---|---|---|---|"]
    for lvl in config.LEVELS:
        s = results["level_summary"][lvl]
        de = "0 (baseline)" if lvl == "clear" else f"{results['palette'][lvl]['measured_delta_e']:.2f}"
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
    lines += ["", "Exclusions per comparison:", ""]
    for variant, label in COMPARISONS:
        ex = results["comparisons"][variant]["exclusions"]
        lines.append(f"- {label}: {ex if ex else 'none'}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_review_sheet(cases, grades, palette, pilot_ids, csv_path, html_path):
    """Review sheet for manual checks. Every manual_check starts as 'pending'."""
    cols = ["case_id", "pilot", "question", "expected_answer", "cities_2022", "cities_2023",
            "clear_image", "close_image", "very_close_image", "delta_e_close", "delta_e_very_close",
            "clear_raw_answer", "clear_status", "clear_grade",
            "close_raw_answer", "close_status", "close_grade",
            "very_close_raw_answer", "very_close_status", "very_close_grade",
            "manual_check", "manual_notes"]
    rel = lambda level, cid: f"../tasks/images/{cid}_{level}.png"  # noqa: E731
    rows = []
    for case in cases:
        cid = case["case_id"]
        g = {lvl: grades[(cid, lvl)] for lvl in config.LEVELS}
        grade_txt = lambda r: ("correct" if r["correct"] else "incorrect") if r["scored"] else f"unscored ({r['reason']})"  # noqa: E731
        rows.append({
            "case_id": cid, "pilot": "yes" if cid in pilot_ids else "no",
            "question": case["question"], "expected_answer": case["expected_answer"],
            "cities_2022": "; ".join(f"{c['name']}={c['p2022']}" for c in case["cities"]),
            "cities_2023": "; ".join(f"{c['name']}={c['p2023']}" for c in case["cities"]),
            "clear_image": rel("clear", cid), "close_image": rel("close", cid),
            "very_close_image": rel("very_close", cid),
            "delta_e_close": f"{palette['close']['measured_delta_e']:.2f}",
            "delta_e_very_close": f"{palette['very_close']['measured_delta_e']:.2f}",
            "clear_raw_answer": g["clear"]["raw_answer"], "clear_status": g["clear"]["status"],
            "clear_grade": grade_txt(g["clear"]),
            "close_raw_answer": g["close"]["raw_answer"], "close_status": g["close"]["status"],
            "close_grade": grade_txt(g["close"]),
            "very_close_raw_answer": g["very_close"]["raw_answer"],
            "very_close_status": g["very_close"]["status"],
            "very_close_grade": grade_txt(g["very_close"]),
            "manual_check": "pending", "manual_notes": "",
        })
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    esc = lambda s: html.escape(str(s))  # noqa: E731
    body = []
    for row in rows:
        imgs = "".join(
            f'<figure><img src="{esc(row[k])}" alt="{k}"><figcaption>{lvl}</figcaption></figure>'
            for k, lvl in (("clear_image", "Clear"), ("close_image", "Close"), ("very_close_image", "Very close")))
        body.append(
            f'<section class="case"><header><h2>{esc(row["case_id"])}</h2>'
            f'<span class="pill">{"pilot" if row["pilot"] == "yes" else "scaled"}</span>'
            f'<span class="pill pending">manual check: pending</span></header>'
            f'<p class="q">{esc(row["question"])}</p>'
            f'<p><b>Expected (from source values):</b> {esc(row["expected_answer"])}</p>'
            f'<p class="small"><b>2022:</b> {esc(row["cities_2022"])}<br><b>2023:</b> {esc(row["cities_2023"])}</p>'
            f'<div class="imgs">{imgs}</div>'
            f'<table><tr><th></th><th>Clear</th><th>Close (&Delta;E {esc(row["delta_e_close"])})</th>'
            f'<th>Very close (&Delta;E {esc(row["delta_e_very_close"])})</th></tr>'
            f'<tr><th>Raw answer</th><td>{esc(row["clear_raw_answer"])}</td><td>{esc(row["close_raw_answer"])}</td>'
            f'<td>{esc(row["very_close_raw_answer"])}</td></tr>'
            f'<tr><th>Grade</th><td>{esc(row["clear_grade"])}</td><td>{esc(row["close_grade"])}</td>'
            f'<td>{esc(row["very_close_grade"])}</td></tr></table></section>')
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Review sheet</title>
<style>
body{{font-family:system-ui,Segoe UI,Arial,sans-serif;margin:0;padding:24px;background:#f5f6f8;color:#1d2330}}
h1{{margin:0 0 4px}} .lead{{color:#5b6475;margin:0 0 20px}}
.case{{background:#fff;border-radius:14px;padding:20px;margin:0 0 18px;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.case header{{display:flex;gap:10px;align-items:center;flex-wrap:wrap}} .case h2{{margin:0;font-size:20px}}
.pill{{font-size:12px;background:#e8eefc;color:#1f4e8c;padding:3px 10px;border-radius:99px}}
.pill.pending{{background:#fff4e0;color:#8a5a00}}
.q{{font-weight:600}} .small{{font-size:13px;color:#4a5263}}
.imgs{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:12px 0}}
.imgs img{{width:100%;border-radius:8px;border:1px solid #e2e5eb}} figcaption{{font-size:13px;color:#5b6475;text-align:center}}
table{{border-collapse:collapse;width:100%;font-size:14px}} th,td{{border-top:1px solid #e6e9ef;padding:8px;text-align:left}}
@media (max-width:760px){{.imgs{{grid-template-columns:1fr}}}}
</style></head><body>
<h1>Manual review sheet</h1>
<p class="lead">Source values, expected answers, all three chart versions, raw model answers and grader decisions. Verify by hand; every manual check is pending.</p>
{''.join(body)}
<footer class="small">Built by Neeraj Kumar</footer>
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
    from . import config as cfg
    out_dir.mkdir(parents=True, exist_ok=True)
    hero = pick_hero(cases, grades)
    hero_block = ""
    if hero:
        cards = []
        for lvl in cfg.LEVELS:
            g = grades[(hero["case_id"], lvl)]
            img = cfg.IMAGE_DIR / f"{hero['case_id']}_{lvl}.png"
            de = "baseline" if lvl == "clear" else f"&Delta;E {results['palette'][lvl]['measured_delta_e']:.1f}"
            badge = ("ok", "Correct") if g["correct"] else ("bad", "Incorrect" if g["scored"] else "Unscored")
            cards.append(
                f'<figure class="hero-card"><div class="hero-tag">{cfg.LEVEL_LABEL[lvl]} <span>{de}</span></div>'
                f'<img src="{_b64_png(img)}" alt="{html.escape(cfg.LEVEL_LABEL[lvl])} colour version of the chart">'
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
        if level == "clear":
            return "&mdash;"
        return f"{palette[level]['measured_delta_e']:.2f}"

    agg_rows = "".join(
        f"<tr><td>{cfg.LEVEL_LABEL[l]}</td><td>{de_cell(l)}</td>"
        f"<td>{stat(lv[l]['accuracy_pct'], '%')}</td><td>{lv[l]['scored']}</td></tr>"
        for l in cfg.LEVELS)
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
    chart_data = json.dumps({
        "levels": [cfg.LEVEL_LABEL[l] for l in cfg.LEVELS],
        "acc": [lv[l]["accuracy_pct"] or 0 for l in cfg.LEVELS],
        "c2i": [None, comp["close"]["correct_to_incorrect"], comp["very_close"]["correct_to_incorrect"]],
        "i2c": [None, comp["close"]["incorrect_to_correct"], comp["very_close"]["incorrect_to_correct"]],
        "pairs": [label for _, label in COMPARISONS],
        "net": [comp[v]["net_change_pp"] for v, _ in COMPARISONS],
    })
    values = dict(
        hero_id=html.escape(hero_id),
        hero_cards=hero_block,
        question=html.escape(cfg.QUESTION),
        cases=results["cases_total"],
        model=html.escape(results["run"]["model"]),
        temp=results["run"]["temperature"],
        agg_rows=agg_rows,
        pair_rows=pair_rows,
        exclusions=ex_items,
        ds_name=html.escape(ds["name"]),
        ds_url=html.escape(ds["url"]),
        ds_date=html.escape(ds["retrieved_date"]),
        ds_sha=html.escape(ds["sha256"]),
        ds_fields=html.escape(", ".join(ds["fields_used"])),
        ds_rows=ds["rows_read"],
        ds_places=ds["place_rows_usable"],
        check_rows=check_rows or "<li>Not run yet.</li>",
        check_summary=html.escape(checks.get("summary", "not run")),
        chart_data=chart_data,
        generated=html.escape(results["generated_utc"]),
        clear_acc=stat(lv["clear"]["accuracy_pct"], "%"),
        close_acc=stat(lv["close"]["accuracy_pct"], "%"),
        vc_acc=stat(lv["very_close"]["accuracy_pct"], "%"),
        close_net=pp(comp["close"]["net_change_pp"]),
        vc_net=pp(comp["very_close"]["net_change_pp"]),
        close_de=f"{palette['close']['measured_delta_e']:.1f}",
        vc_de=f"{palette['very_close']['measured_delta_e']:.1f}",
        clear_de=f"{palette['clear']['measured_delta_e']:.1f}",
    )
    page = DASHBOARD_TEMPLATE
    for key, value in values.items():
        page = page.replace(f"@@{key.upper()}@@", str(value))
    (out_dir / "index.html").write_text(page, encoding="utf-8")
