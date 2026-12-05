"""Order-swap test entry point.

    python run_swap_test.py            # render images, run pending requests (one at a time), summarise
    python run_swap_test.py --replay   # summarise recorded answers only, no API calls
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from pipeline import config, swap  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--replay", action="store_true", help="no API calls")
    args = ap.parse_args(argv)
    manifest = json.loads((config.TASK_DIR / "manifest.json").read_text(encoding="utf-8"))
    palette = manifest["palette"]
    paths = swap.render_swap_images(manifest, palette)
    failures = swap.structure_check(paths, palette)
    print("structure check:", "pass" if not failures else failures, flush=True)
    run_info = {}
    if not args.replay:
        run_info = swap.run_live(manifest, paths)
        print(f"stopped at request: {run_info['stopped_at_request']}; "
              f"requests remaining: {run_info['requests_remaining']} of {run_info['total']}", flush=True)
    responses = {}
    for key, rec in swap.load_swap_responses().items():
        responses[key] = rec
    summary = swap.summarise(manifest, responses)
    summary["run"] = run_info
    summary["structure_check"] = "pass" if not failures else failures
    summary["by_left"] = swap.left_summary(manifest, responses)
    swap.write_summary(summary)
    print("summary written:", config.RESULTS_DIR / "swap_test" / "summary.json", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
