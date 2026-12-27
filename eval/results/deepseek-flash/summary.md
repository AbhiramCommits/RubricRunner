# RubricRunner evaluation

Provider: deepseek, deepseek-flash. Reference: 12 essays scored by an AI model, not by a teacher.

### Exact match

| Prompt | Thesis | Evidence | Organization | Mechanics |
|---|---|---|---|---|
| `v1_basic` | 25% | 17% | 8% | 25% |
| `v2_criterion_anchored` | 42% | 31% | 8% | 42% |
| `v3_stricter_anchors` | 42% | 39% | 42% | 67% |

### Within 1 point

| Prompt | Thesis | Evidence | Organization | Mechanics |
|---|---|---|---|---|
| `v1_basic` | 81% | 81% | 72% | 58% |
| `v2_criterion_anchored` | 83% | 75% | 72% | 92% |
| `v3_stricter_anchors` | 83% | 78% | 100% | 100% |

### Mean absolute error

| Prompt | Thesis | Evidence | Organization | Mechanics |
|---|---|---|---|---|
| `v1_basic` | 0.85 | 0.92 | 1.06 | 0.92 |
| `v2_criterion_anchored` | 0.75 | 1.01 | 1.03 | 0.67 |
| `v3_stricter_anchors` | 0.75 | 0.89 | 0.58 | 0.33 |

### All criteria

| Prompt | Graded | Criterion error | Total error | Total bias | Spearman | Rejected outputs | Scores that changed between repeats | Sent to review | Sent to review and off by more than 1 |
|---|---|---|---|---|---|---|---|---|---|
| `v1_basic` | 36 | 0.93 | 2.60 | +2.35 | 0.973 | 0 of 36 | 4 of 48 | 25% | 67% |
| `v2_criterion_anchored` | 36 | 0.86 | 1.71 | +1.26 | 0.975 | 9 of 45 | 4 of 48 | 25% | 0% |
| `v3_stricter_anchors` | 36 | 0.64 | 1.28 | -0.22 | 0.983 | 1 of 37 | 8 of 48 | 14% | 0% |

### Speed and cost

| Prompt | Median time | Longest time | Cost per 1,000 essays |
|---|---|---|---|
| `v1_basic` | 3.0 s | 5.9 s | $0.34 |
| `v2_criterion_anchored` | 2.5 s | 8.7 s | $0.44 |
| `v3_stricter_anchors` | 2.5 s | 4.4 s | $0.41 |
