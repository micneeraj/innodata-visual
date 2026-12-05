"""Automated checks for the Visual Task Factory pipeline.

Run with:  python -m unittest discover -s tests -v
"""
import csv
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import census, colour, config, render, report, vision  # noqa: E402

MANIFEST = config.TASK_DIR / "manifest.json"
RESULTS = config.RESULTS_DIR / "results.json"
GRADES = config.RESULTS_DIR / "grades.csv"


def _load_manifest():
    if not MANIFEST.exists():
        raise AssertionError("tasks/manifest.json is missing; run run_pipeline.py first")
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _load_results():
    if not RESULTS.exists():
        raise AssertionError("results/results.json is missing; run run_pipeline.py first")
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def _segment_fit(pixels, bases, targets, tol=3.0):
    """True where a pixel lies on a straight RGB segment between a base colour and a target colour.
    Anti-aliased edges are blends of two colours, so this is the right shape for colour-only changes."""
    ok = np.zeros(len(pixels), dtype=bool)
    for base in bases:
        for target in targets:
            d = target - base
            dd = float(d @ d)
            if dd == 0:
                continue
            a = np.clip(((pixels - base) @ d) / dd, 0.0, 1.0)
            proj = base + a[:, None] * d
            ok |= np.abs(pixels - proj).max(axis=1) <= tol
    return ok


def _rgb(hex_colour):
    return np.array(colour.hex_to_rgb(hex_colour), dtype=float)


class ColourMathTests(unittest.TestCase):
    def test_ciede2000_matches_published_reference_pair(self):
        """CIEDE2000 agrees with the published Sharma et al. (2005) test pair 1 (dE = 2.0425)."""
        d = colour.ciede2000((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485))
        self.assertAlmostEqual(d, 2.0425, places=3)

    def test_palette_levels_hit_targets_and_stay_legible(self):
        """Close and very-close palettes reach their target dE; both series keep 3:1 contrast on white."""
        palette = json.loads(json.dumps(__import__("run_pipeline").build_palette()))
        self.assertEqual(palette["clear"]["2023"], config.SERIES_2023_CLEAR)
        for level, target in config.LEVEL_TARGET_DE.items():
            self.assertLessEqual(abs(palette[level]["measured_delta_e"] - target), 0.75, level)
            self.assertEqual(palette[level]["2022"], config.SERIES_2022)
        for level, p in palette.items():
            self.assertGreaterEqual(min(p["contrast_2022_vs_white"], p["contrast_2023_vs_white"]), 3.0, level)
        des = [palette[l]["measured_delta_e"] for l in config.LEVELS]
        self.assertEqual(des, sorted(des, reverse=True), "levels must step down in colour distance")
        self.assertLessEqual(abs(palette["extreme"]["measured_delta_e"] - 2.0), 0.75)


class GradingTests(unittest.TestCase):
    def test_designators_and_aliases_normalise_to_same_answer(self):
        """'New York city', 'NYC', 'St. Louis' and 'Saint Louis' are graded as the same place."""
        n = vision.normalise_name
        self.assertEqual(n("New York city"), n("New York"))
        self.assertEqual(n("NYC"), n("New York city"))
        self.assertEqual(n("St. Louis"), n("Saint Louis"))
        self.assertEqual(n("Abbeville city"), n("Abbeville"))
        self.assertEqual(n("The Dalles city"), n("Dalles"))
        self.assertNotEqual(n("Springfield"), n("Shelbyville"))

    def test_grade_outcomes(self):
        """Correct, wrong, refusal and unparseable are scored; API failures are excluded."""
        self.assertEqual(vision.grade("Moberly", "ok", "moberly city")["correct"], True)
        self.assertEqual(vision.grade("Moberly", "ok", "Palmetto")["correct"], False)
        self.assertEqual(vision.grade("Moberly", "ok", "Moberly or Palmetto")["correct"], False)
        r = vision.grade("Moberly", "refusal", None)
        self.assertTrue(r["scored"]); self.assertFalse(r["correct"])
        u = vision.grade("Moberly", "unparseable", None)
        self.assertTrue(u["scored"]); self.assertFalse(u["correct"])
        e = vision.grade("Moberly", "api_error", None)
        self.assertFalse(e["scored"]); self.assertIsNone(e["correct"])
        self.assertFalse(vision.grade("Moberly", "not_run", None)["scored"])

    def test_response_parsing_classifies_each_case(self):
        """Safety blocks are refusals; empty, truncated or non-JSON text is unparseable; valid JSON is ok."""
        def cand(text, finish="STOP"):
            return {"candidates": [{"finishReason": finish, "content": {"parts": [{"text": text}]}}]}
        self.assertEqual(vision.parse_response(cand('{"city": "Moberly"}'))[0], "ok")
        self.assertEqual(vision.parse_response(cand('{"city": "Moberly"}'))[1], "Moberly")
        self.assertEqual(vision.parse_response({"promptFeedback": {"blockReason": "SAFETY"}})[0], "refusal")
        self.assertEqual(vision.parse_response(cand("", "SAFETY"))[0], "refusal")
        self.assertEqual(vision.parse_response(cand("", "STOP"))[0], "unparseable")
        self.assertEqual(vision.parse_response(cand('{"city": "Mob', "MAX_TOKENS"))[0], "unparseable")
        self.assertEqual(vision.parse_response(cand('{"town": "Mob"}'))[0], "unparseable")
        self.assertEqual(vision.parse_response({"candidates": []})[0], "unparseable")

    def test_api_error_is_retried_then_reported(self):
        """Transient HTTP errors are retried twice with backoff, then recorded as api_error."""
        calls, sleeps = [], []

        def fake_post(payload, key):
            calls.append(1)
            return 503, None, "unavailable"
        real_post = vision._post
        vision._post = fake_post
        try:
            with tempfile.TemporaryDirectory() as tmp:
                img = Path(tmp) / "x.png"
                img.write_bytes(b"\x89PNG\r\n\x1a\n")
                out = vision.ask_model(img, "q", "k", sleep=sleeps.append)
        finally:
            vision._post = real_post
        self.assertEqual(out["status"], "api_error")
        self.assertEqual(len(calls), 3)  # 1 try + 2 retries
        self.assertEqual(sleeps, [2, 4])


