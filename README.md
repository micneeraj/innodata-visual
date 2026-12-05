# Legend Blindness

A Visual Task Factory that shows vision AI reads bar position, not the legend.

## Colour gap and chart reading

Innodata AI Hackathon 2026, Visual Task Factory track.

**Research question:** When the data and question stay fixed, how does reducing the colour difference between two chart series affect a vision model's accuracy?

## Headline

With clearly distinguishable colours (Close, CIEDE2000 Delta E 11.9) and 2023 on the left bar, the model was right in **0 of 25** cases in the final 60-case run.

Across all 60 cases, the model was right in every case where 2022 was on the left bar, at every colour level. Accuracy only fell when 2023 was on the left, and most of those wrong answers name the city that the "left bar = 2022" reading would produce.

## How to read the tests

Two kinds of test are run, and they answer different questions:

- **Accuracy tests (Clear, Close).** Colours are humanly distinguishable (Delta E 50.6 and 11.9). Here the question is whether the model reads the chart correctly.
- **Position-bias tests (Very close, Extreme).** Delta E is 4.0 and 2.1, which is below the threshold where two series are humanly distinguishable (about 5). The question is not answerable from the image. The model defaults to "left bar = 2022", so the result shows position bias, not colour reading.

## What it does

1. **Builds real charts.** It reads the US Census Bureau city population estimates (Vintage 2023, `sub-est2023.csv`) and draws grouped bar charts comparing 2022 and 2023 populations for 4 to 6 similar-sized places.
2. **Computes ground truth by arithmetic.** The expected answer is the city with the most negative change (2023 minus 2022). No model is involved in this step.
3. **Varies only the colour and the series order.** Each case is drawn at four colour levels: clear, close, very close and extreme. Only the 2023 bar colour changes between levels. The left-bar series is chosen per case with a fixed seed and is the same across that case's four versions.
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

The model is `gemini-3.1-flash-lite`, set in `pipeline/config.py`, and the run uses the free tier. Requests are sent one at a time. If the free quota runs out, the run records `api_error` for the affected requests and continues. Those requests are retried on the next run.

## Run commands

Run from the project folder.

```bash
# Pilot: 10 cases (40 requests). Generates tasks, calls the model, grades, reports, runs checks, builds the dashboard.
python run_pipeline.py --cases 10

# Full run: 60 cases (240 requests). Reuses every recorded answer and sends only the missing requests.
python run_pipeline.py --cases 60

# Replay: rebuild every output from recorded responses. No API calls.
python run_pipeline.py --replay --cases 60

# Automated checks only
python -m unittest discover -s tests -t . -p "test_*.py" -v
```

Outputs:

| Path | Contents |
|---|---|
| `tasks/manifest.json`, `tasks/manifest.csv` | Case IDs, source values, expected answers, series order, colours, Delta E, seed |
| `tasks/images/` | Chart PNGs, four per case |
| `results/responses.jsonl` | Every raw model response, with status, timestamp and image hash |
| `results/grades.csv` | Per-request grading decision and reason |
| `results/results.json`, `results/results.md` | Aggregate statistics and the series-order breakdown |
| `results/review_sheet.csv`, `results/review_sheet.html` | Manual-check sheet. Every `manual_check` starts as `pending`. |
| `results/validation.json` | Automated check results |
| `results/dashboard/index.html` | Results dashboard (self-contained, hero images embedded) |
| `archive/v1/` | The first design, kept for comparison |

## Results (60 cases, final)

Every case has a final answer at every level (240 of 240 requests).

| Level | Test | Delta E (CIEDE2000) | Correct | Accuracy |
|---|---|---|---|---|
| Clear | Accuracy (baseline) | 50.6 | 43 / 60 | 71.7% |
| Close | Accuracy | 11.9 | 35 / 60 | 58.3% |
| Very close | Position bias | 4.0 | 35 / 60 | 58.3% |
| Extreme | Position bias | 2.1 | 35 / 60 | 58.3% |

Paired comparisons against clear, on the same 60 cases:

| Comparison | Test | Clear acc | Variant acc | Net (pp) | Correct to incorrect | Incorrect to correct | C-to-I rate | McNemar p |
|---|---|---|---|---|---|---|---|---|
| Close vs clear | Accuracy | 71.7% | 58.3% | −13.3 | 8 | 0 | 18.6% | 0.0078 |
| Very close vs clear | Position bias | 71.7% | 58.3% | −13.3 | 8 | 0 | 18.6% | 0.0078 |
| Extreme vs clear | Position bias | 71.7% | 58.3% | −13.3 | 8 | 0 | 18.6% | 0.0078 |

### Series-order breakdown

| Level | Test | Left bar | Correct | Accuracy | Wrong | Wrong = years-reversed |
|---|---|---|---|---|---|---|
| Clear | Accuracy | 2022 | 35 / 35 | 100% | 0 | 0 |
| Clear | Accuracy | 2023 | 8 / 25 | 32% | 17 | 12 |
| Close | Accuracy | 2022 | 35 / 35 | 100% | 0 | 0 |
| Close | Accuracy | 2023 | 0 / 25 | 0% | 25 | 22 |
| Very close | Position bias | 2022 | 35 / 35 | 100% | 0 | 0 |
| Very close | Position bias | 2023 | 0 / 25 | 0% | 25 | 23 |
| Extreme | Position bias | 2022 | 35 / 35 | 100% | 0 | 0 |
| Extreme | Position bias | 2023 | 0 / 25 | 0% | 25 | 23 |

