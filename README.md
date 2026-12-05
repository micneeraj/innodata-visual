# Legend Blindness

A Visual Task Factory that shows vision AI reads bar position, not the legend.

**Demo video:** https://youtu.be/vDTUlTPeT3I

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

`results/validation.json` records 23 automated checks, which are the 23 unit tests in `tests/`. The final run passed 23 of 23. Each check is run by `run_pipeline.py` on the recorded data, so the table below is generated from that file.

| # | Result | Check |
|---|---|---|
| 1 | PASS | Left-bar split equals a fresh recount from grades.csv over complete cases; reversed matches never exceed wrong answers. |
| 2 | PASS | The years-reversed answer is the city with the largest change; it differs from the expected answer. |
| 3 | PASS | CIEDE2000 agrees with the published Sharma et al. (2005) test pair 1 (dE = 2.0425). |
| 4 | PASS | Close and very-close palettes reach their target dE; both series keep 3:1 contrast on white. |
| 5 | PASS | For every case: values match the Census file, the answer is the most negative change, it is unique, |
| 6 | PASS | The Census snapshot opens and contains every field the pipeline uses. |
| 7 | PASS | Regenerate cases from the Census file with the generator itself; the expected answer must be the |
| 8 | PASS | Each case is a different group of cities, and display names are unique inside each case. |
| 9 | PASS | Transient HTTP errors are retried twice with backoff, then recorded as api_error. |
| 10 | PASS | 'New York city', 'NYC', 'St. Louis' and 'Saint Louis' are graded as the same place. |
| 11 | PASS | Correct, wrong, refusal and unparseable are scored; API failures are excluded. |
| 12 | PASS | Safety blocks are refusals; empty, truncated or non-JSON text is unparseable; valid JSON is ok. |
| 13 | PASS | Run report.comparison on the recorded grades; every variant must reconcile. |
| 14 | PASS | Transition counts in results.json equal a fresh count from grades.csv. |
| 15 | PASS | Net change equals (incorrect-to-correct minus correct-to-incorrect) / matched n, and the |
| 16 | PASS | Re-render clear and close from the case data with the current renderer. The set of non-background |
| 17 | PASS | Re-rendering a case gives pixel-identical output. |
| 18 | PASS | Clear, close and very-close images have identical size, and every differing pixel sits on a blend between |
| 19 | PASS | Every colour version of a case shares one left-bar series; only the 2023 colour differs. |
| 20 | PASS | Each case's left-bar series is recomputed from the seed and both orders occur. |
| 21 | PASS | `run_pipeline.py --replay --no-tests` completes and rewrites the outputs from recorded responses. |
| 22 | PASS | For each order and colour level, scored + api_error + not_run equals the planned 30 requests. |
| 23 | PASS | Original and swapped images of each pilot case differ only at bar pixels, at both colour levels. |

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

## Technical explanation: model, variation, assumptions

**Track.** Track 2, Visual Problem & Model Evaluation. The Track 1 Harbor validation matrix (nop and oracle runs) does not apply to this track.

**Model choice.** `gemini-3.1-flash-lite` on the free tier, called through the REST `generateContent` endpoint with no SDK. Temperature 0, JSON output with a response schema, 256 output tokens. The model ID is recorded with every answer, and answers from other settings are never mixed in.

**Variation strategy.** Three axes, each with its own purpose:
1. Colour level per case: clear (ΔE 50.6), close (11.9), very close (4.0), extreme (2.1). Only the 2023 colour changes.
2. Left-bar year per case: chosen by a fixed seed and identical across that case's colour levels, so position does not reveal the year.
3. Order-swap test: the same chart in both year orders at two colour levels, three fresh runs each. This is kept separate from the main benchmark.

**Assumptions.** The model sees the image and the question only. Ground truth is correct only if the Census values and the arithmetic are correct, and the validation checks confirm both against the source file. Results describe this model, this prompt and this free-tier configuration. They do not generalise to other models without re-running. Colour differences are measured in CIEDE2000, which is a perceptual approximation, not a guarantee of human discriminability; the very close and extreme levels are treated as position-bias tests for that reason.

