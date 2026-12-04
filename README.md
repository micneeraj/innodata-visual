# Visual Task Factory: colour gap and chart reading

Innodata AI Hackathon 2026, Visual Task Factory track.

**Research question:** When the data and question stay fixed, how does reducing the colour difference between two chart series affect a vision model's accuracy?

**Status:** The 60-case run is partial. 10 of 60 cases have a final answer at every colour level, because the free-tier quota ran out. Every number below is labelled partial until the run completes. Resume with `python run_pipeline.py --cases 60` once quota is restored.

## What it does

1. **Builds real charts.** It reads the US Census Bureau city population estimates (Vintage 2023, `sub-est2023.csv`) and draws grouped bar charts comparing 2022 and 2023 populations for 4 to 6 similar-sized places.
2. **Computes ground truth by arithmetic.** The expected answer is the city with the most negative change (2023 minus 2022). No model is involved in this step.
3. **Varies only the colour.** Each case is drawn at four colour levels: clear (Delta E 50.6), close (11.9), very close (4.0) and extreme (2.1). Only the 2023 bar colour changes. The series order is randomised per case with a fixed seed, and it is the same across that case's four versions.
4. **Asks a vision model.** One fresh request per image. Only the chart and the question are sent. The model returns JSON with a city name.
5. **Grades and compares.** Grading is a deterministic string match with explicit aliases. The pipeline reports paired accuracy per colour level, net change in percentage points, transition counts, and an exact McNemar p-value.
6. **Writes the outputs.** A review sheet (CSV and HTML), a results file and a dashboard.

## Setup

Requires Python 3.12 on Windows, macOS or Linux.

```bash
python -m pip install matplotlib numpy pillow
```

Provide the API key in one of two ways:

- Environment variable `GEMINI_API_KEY`, or
- A `.env` file in the project folder containing `GEMINI_API_KEY=...`

The key is never written to any output. The pipeline uses the first of `GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` that it finds. Only Gemini is implemented.

The Census snapshot is included in `data/` with its SHA-256 and provenance in `data/source.json`. It is re-downloaded only if missing.

The model is `gemini-3.1-flash-lite` (set in `pipeline/config.py`). It runs on the free tier. Requests are sent one at a time. If the free quota runs out, the run records `api_error` for the affected requests and continues. Those requests are retried on the next run.

## Run commands

Run from the project folder.

```bash
# Pilot: 10 cases (40 requests). Generates tasks, calls the model, grades, reports, runs checks, builds the dashboard.
python run_pipeline.py --cases 10

# Scale-up: 60 cases. Reuses every recorded answer and sends only the missing requests.
python run_pipeline.py --cases 60

# Replay: rebuild every output from recorded responses. No API calls.
python run_pipeline.py --replay

# Replay a smaller set of cases (the first N of the manifest)
python run_pipeline.py --replay --cases 10

# Automated checks only
python -m unittest discover -s tests -t . -p "test_*.py" -v
```

Outputs:

| Path | Contents |
|---|---|
| `tasks/manifest.json`, `tasks/manifest.csv` | Case IDs, source values, expected answers, series order, colours, Delta E, seed |
| `tasks/images/` | Chart PNGs, three per case (4 levels) |
| `results/responses.jsonl` | Every raw model response, with status, timestamp and image hash |
| `results/grades.csv` | Per-request grading decision and reason |
| `results/results.json`, `results/results.md` | Aggregate statistics and the series-order breakdown |
| `results/review_sheet.csv`, `results/review_sheet.html` | Manual-check sheet. Every `manual_check` starts as `pending`. |
| `results/validation.json` | Automated check results |
| `results/dashboard/index.html` | Results dashboard (self-contained, hero images embedded) |
| `archive/v1/` | The first design, kept for comparison |

## Sample output (partial run: 10 of 60 cases)

From `results/results.md`:

```
PARTIAL RUN: 10 of 60 cases have a final answer at every level.

| Level      | Delta E (CIEDE2000) | Scored | Correct | Accuracy |
|------------|---------------------|--------|---------|----------|
| Clear      | 0 (baseline)        | 32     | 24      | 75.0%    |
| Close      | 11.87               | 32     | 20      | 62.5%    |
| Very close | 3.97                | 30     | 18      | 60.0%    |
| Extreme    | 2.15                | 25     | 14      | 56.0%    |

| Comparison      | Matched n | Clear acc | Variant acc | Net (pp) | Correct to incorrect | Incorrect to correct | C-to-I rate | McNemar p |
|-----------------|-----------|-----------|-------------|----------|----------------------|----------------------|-------------|-----------|
| Close vs Clear      | 19 | 78.95% | 63.16% | -15.79 | 3 | 0 | 20.0% | 0.25  |
| Very close vs Clear | 17 | 76.47% | 52.94% | -23.53 | 4 | 0 | 30.8% | 0.125 |
| Extreme vs Clear    | 17 | 70.59% | 52.94% | -17.65 | 3 | 0 | 25.0% | 0.25  |
```

The per-level and comparison numbers use every recorded answer, so they are not limited to the 10 complete cases. The series-order breakdown below uses only the 10 complete cases.

Series-order breakdown, 10 complete cases (partial):

| Level | Left bar | Scored | Correct | Accuracy | Wrong | Wrong = years-reversed |
|---|---|---|---|---|---|---|
| Clear | 2022 | 6 | 6 | 100.0% | 0 | 0 |
| Clear | 2023 | 4 | 2 | 50.0% | 2 | 2 |
| Close | 2022 | 6 | 6 | 100.0% | 0 | 0 |
| Close | 2023 | 4 | 0 | 0.0% | 4 | 3 |
| Very close | 2022 | 6 | 6 | 100.0% | 0 | 0 |
| Very close | 2023 | 4 | 0 | 0.0% | 4 | 4 |
| Extreme | 2022 | 6 | 6 | 100.0% | 0 | 0 |
| Extreme | 2023 | 4 | 0 | 0.0% | 4 | 4 |

