# RubricRunner evaluation

Provider: mock, mock. Reference: 12 essays scored by an AI model, not by a teacher.

### Exact match

| Prompt | Thesis | Evidence | Organization | Mechanics |
|---|---|---|---|---|
| `v1_basic` | 17% | 0% | 33% | 42% |
| `v2_criterion_anchored` | 33% | 17% | 25% | 42% |
| `v3_stricter_anchors` | 33% | 17% | 25% | 42% |

### Within 1 point

| Prompt | Thesis | Evidence | Organization | Mechanics |
|---|---|---|---|---|
| `v1_basic` | 58% | 25% | 92% | 100% |
| `v2_criterion_anchored` | 58% | 50% | 83% | 92% |
| `v3_stricter_anchors` | 58% | 50% | 83% | 92% |

### Mean absolute error

| Prompt | Thesis | Evidence | Organization | Mechanics |
|---|---|---|---|---|
| `v1_basic` | 1.50 | 2.17 | 0.75 | 0.58 |
| `v2_criterion_anchored` | 1.17 | 1.50 | 0.92 | 0.67 |
| `v3_stricter_anchors` | 1.17 | 1.50 | 0.92 | 0.67 |

### All criteria

| Prompt | Graded | Criterion error | Total error | Total bias | Spearman | Rejected outputs | Scores that changed between repeats | Sent to review | Sent to review and off by more than 1 |
|---|---|---|---|---|---|---|---|---|---|
| `v1_basic` | 12 | 1.25 | 4.00 | -3.50 | 0.918 | 0 of 12 | 0 of 48 | 92% | 91% |
| `v2_criterion_anchored` | 12 | 1.06 | 2.08 | -0.92 | 0.894 | 0 of 12 | 0 of 48 | 50% | 50% |
| `v3_stricter_anchors` | 12 | 1.06 | 2.08 | -0.92 | 0.894 | 0 of 12 | 0 of 48 | 50% | 50% |
