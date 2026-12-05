# Results

Cases: 60  |  Model: `gemini-3.1-flash-lite`  |  Temperature: 0

## Per level

| Level | Delta E (CIEDE2000) | Scored | Correct | Accuracy |
|---|---|---|---|---|
| Clear | 0 (baseline) | 60 | 43 | 71.7% |
| Close | 11.87 | 60 | 35 | 58.3% |
| Very close | 3.97 | 60 | 35 | 58.3% |
| Extreme | 2.15 | 60 | 35 | 58.3% |

## Paired comparisons (same matched cases)

| Comparison | Matched n | Clear acc | Variant acc | Net change (pp) | Correct to incorrect | Incorrect to correct | C-to-I rate | McNemar p |
|---|---|---|---|---|---|---|---|---|
| Close vs Clear | 60 | 71.67% | 58.33% | -13.33 | 8 | 0 | 18.6% | 0.0078 |
| Very close vs Clear | 60 | 71.67% | 58.33% | -13.33 | 8 | 0 | 18.6% | 0.0078 |
| Extreme vs Clear | 60 | 71.67% | 58.33% | -13.33 | 8 | 0 | 18.6% | 0.0078 |

## By series order (left bar)



| Level | Left bar | Scored | Correct | Accuracy | Wrong | Wrong = years-reversed answer |
|---|---|---|---|---|---|---|
| Clear | 2022 | 35 | 35 | 100.0% | 0 | 0 |
| Clear | 2023 | 25 | 8 | 32.0% | 17 | 12 |
| Close | 2022 | 35 | 35 | 100.0% | 0 | 0 |
| Close | 2023 | 25 | 0 | 0.0% | 25 | 22 |
| Very close | 2022 | 35 | 35 | 100.0% | 0 | 0 |
| Very close | 2023 | 25 | 0 | 0.0% | 25 | 23 |
| Extreme | 2022 | 35 | 35 | 100.0% | 0 | 0 |
| Extreme | 2023 | 25 | 0 | 0.0% | 25 | 23 |

Exclusions per comparison:

- Close vs Clear: none
- Very close vs Clear: none
- Extreme vs Clear: none