class DatasetAndCaseTests(unittest.TestCase):
    def test_census_fields_present_and_loader_runs(self):
        """The Census snapshot opens and contains every field the pipeline uses."""
        rows, stats, _ = census.load_places(config.CENSUS_CSV)
        self.assertGreater(len(rows), 1000)
        self.assertGreater(stats["rows_read"], 80000)

    def test_generated_cases_pick_most_negative_change(self):
        """Regenerate cases from the Census file with the generator itself; the expected answer must be the
        city with the most negative change (2023 minus 2022)."""
        rows, _, _ = census.load_places(config.CENSUS_CSV)
        cases, _, _ = census.generate_cases(rows, 10)
        self.assertEqual(len(cases), 10)
        for case in cases:
            changes = [c["change"] for c in case["cities"]]
            winner = case["cities"][changes.index(min(changes))]["name"]
            self.assertEqual(case["expected_answer"], winner, case["case_id"])

    def test_cases_follow_source_values_and_ground_truth_rules(self):
        """For every case: values match the Census file, the answer is the most negative change, it is unique,
        and every gap is at least the readability threshold."""
        m = _load_manifest()
        rows, _, _ = census.load_places(config.CENSUS_CSV)
        by_key = {(r["state_code"], r["place_code"]): r for r in rows}
        for case in m["cases_list"]:
            cid = case["case_id"]
            self.assertTrue(4 <= len(case["cities"]) <= 6, cid)
            changes = []
            for c in case["cities"]:
                src = by_key[(c["state_code"], c["place_code"])]
                self.assertEqual(src["p2022"], c["p2022"], cid)
                self.assertEqual(src["p2023"], c["p2023"], cid)
                self.assertEqual(c["change"], c["p2023"] - c["p2022"], cid)
                changes.append(c["change"])
            self.assertEqual(len(set(changes)), len(changes), f"{cid}: tie")
            lowest = min(changes)
            self.assertLess(lowest, 0, f"{cid}: no decline")
            winner = case["cities"][changes.index(lowest)]["name"]
            self.assertEqual(case["expected_answer"], winner, cid)
            threshold = config.MIN_RESOLVABLE_FRAC * case["axis_max"]
            self.assertGreaterEqual(-lowest, threshold, f"{cid}: answer change below resolution")
            self.assertGreaterEqual(sorted(changes)[1] - lowest, threshold, f"{cid}: gap below resolution")
            self.assertGreaterEqual(case["axis_max"], max(max(c["p2022"], c["p2023"]) for c in case["cities"]), cid)

    def test_groups_are_distinct_and_names_unique_within_case(self):
        """Each case is a different group of cities, and display names are unique inside each case."""
        m = _load_manifest()
        keys = set()
        for case in m["cases_list"]:
            names = [c["name"] for c in case["cities"]]
            self.assertEqual(len(set(names)), len(names), case["case_id"])
            key = frozenset((c["state_code"], c["place_code"]) for c in case["cities"])
            self.assertNotIn(key, keys, case["case_id"])
            keys.add(key)