"Wrong = years-reversed" counts wrong answers that name the city with the largest increase. If the model reads the left bar as 2022 when it is actually 2023, the decline it computes is the reverse of the true one, so it names exactly that city.

**What this shows.** At Close (distinguishable colours), 2023 on the left gives 0 of 25 correct, and 22 of the 25 wrong answers are the years-reversed city. At Very close and Extreme, 23 of the 25 wrong answers are that city. This matches the "left bar = 2022" default, although it does not prove it.

**What it does not show.** The 2022-left results are perfect at every level, so the sample offers no case where 2023 on the left was read correctly under near-identical colours. The 25 cases per order come from one run on one model, with no repeat runs and no significance test beyond the McNemar p-value on the paired comparisons.

## Validation evidence

`results/validation.json` records 18 automated checks. The final run passed all 18.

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
| 13 | Colour-only differences | All levels share a size; every differing pixel is a blend between the palette colours and the background |
| 14 | Series order shared across levels | Each case's left-bar series is identical in every colour version; only the 2023 colour changes |
| 15 | Series order from seed | Each case's left-bar series is recomputed from the seed; both orders occur |
| 16 | Years-reversed answer | The reversed answer is the city with the largest change and differs from the expected answer |
| 17 | Breakdown reconciles with grades.csv | The series-order breakdown equals a recount over complete cases; reversed matches never exceed wrong answers |
| 18 | Replay smoke test | `run_pipeline.py --replay --no-tests` completes and rewrites the outputs |

The count is 18 rather than 16 because checks 16 and 17 were added with the breakdown.

## Technical design

**Ground truth without AI.** Each case is a group of 4 to 6 places whose 2022 populations lie within ±15% of a random anchor, sampled with a fixed seed. The answer is the most negative change. A case is rejected if there is a tie, no decline, duplicate names, or a gap below 1.5% of the axis height, which is about 9 pixels at the plotted size. Of 753 candidate groups, 676 were rejected for the readability rule.

**Colour levels.** The 2022 series is fixed at dark blue (`#1f4e8c`). The 2023 colour starts at orange (`#d95f02`, Delta E 50.6 from the 2022 colour) and moves toward the 2022 colour in CIELAB until CIEDE2000 hits the target (11.9, 4.0 and 2.1 measured). Both series keep at least 3:1 contrast on white.

**Series order.** In v1, the 2022 bar was always on the left. Position therefore revealed the year, so the model could answer without using colour. v1 scored 100% at all levels on its 10-case pilot, which showed colour made no difference. In v2, each case draws its left bar from a seeded choice (`random.Random("<seed>-order-<index>")`), identical across that case's four colour versions. Position no longer carries year information, and the legend colour is the only cue.

**Years-reversed answer.** Swapping the two years negates every change, so the answer after a swap is the city with the largest increase in the original data.

**Grading.** Normalisation lowercases, folds accents, expands St./Ft., removes punctuation and trailing place designators (city, town, village, and so on), and applies explicit aliases (NYC, LA, SF, Philly, DC). Refusals and unparseable answers count as incorrect. API failures after two retries are excluded from scoring and reported.

**Statistics.** Comparisons are paired on matched cases. The correct-to-incorrect rate uses baseline-correct cases as its denominator. Net change uses all matched cases. The McNemar p-value is the exact two-sided binomial test on discordant pairs.

**Free-tier protocol.** One request at a time. Every answer is stored with its request ID, timestamp, image hash and raw text. The cache key includes a design version (`DESIGN_VERSION`) and the model, so answers from v1 or another model are never reused.

**Earlier counts.** Intermediate partial-run counts in the commit history (for example "130 recorded" and "216 recorded") included superseded v1-design answers and were wrong. The current design had 209 `ok` answers when the run stopped, and the final run completed all 240.

## Repository layout

```
run_pipeline.py                  entry point: live, pilot, full and replay modes
pipeline/config.py               settings: seed, levels, model, retries, free-tier concurrency
pipeline/census.py               dataset loading, ground truth, case generation
pipeline/colour.py               CIELAB, CIEDE2000, WCAG contrast, palette solving
pipeline/render.py               chart rendering
pipeline/vision.py               model client, parsing, retries, grading
pipeline/report.py               statistics, review sheet, results files, dashboard
pipeline/dashboard_template.py   dashboard HTML
tests/test_pipeline.py           automated checks
data/                            Census snapshot and provenance
archive/v1/                      first design, kept for comparison
```

Built by Neeraj Kumar

## Main-run headline numbers (explicit)

Clear to close: accuracy 71.7% to 58.3% (−13.3 pp) on 60 paired cases (240 charts). 8 of 43 baseline-correct answers became incorrect (18.6%); 0 incorrect answers became correct; McNemar p = 0.0078. With close colours and 2023 on the left, 22 of 25 wrong answers matched the years-reversed result.

## Recommendation

When a chart's series differ only by colour, test the model with the series order swapped and the colours changed before trusting its answer.

## Order-swap test (separate experiment)

The same charts in both year orders, at Clear and Close colours only, three fresh requests per image, free tier, one request at a time. Run with `python run_swap_test.py`, or `python run_swap_test.py --replay` to summarise recorded answers without API calls. It has its own image folder (`tasks/swap_images/`), its own response cache (`results/swap_test/responses.jsonl`) and its own summary (`results/swap_test/summary.json`). The main 60-case results are unchanged.

Status: complete. All 120 requests are recorded (120 ok, no errors). Each image was run 3 times. Florence anchor (VTF-005, verified answer: Florence): original order at clear gives Florence three times; original order at close gives Millbrae three times; swapped order gives Florence three times at both colours.
