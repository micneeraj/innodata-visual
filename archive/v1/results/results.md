# Results

Cases: 10  |  Model: `gemini-3.1-flash-lite`  |  Temperature: 0

## Per level

| Level | Delta E (CIEDE2000) | Scored | Correct | Accuracy |
|---|---|---|---|---|
| Clear | 0 (baseline) | 10 | 10 | 100.0% |
| Close | 11.87 | 10 | 10 | 100.0% |
| Very close | 3.97 | 10 | 10 | 100.0% |

## Paired comparisons (same matched cases)

| Comparison | Matched n | Clear acc | Variant acc | Net change (pp) | Correct to incorrect | Incorrect to correct | C-to-I rate | McNemar p |
|---|---|---|---|---|---|---|---|---|
| Close vs Clear | 10 | 100.0% | 100.0% | +0.00 | 0 | 0 | 0.0% | 1.0 |
| Very close vs Clear | 10 | 100.0% | 100.0% | +0.00 | 0 | 0 | 0.0% | 1.0 |

Exclusions per comparison:

- Close vs Clear: none
- Very close vs Clear: none