**Reused components.** US Census Bureau `sub-est2023.csv` (source data, not modified); matplotlib (rendering); Pillow and numpy (pixel checks); Chart.js 4.4.1 (dashboard charts); Playwright with Chrome (dashboard screenshot, video recording, deck PDF); edge-tts (narration); ffmpeg (video mixing); Python `unittest` (tests); Docker (replay reproduction). The CIEDE2000 implementation is our own, verified against the published Sharma et al. (2005) test pair, which gives 2.0425.

**Failure cases and manual fixes.** These are part of the record, not hidden:
- First pilot gave 100% at every colour level. Position revealed the year. Fixed by the seeded left-bar year (design v2) and the extreme level. The v1 pilot is archived in `archive/v1/`.
- `gemini-2.5-flash` returned HTTP 404 (no longer available to new users). The model was switched, and the 404 records are kept in `results/failed_attempts_gemini-2.5-flash_404.jsonl`.
- A thinking setting caused HTTP 400 on flash-lite. Removed.
- Free-tier quota (HTTP 429) stopped runs several times. Each run stopped at the first 429, reported the remaining requests, and resumed from the cache.
- The years-reversed rule was corrected to the largest increase, not the largest absolute change, and its test was added.
- Manual review marks were being reset on every rebuild. Fixed: rebuilds keep existing marks, and the 10 pilot cases are verified by hand.
- Summary counts mixed v1 and v2 answers in early notes. Those counts were wrong and are corrected in "Earlier counts" above.

## Mutation testing

Each rule was broken on purpose, one at a time, and a named test was checked to fail. After each break the file was restored byte-for-byte, and the full suite was run again. Script: `submission/mutation_test.py`. Raw results: `submission/build/mutation_results.json`.

| Rule broken | Test that caught it | Restored result |
|---|---|---|
| Grader: exact normalised match replaced by substring match | `GradingTests.test_grade_outcomes` | File identical; suite passes |
| Ground truth: expected answer is the largest decline, not the smallest | `DatasetAndCaseTests.test_generated_cases_pick_most_negative_change` | File identical; suite passes |
| Years-reversed answer: largest decline instead of largest increase | `BreakdownTests.test_reversed_answer_is_largest_change` | File identical; suite passes |
| Colour-only check: bar width changes with colour | `RenderInvarianceTests.test_fresh_render_changes_only_colour` (and `test_rendering_is_deterministic`) | File identical; suite passes |
| Transition reconciliation: correct-to-incorrect and incorrect-to-correct swapped | `ReconciliationTests.test_comparison_code_reconciles_for_recorded_grades` | File identical; suite passes |

Five of five rules are caught. Three of the tests were strengthened during this exercise, because the first versions read stored outputs and so could not see changes to the code that produces them: the grader now rejects answers that only contain the expected name, the ground truth is recomputed by the generator, and the renderer is re-run from case data. One harness problem was found and fixed as well: a restore within the same second as a mutation could leave a stale bytecode cache, so the harness now disables bytecode writing and clears caches after each restore.

## Run with Docker

The image reproduces the results from the recorded answers in replay mode. It needs no Gemini key and reads none: `.env` is excluded from the build.

```bash
docker build -t legend-blindness .
docker run --name lb legend-blindness          # replays the main run and the order-swap test, then runs the checks
docker cp lb:/app/results ./results_from_docker
docker rm lb
```

Verified from a fresh clone of the public repository, with no key set in the container environment, exit code 0. Comparison with the committed results: all JSON outputs match apart from timestamps; the Markdown and review sheet match after line endings are normalised (the Windows checkout uses CRLF, the Linux container LF); the dashboard matches after masking timestamps and the PNG encoding of the embedded swap images. The 40 swap-test images are pixel-identical to the committed ones; only the PNG encoding bytes differ, because the Linux build of matplotlib writes different PNG bytes.

## Submission files

- `submission/Legend_Blindness_Demo.mp4`: 2:33 walkthrough, fully automated (edge-tts narration, Playwright recording of the real dashboard and scene pages, ffmpeg mixing). Built by `submission/build_video.py`.
- `submission/Legend_Blindness_Deck.pdf`: 10-slide solution deck. Built by `submission/build_deck.py`, with every number read from the results files.
- `submission/build/mutation_results.json`: raw mutation results.
- `Dockerfile`, `requirements.txt`, `.dockerignore`: reproduction environment.