"Wrong = years-reversed" counts wrong answers that name the city with the largest increase. That is the answer you would get if the two years were swapped.

With 10 complete cases, these numbers are too few to support a conclusion. The breakdown is shown to make the failure pattern visible.

## Validation evidence

`results/validation.json` records 18 automated checks. The last run passed all 18.

| # | Check | What it verifies |
|---|---|---|
| 1 | CIEDE2000 matches the published reference pair | Colour-difference maths matches Sharma et al. (2005), dE = 2.0425 |
| 2 | Palette levels hit targets and stay legible | Close, very close and extreme reach target Delta E; both series at least 3:1 contrast on white; levels step down |
| 3 | Census fields present and loader runs | The snapshot opens and contains every field the pipeline uses |
| 4 | Ground truth follows source values | Values match the Census file; answer is the unique most-negative change; every gap is above the readability threshold |
| 5 | Groups distinct, names unique per case | No repeated city groups; no duplicate display names within a case |
| 6 | Retry behaviour | HTTP 503 retried twice with backoff (2 s, 4 s), then recorded as `api_error` |
| 7 | Alias normalisation | "New York city", "NYC", "St. Louis" and "Saint Louis" grade as the intended places |
| 8 | Grade outcomes | Correct, wrong, refusal and unparseable are scored; API failures are excluded |
| 9 | Response parsing | Safety blocks are refusals; empty, truncated or non-JSON text is unparseable |
| 10 | Transition counts vs grades.csv | `results.json` transition counts equal a fresh recount from `grades.csv` |
| 11 | Net change reconciles | Net change equals (incorrect-to-correct minus correct-to-incorrect) / matched n |
| 12 | Deterministic rendering | Re-rendering a case gives pixel-identical output |
| 13 | Colour-only differences | Clear, close, very close and extreme images share a size; every differing pixel is a blend between the palette colours and the background |
| 14 | Series order shared across levels | Each case's left-bar series is identical in every colour version; only the 2023 colour changes |
| 15 | Series order from seed | Each case's left-bar series is recomputed from the seed; both orders occur |
| 16 | Years-reversed answer | The reversed answer is the city with the largest change and differs from the expected answer |
| 17 | Breakdown reconciles with grades.csv | The series-order breakdown equals a recount over complete cases; reversed matches never exceed wrong answers |
| 18 | Replay smoke test | `run_pipeline.py --replay --no-tests` completes and rewrites the outputs |

The count is 18 rather than 16 because checks 16 and 17 were added with the breakdown.

## Technical design

**Ground truth without AI.** Each case is a group of 4 to 6 places whose 2022 populations lie within ±15% of a random anchor, sampled with a fixed seed. The answer is the most negative change. A case is rejected if there is a tie, no decline, duplicate names, or a gap below 1.5% of the axis height, which is about 9 pixels at the plotted size. Of 753 candidate groups, 676 were rejected for the readability rule.

**Colour levels.** The 2022 series is fixed at dark blue (`#1f4e8c`). The 2023 colour starts at orange (`#d95f02`, Delta E 50.6 from the 2022 colour) and moves toward the 2022 colour in CIELAB until CIEDE2000 hits the target. The solver checks the measured value against the target. Both series keep at least 3:1 contrast on white.

**Series order (v2).** In v1, the 2022 bar was always on the left. Position therefore revealed the year, so the model could answer the question without using colour. v1 scored 100% at all levels on 10 cases, which showed colour made no difference. In v2 each case draws its left bar from a seeded choice (`random.Random("<seed>-order-<index>")`), and that choice is identical across the case's four colour versions. Position no longer carries year information, and the legend colour is the only reliable cue.

**Years-reversed answer.** Swapping the two years negates every change, so the answer after a swap is the city with the largest increase in the original data. Counting wrong answers that match this city shows whether the model is reading the years backwards.

**Grading.** Normalisation lowercases, folds accents, expands St./Ft., removes punctuation and trailing place designators (city, town, village, and so on), and applies explicit aliases (NYC, LA, SF, Philly, DC). Refusals and unparseable answers count as incorrect. API failures after two retries are excluded from scoring and reported.

**Statistics.** Comparisons are paired on matched cases. The correct-to-incorrect rate uses baseline-correct cases as its denominator. Net change uses all matched cases. The McNemar p-value is the exact two-sided binomial test on discordant pairs.

**Free-tier protocol.** One request at a time. Every answer is stored with its request ID, timestamp, image hash and raw text. The cache key includes a design version (`DESIGN_VERSION`), so v1 answers are never reused for v2 charts.

## Repository layout

```
run_pipeline.py          entry point: live, pilot, scale-up and replay modes
pipeline/config.py       settings: seed, levels, model, retries, free-tier concurrency
pipeline/census.py       dataset loading, ground truth, case generation
pipeline/colour.py       CIELAB, CIEDE2000, WCAG contrast, palette solving
pipeline/render.py       chart rendering
pipeline/vision.py       model client, parsing, retries, grading
pipeline/report.py       statistics, review sheet, results files, dashboard
pipeline/dashboard_template.py   dashboard HTML
tests/test_pipeline.py   automated checks
data/                    Census snapshot and provenance
archive/v1/              first design, kept for comparison
```

Built by Neeraj Kumar
