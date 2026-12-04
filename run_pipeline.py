"""Visual Task Factory: generate charts, evaluate a vision model, build reports and the dashboard.

Live run (calls the model for anything not already recorded):
    python run_pipeline.py --cases 100

Pilot (first 10 cases; later runs reuse these recorded answers):
    python run_pipeline.py --cases 10

Replay (rebuilds every output from recorded responses, no API calls):
    python run_pipeline.py --replay

Add --no-tests to skip the automated checks (used by the smoke test).
"""
import argparse
import csv
import json
import random
import subprocess
import sys
import threading
import unittest
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from pipeline import census, colour, config, render, report, vision  # noqa: E402


def build_palette():
    """Clear baseline plus close and very-close levels. Only the 2023 colour varies."""
    a = config.SERIES_2022
    b0 = config.SERIES_2023_CLEAR
    palette = {"clear": {"2022": a, "2023": b0,
                         "target_delta_e": None,
                         "measured_delta_e": round(colour.delta_e_hex(a, b0), 3)}}
    for level, target in config.LEVEL_TARGET_DE.items():
        c, measured = colour.solve_partner(a, b0, target)
        palette[level] = {"2022": a, "2023": c, "target_delta_e": target,
                          "measured_delta_e": round(measured, 3)}
    for level, p in palette.items():
        p["contrast_2022_vs_white"] = round(colour.contrast_vs_white(p["2022"]), 2)
        p["contrast_2023_vs_white"] = round(colour.contrast_vs_white(p["2023"]), 2)
        if min(p["contrast_2022_vs_white"], p["contrast_2023_vs_white"]) < 3.0:
            raise RuntimeError(f"{level} palette fails the 3:1 legibility threshold")
    return palette


def ensure_dataset():
    """Download the Census snapshot if it is missing, verify fields, and write provenance."""
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not config.CENSUS_CSV.exists():
        print("Downloading Census snapshot ...")
        with urllib.request.urlopen(config.CENSUS_URL, timeout=180) as resp:
            config.CENSUS_CSV.write_bytes(resp.read())
    rows, stats, encoding = census.load_places(config.CENSUS_CSV)
    info = {
        "name": "US Census Bureau, Vintage 2023 city and town population totals (sub-est2023.csv)",
        "url": config.CENSUS_URL,
        "retrieved_date": date.today().isoformat(),
        "local_snapshot": str(config.CENSUS_CSV.relative_to(ROOT)).replace("\\", "/"),
        "sha256": census.sha256_file(config.CENSUS_CSV),
        "encoding": encoding,
        "fields_used": config.CENSUS_FIELDS_USED,
        "populations_used": "POPESTIMATE2022, POPESTIMATE2023",
        "rows_read": stats["rows_read"],
        "place_rows_usable": len(rows),
        "load_stats": dict(stats),
        "population_band": [config.POP_MIN, config.POP_MAX],
        "licence_note": "US Government work; public domain, redistributable.",
    }
    config.CENSUS_SOURCE_JSON.write_text(json.dumps(info, indent=2), encoding="utf-8")
    return rows, info


def write_tasks(cases, palette, dataset, exclusions, attempts):
    config.TASK_DIR.mkdir(parents=True, exist_ok=True)
    config.IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Rendering {len(cases) * len(config.LEVELS)} chart images ...")
    for case in cases:
        for level in config.LEVELS:
            out = config.IMAGE_DIR / f"{case['case_id']}_{level}.png"
            render.render_case(case, palette[level]["2023"], out)
            case.setdefault("images", {})[level] = f"tasks/images/{out.name}"
            case.setdefault("delta_e", {})[level] = palette[level]["measured_delta_e"]
            case.setdefault("colours_2023", {})[level] = palette[level]["2023"]
    manifest = {
        "seed": config.SEED,
        "question": config.QUESTION,
        "cases": len(cases),
        "candidate_attempts": attempts,
        "exclusions": dict(exclusions),
        "palette": palette,
        "dataset": dataset,
        "cases_list": cases,
    }
    (config.TASK_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    with open(config.TASK_DIR / "manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "question", "expected_answer", "expected_change", "axis_max", "series_left_bar",
                    "cities"] + [f"{l}_image" for l in config.LEVELS] + ["seed"])
        for c in cases:
            w.writerow([c["case_id"], c["question"], c["expected_answer"], c["expected_change"], c["axis_max"],
                        c["series_left"],
                        " | ".join(f"{x['name']} ({x['p2022']}->{x['p2023']})" for x in c["cities"])]
                       + [c["images"][l] for l in config.LEVELS] + [config.SEED])


