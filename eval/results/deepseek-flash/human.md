# Compared with my own scores

| Scored by | Graded | Criterion error | Total error | Total bias | Spearman |
|---|---|---|---|---|---|
| AI reference | 12 | 0.69 | 1.25 | -1.08 | 0.984 |
| `v1_basic` | 36 | 0.40 | 1.35 | +1.26 | 0.992 |
| `v2_criterion_anchored` | 36 | 0.45 | 0.96 | +0.18 | 0.984 |
| `v3_stricter_anchors` | 36 | 0.65 | 1.42 | -1.31 | 0.981 |

Mean error per criterion:

| Scored by | Thesis | Evidence | Organization | Mechanics |
|---|---|---|---|---|
| AI reference | 0.58 | 0.75 | 0.92 | 0.50 |
| `v1_basic` | 0.43 | 0.44 | 0.31 | 0.42 |
| `v2_criterion_anchored` | 0.50 | 0.43 | 0.50 | 0.39 |
| `v3_stricter_anchors` | 0.50 | 0.42 | 0.83 | 0.83 |

Grades more than 2 points from mine, and not sent to review:

- `v1_basic`: 3 of 9
- `v2_criterion_anchored`: 4 of 4
- `v3_stricter_anchors`: 5 of 5