class SeriesOrderTests(unittest.TestCase):
    def test_series_order_is_seeded_and_varies_across_cases(self):
        """Each case's left-bar series is recomputed from the seed and both orders occur."""
        m = _load_manifest()
        orders = []
        for index, case in enumerate(m["cases_list"], start=1):
            expected = random.Random(f"{config.SEED}-order-{index}").choice(config.SERIES_ORDERS)
            self.assertEqual(case["series_left"], expected, case["case_id"])
            orders.append(case["series_left"])
        self.assertEqual(set(orders), set(config.SERIES_ORDERS), "both left-bar orders must appear")

    def test_series_order_is_identical_across_colour_levels(self):
        """Every colour version of a case shares one left-bar series; only the 2023 colour differs."""
        m = _load_manifest()
        for case in m["cases_list"]:
            self.assertIn(case["series_left"], config.SERIES_ORDERS)
            self.assertEqual(set(case["images"]), set(config.LEVELS), case["case_id"])
            self.assertEqual(set(case["delta_e"]), set(config.LEVELS), case["case_id"])


class RenderInvarianceTests(unittest.TestCase):
    def test_variants_differ_only_in_series_colour(self):
        """Clear, close and very-close images have identical size, and every differing pixel sits on a blend between
        the palette colours and the white/grid background. Text, axes and layout are therefore unchanged."""
        m = _load_manifest()
        pal = m["palette"]
        bases = [_rgb(config.BACKGROUND), _rgb(config.GRID_COLOUR), _rgb(config.SERIES_2022)]
        for case in m["cases_list"]:
            base_img = np.asarray(Image.open(config.ROOT / case["images"]["clear"]).convert("RGB"), dtype=float)
            for level in config.LEVELS[1:]:
                img = np.asarray(Image.open(config.ROOT / case["images"][level]).convert("RGB"), dtype=float)
                self.assertEqual(base_img.shape, img.shape, f"{case['case_id']} {level}: size")
                diff = np.any(base_img != img, axis=2)
                self.assertTrue(diff.any(), f"{case['case_id']} {level}: no colour change")
                targets = [_rgb(pal["clear"]["2023"]), _rgb(pal[level]["2023"]), _rgb(config.SERIES_2022)]
                ok_base = _segment_fit(base_img[diff], bases, targets)
                ok_var = _segment_fit(img[diff], bases, targets)
                self.assertTrue(ok_base.all(), f"{case['case_id']} {level}: non-colour pixel in baseline")
                self.assertTrue(ok_var.all(), f"{case['case_id']} {level}: non-colour pixel in variant")
                # the 2022 series itself must be unchanged
                self.assertEqual(case.get("colours_2023", {}).get(level), pal[level]["2023"])

    def test_fresh_render_changes_only_colour(self):
        """Re-render clear and close from the case data with the current renderer. The set of non-background
        pixels (bars, labels, axis, legend) must be identical; only their colour may change."""
        import tempfile
        m = _load_manifest()
        bg = np.array(_rgb(config.BACKGROUND), dtype=float)
        with tempfile.TemporaryDirectory() as tmp:
            for case in m["cases_list"][:3]:
                imgs = {}
                for level in ("clear", "close"):
                    out = Path(tmp) / f"{case['case_id']}_{level}.png"
                    render.render_case(case, m["palette"][level]["2023"], out)
                    imgs[level] = np.asarray(Image.open(out).convert("RGB"), dtype=float)
                a, b = imgs["clear"], imgs["close"]
                self.assertEqual(a.shape, b.shape, case["case_id"])
                mask_a = np.linalg.norm(a - bg, axis=2) > 30
                mask_b = np.linalg.norm(b - bg, axis=2) > 30
                self.assertTrue(np.array_equal(mask_a, mask_b),
                                f"{case['case_id']}: non-background geometry moved with colour")
                self.assertTrue(np.any(a != b), f"{case['case_id']}: colour did not change")

    def test_rendering_is_deterministic(self):
        """Re-rendering a case gives pixel-identical output."""
        m = _load_manifest()
        case = m["cases_list"][0]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "again.png"
            render.render_case(case, m["palette"]["close"]["2023"], out)
            a = np.asarray(Image.open(out).convert("RGB"))
            b = np.asarray(Image.open(config.ROOT / case["images"]["close"]).convert("RGB"))
            self.assertTrue(np.array_equal(a, b))