def run_live(cases, responses_path):
    """Query the model for every (case, level) without a final recorded answer."""
    key_name, api_key, key_source = vision.load_api_key()
    if config.PROVIDER != "gemini" or not key_name.startswith("GEMINI"):
        raise RuntimeError(f"Found {key_name}; this pipeline is wired for Gemini only.")
    existing = report.latest_responses(responses_path)
    ph = vision.prompt_hash()
    todo = []
    for case in cases:
        for level in config.LEVELS:
            rec = existing.get((case["case_id"], level, ph))
            if rec is None or rec["status"] == "api_error":
                todo.append((case, level))
    random.Random(config.SEED).shuffle(todo)
    print(f"Key from {key_name} ({key_source}). Requests to send: {len(todo)} "
          f"(recorded: {len(cases) * len(config.LEVELS) - len(todo)})")
    responses_path.parent.mkdir(parents=True, exist_ok=True)

    def work(item):
        case, level = item
        image = config.ROOT / case["images"][level]
        try:
            result = vision.ask_model(image, case["question"], api_key)
        except Exception as exc:  # defensive: record rather than lose the run
            result = {"status": "unparseable", "answer": None, "finish_reason": None,
                      "raw_text": "", "http_status": None, "attempts": 1,
                      "error_detail": f"{type(exc).__name__}: {exc}", "usage": {},
                      "response_id": None}
        rec = vision.new_record(case, level, result)
        rec["image"] = case["images"][level]
        rec["image_sha256"] = census.sha256_file(image)
        return rec

    write_lock = threading.Lock()
    with open(responses_path, "a", encoding="utf-8") as f,             ThreadPoolExecutor(max_workers=config.CONCURRENCY) as pool:
        futures = {pool.submit(work, item): n for n, item in enumerate(todo, 1)}
        for done, fut in enumerate(as_completed(futures), 1):
            rec = fut.result()
            rec["request_order"] = futures[fut]
            with write_lock:
                f.write(json.dumps(rec) + "\n")
                f.flush()
            print(f"[{done}/{len(todo)}] {rec['case_id']} {rec['level']:<10} -> "
                  f"{rec['status']:<11} {rec.get('answer')!r}", flush=True)


def run_tests():
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / "tests"), pattern="test_*.py", top_level_dir=str(ROOT / "tests"))
    flat = []

    def walk(s):
        for t in s:
            if isinstance(t, unittest.TestSuite):
                walk(t)
            else:
                flat.append(t)
    walk(suite)  # collect before running: unittest clears suite contents after a run
    result = unittest.TestResult()
    suite.run(result)
    failed = {t.id() for t, _ in result.failures + result.errors}
    checks = []
    for t in flat:
        name = t.shortDescription() or t.id().split(".")[-1]
        checks.append([name, t.id() not in failed])
    passed = sum(1 for _, ok in checks if ok)
    summary = (f"{passed} of {len(checks)} automated checks passed; "
               f"run {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    return {"summary": summary, "checks": checks, "ran": result.testsRun,
            "failures": len(result.failures), "errors": len(result.errors)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", type=int, default=100, help="number of paired cases (default 100)")
    ap.add_argument("--replay", action="store_true", help="rebuild outputs from recorded responses; no API calls")
    ap.add_argument("--no-tests", action="store_true", help="skip the automated checks")
    args = ap.parse_args(argv)

    responses_path = config.RESULTS_DIR / "responses.jsonl"
    palette = build_palette()
    rows, dataset = ensure_dataset()

    if args.replay:
        manifest_path = config.TASK_DIR / "manifest.json"
        if not manifest_path.exists():
            raise SystemExit("No tasks/manifest.json yet. Run a live pass first.")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        cases = manifest["cases_list"][:args.cases]
        dataset = manifest["dataset"]
        palette = manifest["palette"]
        mode = "replay"
    else:
        cases, exclusions, attempts = census.generate_cases(rows, args.cases, config.SEED)
        write_tasks(cases, palette, dataset, exclusions, attempts)
        print(f"Generated {len(cases)} cases from {attempts} candidate groups. Exclusions: {dict(exclusions)}")
        run_live(cases, responses_path)
        mode = "live"

    pilot_ids = {c["case_id"] for c in cases[:config.PILOT_CASES]}
    responses = report.latest_responses(responses_path)
    grades = report.grade_all(cases, responses)
    report.write_grades_csv(grades, config.RESULTS_DIR / "grades.csv")
    run_info = {"mode": mode, "provider": config.PROVIDER, "model": config.MODEL_ID,
                "temperature": config.TEMPERATURE, "max_output_tokens": config.MAX_OUTPUT_TOKENS,
                "thinking_config": "not set (Flash-Lite rejects thinkingBudget)", "max_retries": config.MAX_RETRIES,
                "seed": config.SEED, "cases": len(cases),
                "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    results = report.build_results(cases, grades, palette, dataset, run_info)
    report.write_results(results, config.RESULTS_DIR / "results.json")
    report.write_results_md(results, config.RESULTS_DIR / "results.md")
    report.write_review_sheet(cases, grades, palette, pilot_ids,
                              config.RESULTS_DIR / "review_sheet.csv",
                              config.RESULTS_DIR / "review_sheet.html")

    validation = None
    if not args.no_tests:
        print("Running automated checks ...")
        validation = run_tests()
        (config.RESULTS_DIR / "validation.json").write_text(json.dumps(validation, indent=2), encoding="utf-8")
        print(validation["summary"])
    else:
        vpath = config.RESULTS_DIR / "validation.json"
        validation = json.loads(vpath.read_text(encoding="utf-8")) if vpath.exists() else None

    report.build_dashboard(cases, grades, results, validation, config.DASHBOARD_DIR)
    print("Done.")
    for variant, label in report.COMPARISONS:
        c = results["comparisons"][variant]
        if c["matched_n"] == 0:
            print(f"{label}: no matched cases yet")
            continue
        print(f"{label}: n={c['matched_n']} clear={c['clear_accuracy_pct']}% variant={c['variant_accuracy_pct']}% "
              f"net={c['net_change_pp']:+.2f}pp c2i={c['correct_to_incorrect']} i2c={c['incorrect_to_correct']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
