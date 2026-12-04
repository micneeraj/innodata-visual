# Results

**PARTIAL RUN:** 10 of 60 cases have a final answer at every level. All figures below cover only the answers recorded so far.

Cases: 60  |  Model: `gemini-3.1-flash-lite`  |  Temperature: 0

## Per level

| Level | Delta E (CIEDE2000) | Scored | Correct | Accuracy |
|---|---|---|---|---|
| Clear | 0 (baseline) | 32 | 24 | 75.0% |
| Close | 11.87 | 32 | 20 | 62.5% |
| Very close | 3.97 | 30 | 18 | 60.0% |
| Extreme | 2.15 | 25 | 14 | 56.0% |

## Paired comparisons (same matched cases)

| Comparison | Matched n | Clear acc | Variant acc | Net change (pp) | Correct to incorrect | Incorrect to correct | C-to-I rate | McNemar p |
|---|---|---|---|---|---|---|---|---|
| Close vs Clear | 19 | 78.95% | 63.16% | -15.79 | 3 | 0 | 20.0% | 0.25 |
| Very close vs Clear | 17 | 76.47% | 52.94% | -23.53 | 4 | 0 | 30.8% | 0.125 |
| Extreme vs Clear | 17 | 70.59% | 52.94% | -17.65 | 3 | 0 | 25.0% | 0.25 |

## By series order (left bar) (partial)

PARTIAL RUN: breakdown uses 10 of 60 cases with a final answer at every level.

| Level | Left bar | Scored | Correct | Accuracy | Wrong | Wrong = years-reversed answer |
|---|---|---|---|---|---|---|
| Clear | 2022 | 6 | 6 | 100.0% | 0 | 0 |
| Clear | 2023 | 4 | 2 | 50.0% | 2 | 2 |
| Close | 2022 | 6 | 6 | 100.0% | 0 | 0 |
| Close | 2023 | 4 | 0 | 0.0% | 4 | 3 |
| Very close | 2022 | 6 | 6 | 100.0% | 0 | 0 |
| Very close | 2023 | 4 | 0 | 0.0% | 4 | 4 |
| Extreme | 2022 | 6 | 6 | 100.0% | 0 | 0 |
| Extreme | 2023 | 4 | 0 | 0.0% | 4 | 4 |

Exclusions per comparison:

- Close vs Clear: {'clear: not_run': 27, 'close: not_run': 28, 'clear: api_error': 1}
- Very close vs Clear: {'clear: not_run': 27, 'very_close: not_run': 30, 'clear: api_error': 1}
- Extreme vs Clear: {'clear: not_run': 27, 'extreme: not_run': 35, 'clear: api_error': 1}
