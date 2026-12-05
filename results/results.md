# Results

**PARTIAL RUN:** 34 of 60 cases have a final answer at every level. All figures below cover only the answers recorded so far.

Cases: 60  |  Model: `gemini-3.1-flash-lite`  |  Temperature: 0

## Per level

| Level | Delta E (CIEDE2000) | Scored | Correct | Accuracy |
|---|---|---|---|---|
| Clear | 0 (baseline) | 52 | 36 | 69.2% |
| Close | 11.87 | 52 | 32 | 61.5% |
| Very close | 3.97 | 51 | 29 | 56.9% |
| Extreme | 2.15 | 54 | 33 | 61.1% |

## Paired comparisons (same matched cases)

| Comparison | Matched n | Clear acc | Variant acc | Net change (pp) | Correct to incorrect | Incorrect to correct | C-to-I rate | McNemar p |
|---|---|---|---|---|---|---|---|---|
| Close vs Clear | 44 | 72.73% | 61.36% | -11.36 | 5 | 0 | 15.6% | 0.0625 |
| Very close vs Clear | 45 | 68.89% | 55.56% | -13.33 | 6 | 0 | 19.4% | 0.0312 |
| Extreme vs Clear | 46 | 73.91% | 60.87% | -13.04 | 6 | 0 | 17.6% | 0.0312 |

## By series order (left bar) (partial)

PARTIAL RUN: breakdown uses 34 of 60 cases with a final answer at every level.

| Level | Left bar | Scored | Correct | Accuracy | Wrong | Wrong = years-reversed answer |
|---|---|---|---|---|---|---|
| Clear | 2022 | 21 | 21 | 100.0% | 0 | 0 |
| Clear | 2023 | 13 | 5 | 38.5% | 8 | 6 |
| Close | 2022 | 21 | 21 | 100.0% | 0 | 0 |
| Close | 2023 | 13 | 0 | 0.0% | 13 | 11 |
| Very close | 2022 | 21 | 21 | 100.0% | 0 | 0 |
| Very close | 2023 | 13 | 0 | 0.0% | 13 | 12 |
| Extreme | 2022 | 21 | 21 | 100.0% | 0 | 0 |
| Extreme | 2023 | 13 | 0 | 0.0% | 13 | 12 |

Exclusions per comparison:

- Close vs Clear: {'close: not_run': 8, 'clear: not_run': 7, 'clear: api_error': 1}
- Very close vs Clear: {'very_close: not_run': 9, 'clear: not_run': 7, 'clear: api_error': 1}
- Extreme vs Clear: {'extreme: not_run': 6, 'clear: not_run': 7, 'clear: api_error': 1}
