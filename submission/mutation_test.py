"""Mutation testing: break one rule at a time, confirm a named test fails, restore the file byte-for-byte.

Run from the repository root:  python submission/mutation_test.py
Writes submission/build/mutation_results.json."""
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "submission" / "build" / "mutation_results.json"

MUTATIONS = [
    {
        "rule": "Grader: exact normalised match",
        "file": "pipeline/vision.py",
        "old": "    if normalise_name(answer) == normalise_name(expected):",
        "new": "    if normalise_name(expected) in normalise_name(answer):",
        "test": "tests.test_pipeline.GradingTests",
    },
    {
        "rule": "Ground truth: expected answer is the largest decline",
        "file": "pipeline/census.py",
        "old": "    answer_idx = changes.index(lowest)",
        "new": "    answer_idx = changes.index(max(changes))",
        "test": "tests.test_pipeline.DatasetAndCaseTests",
    },
    {
        "rule": "Years-reversed answer: largest increase, not decline",
        "file": "pipeline/report.py",
        "old": "    return max(((c[\"change\"], c[\"name\"]) for c in case[\"cities\"]))[1]",
        "new": "    return min(((c[\"change\"], c[\"name\"]) for c in case[\"cities\"]))[1]",
        "test": "tests.test_pipeline.BreakdownTests.test_reversed_answer_is_largest_change",
    },
    {
        "rule": "Colour-only check: colour change may also move bars",
        "file": "pipeline/render.py",
        "old": "    width = 0.38",
        "new": "    width = 0.38 if colour_2023 == config.SERIES_2023_CLEAR else 0.36",
        "test": "tests.test_pipeline.RenderInvarianceTests",
    },
    {
        "rule": "Transition reconciliation: counts must match net change",
        "file": "pipeline/report.py",
        "old": "        \"reconciles\": (n == 0) or abs(net_pp - (i2c - c2i) / n * 100) < 1e-9,",
        "new": "        \"reconciles\": (n == 0) or abs(net_pp - (c2i - i2c) / n * 100) < 1e-9,",
        "test": "tests.test_pipeline.ReconciliationTests",
    },
]


def clear_bytecode():
    """A restore within the same second as a mutation can leave a stale .pyc (same size and mtime)."""
    for cache in ROOT.rglob("__pycache__"):
        shutil.rmtree(cache, ignore_errors=True)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_tests(target):
    args = ["discover", "-s", "tests", "-t", "."] if target == "tests" else [target]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    proc = subprocess.run([sys.executable, "-m", "unittest", *args], cwd=ROOT,
                          capture_output=True, text=True, env=env)
    text = proc.stderr + proc.stdout
    failed = sorted({line.split(" ")[1] for line in text.splitlines()
                     if line.startswith(("FAIL:", "ERROR:"))})
    return proc.returncode, text.strip().splitlines()[-1] if text.strip() else "", failed


def main():
    results = []
    for m in MUTATIONS:
        path = ROOT / m["file"]
        original = path.read_bytes()
        before = sha(path)
        text = original.decode("utf-8")
        if text.count(m["old"]) != 1:
            results.append({**m, "error": f"pattern found {text.count(m['old'])} times"})
            print(f"ERROR   {m['rule']}  pattern not found exactly once", flush=True)
            continue
        try:
            path.write_bytes(text.replace(m["old"], m["new"]).encode("utf-8"))
            code, summary, failed = run_tests(m["test"])
        finally:
            path.write_bytes(original)
            clear_bytecode()
        restored = sha(path) == before
        results.append({"rule": m["rule"], "file": m["file"], "test_run": m["test"],
                        "caught": code != 0, "failing_tests": failed, "summary": summary,
                        "restored_byte_identical": restored})
        print(f"{'CAUGHT' if code != 0 else 'MISSED'}  {m['rule']}  ->  {failed}  restored={restored}", flush=True)

    clear_bytecode()
    code, summary, _ = run_tests("tests")
    results.append({"restored_suite": "tests", "passed": code == 0, "summary": summary})
    print("restored full suite:", summary, flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")
    ok = all(r.get("caught") and r.get("restored_byte_identical") for r in results if "caught" in r)
    return 0 if ok and len([r for r in results if "caught" in r]) == len(MUTATIONS) and code == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
