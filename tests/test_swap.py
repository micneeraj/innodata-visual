"""Order-swap test checks: structure of the swapped images, and summary bookkeeping."""
import json
import unittest
from pathlib import Path

from pipeline import config, swap

ROOT = Path(__file__).resolve().parent.parent


class SwapTests(unittest.TestCase):
    def test_swapped_images_differ_only_at_bars(self):
        """Original and swapped images of each pilot case differ only at bar pixels, at both colour levels."""
        manifest = json.loads((config.TASK_DIR / "manifest.json").read_text(encoding="utf-8"))
        paths = swap.render_swap_images(manifest, manifest["palette"])
        self.assertEqual(swap.structure_check(paths, manifest["palette"]), [])

    def test_summary_accounts_for_every_request(self):
        """For each order and colour level, scored + api_error + not_run equals the planned 30 requests."""
        path = config.RESULTS_DIR / "swap_test" / "summary.json"
        self.assertTrue(path.exists(), "run run_swap_test.py first")
        summary = json.loads(path.read_text(encoding="utf-8"))
        for row in summary["table"]:
            self.assertEqual(row["scored"] + row["api_errors"] + row["not_run"], 30, row)
            self.assertLessEqual(row["wrong_matching_reversed"], row["wrong"], row)


if __name__ == "__main__":
    unittest.main()