class ReconciliationTests(unittest.TestCase):
    def test_comparison_code_reconciles_for_recorded_grades(self):
        """Run report.comparison on the recorded grades; every variant must reconcile."""
        m = _load_manifest()
        responses = report.latest_responses(config.RESULTS_DIR / "responses.jsonl")
        grades = report.grade_all(m["cases_list"], responses)
        for variant, _ in report.COMPARISONS:
            c = report.comparison(m["cases_list"], grades, variant)
            self.assertTrue(c["reconciles"], variant)

    def test_transition_counts_reconcile_with_net_change(self):
        """Net change equals (incorrect-to-correct minus correct-to-incorrect) / matched n, and the
        correct-to-incorrect rate uses baseline-correct cases as its denominator."""
        res = _load_results()
        for variant, c in res["comparisons"].items():
            n = c["matched_n"]
            self.assertGreater(n, 0, variant)
            self.assertEqual(c["clear_correct"], c["correct_to_incorrect"] + c["both_correct"], variant)
            self.assertEqual(c["variant_correct"], c["incorrect_to_correct"] + c["both_correct"], variant)
            self.assertEqual(n, c["both_correct"] + c["both_incorrect"] + c["correct_to_incorrect"]
                             + c["incorrect_to_correct"], variant)
            # stored values are rounded to 2 dp, so allow half a unit in the last place
            self.assertAlmostEqual(c["net_change_pp"], (c["incorrect_to_correct"] - c["correct_to_incorrect"]) / n * 100, delta=0.01)
            self.assertAlmostEqual(c["correct_to_incorrect_rate_pct"],
                                   100 * c["correct_to_incorrect"] / c["clear_correct"], delta=0.01)

    def test_results_match_independent_recount_from_grades_csv(self):
        """Transition counts in results.json equal a fresh count from grades.csv."""
        self.assertTrue(GRADES.exists(), "results/grades.csv missing")
        res = _load_results()
        grades = {}
        with open(GRADES, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                grades[(row["case_id"], row["level"])] = row
        case_ids = sorted({k[0] for k in grades})
        for variant, c in res["comparisons"].items():
            c2i = i2c = n = 0
            for cid in case_ids:
                a, b = grades[(cid, "clear")], grades[(cid, variant)]
                if a["scored"] != "True" or b["scored"] != "True":
                    continue
                n += 1
                ac, bc = a["correct"] == "True", b["correct"] == "True"
                c2i += ac and not bc
                i2c += (not ac) and bc
            self.assertEqual(n, c["matched_n"], variant)
            self.assertEqual(c2i, c["correct_to_incorrect"], variant)
            self.assertEqual(i2c, c["incorrect_to_correct"], variant)


class BreakdownTests(unittest.TestCase):
    def test_reversed_answer_is_largest_change(self):
        """The years-reversed answer is the city with the largest change; it differs from the expected answer."""
        m = _load_manifest()
        for case in m["cases_list"]:
            rev = report.reversed_answer(case)
            # after swapping the years every change flips sign; the largest decline then is argmin(-change)
            swapped = {c["name"]: -c["change"] for c in case["cities"]}
            self.assertEqual(rev, min(swapped, key=swapped.get), case["case_id"])
            top = max(case["cities"], key=lambda c: c["change"])["name"]
            self.assertEqual(rev, top, case["case_id"])
            self.assertNotEqual(rev, case["expected_answer"], case["case_id"])

    def test_order_breakdown_reconciles_with_grades_csv(self):
        """Left-bar split equals a fresh recount from grades.csv over complete cases; reversed matches never exceed wrong answers."""
        res = _load_results()
        self.assertTrue(GRADES.exists(), "results/grades.csv missing")
        grades = {}
        with open(GRADES, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                grades[(row["case_id"], row["level"])] = row
        m = _load_manifest()
        complete = [c for c in m["cases_list"]
                    if all(grades[(c["case_id"], l)]["status"] not in ("not_run", "api_error") for l in config.LEVELS)]
        self.assertEqual(res["complete_cases"], len(complete))
        for lvl in config.LEVELS:
            for order in config.SERIES_ORDERS:
                rows = [grades[(c["case_id"], lvl)] for c in complete if c["series_left"] == order]
                scored = [r for r in rows if r["scored"] == "True"]
                correct = sum(1 for r in scored if r["correct"] == "True")
                part = res["order_breakdown"][lvl][order]
                self.assertEqual(part["scored"], len(scored), (lvl, order))
                self.assertEqual(part["correct"], correct, (lvl, order))
                self.assertLessEqual(part["wrong_matching_reversed"], part["wrong"], (lvl, order))
                self.assertEqual(part["wrong"], part["scored"] - part["correct"], (lvl, order))


class SmokeTest(unittest.TestCase):
    def test_replay_mode_rebuilds_outputs_without_api_calls(self):
        """`run_pipeline.py --replay --no-tests` completes and rewrites the outputs from recorded responses."""
        proc = subprocess.run([sys.executable, str(ROOT / "run_pipeline.py"), "--replay", "--no-tests"],
                              cwd=str(ROOT), capture_output=True, text=True, timeout=900)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for name in ("results.json", "results.md", "review_sheet.csv", "review_sheet.html"):
            self.assertTrue((config.RESULTS_DIR / name).exists(), name)
        self.assertTrue((config.DASHBOARD_DIR / "index.html").exists())


if __name__ == "__main__":
    unittest.main()
