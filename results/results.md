# Results

Cases: 10  |  Model: `gemini-3.1-flash-lite`  |  Temperature: 0

## Per level

| Level | Delta E (CIEDE2000) | Scored | Correct | Accuracy |
|---|---|---|---|---|
| Clear | 0 (baseline) | 10 | 8 | 80.0% |
| Close | 11.87 | 10 | 6 | 60.0% |
| Very close | 3.97 | 10 | 6 | 60.0% |
| Extreme | 2.15 | 10 | 6 | 60.0% |

## Paired comparisons (same matched cases)

| Comparison | Matched n | Clear acc | Variant acc | Net change (pp) | Correct to incorrect | Incorrect to correct | C-to-I rate | McNemar p |
|---|---|---|---|---|---|---|---|---|
| Close vs Clear | 10 | 80.0% | 60.0% | -20.00 | 2 | 0 | 25.0% | 0.5 |
| Very close vs Clear | 10 | 80.0% | 60.0% | -20.00 | 2 | 0 | 25.0% | 0.5 |
| Extreme vs Clear | 10 | 80.0% | 60.0% | -20.00 | 2 | 0 | 25.0% | 0.5 |

Exclusions per comparison:

- Close vs Clear: none
- Very close vs Clear: none
- Extreme vs Clear: none
