# RubricRunner

RubricRunner helps a teacher grade a class set of essays with an LLM. The model proposes a score and a reason for
each rubric criterion, and flags the scores it is unsure about. Nothing reaches a student until it passes the review
rules and is published, and every published grade can be traced to the model output and prompt behind it.

The model runs on DeepSeek's API. Everything else runs on a laptop.

## Results

I graded 12 essays with `deepseek-flash`, three times per prompt version, and compared the grades with two references.

### Compared with my own scores

I scored the 12 essays myself, in random order, on a page that showed no names and no other scores.

| Scored by | Graded | Criterion error | Total error | Total bias | Spearman |
|---|---|---|---|---|---|
| AI reference | 12 | 0.69 | 1.25 | -1.08 | 0.984 |
| `v1_basic` | 36 | 0.40 | 1.35 | +1.26 | 0.992 |
| `v2_criterion_anchored` | 36 | 0.45 | 0.96 | +0.18 | 0.984 |
| `v3_stricter_anchors` | 36 | 0.65 | 1.42 | -1.31 | 0.981 |

Errors are in points. A total has 25 points, and a positive bias means more generous than I was. Spearman compares the
order of the essays, and 1 is the same order.

`v2_criterion_anchored` came closest to my totals, and the app uses it by default. `v1_basic` is slightly closer per
criterion, but its errors add up because it is almost always too generous. I had written v3 to fix disagreements with
the AI reference below. That reference is stricter than I am, so v3 moved closer to it and further from me.

Mean error per criterion (Evidence has 10 points, the others 5):

| Scored by | Thesis | Evidence | Organization | Mechanics |
|---|---|---|---|---|
| AI reference | 0.58 | 0.75 | 0.92 | 0.50 |
| `v1_basic` | 0.43 | 0.44 | 0.31 | 0.42 |
| `v2_criterion_anchored` | 0.50 | 0.43 | 0.50 | 0.39 |
| `v3_stricter_anchors` | 0.50 | 0.42 | 0.83 | 0.83 |

### Compared with an AI reference

An AI model wrote this reference, so the table shows how closely two models agree.

| Prompt | Graded | Criterion error | Total error | Total bias | Spearman | Rejected outputs | Scores that changed between repeats | Sent to review | Sent to review and off by more than 1 |
|---|---|---|---|---|---|---|---|---|---|
| `v1_basic` | 36 | 0.93 | 2.60 | +2.35 | 0.973 | 0 of 36 | 4 of 48 | 25% | 67% |
| `v2_criterion_anchored` | 36 | 0.86 | 1.71 | +1.26 | 0.975 | 9 of 45 | 4 of 48 | 25% | 0% |
| `v3_stricter_anchors` | 36 | 0.64 | 1.28 | -0.22 | 0.983 | 1 of 37 | 8 of 48 | 14% | 0% |

Mean error per criterion:

| Prompt | Thesis | Evidence | Organization | Mechanics |
|---|---|---|---|---|
| `v1_basic` | 0.85 | 0.92 | 1.06 | 0.92 |
| `v2_criterion_anchored` | 0.75 | 1.01 | 1.03 | 0.67 |
| `v3_stricter_anchors` | 0.75 | 0.89 | 0.58 | 0.33 |

| Prompt | Median time | Longest time | Cost per 1,000 essays |
|---|---|---|---|
| `v1_basic` | 3.0 s | 5.9 s | $0.34 |
| `v2_criterion_anchored` | 2.5 s | 8.7 s | $0.44 |
| `v3_stricter_anchors` | 2.5 s | 4.4 s | $0.41 |

With every prompt, the model puts the essays in almost the same order as both references. What changes is how strict it
is. The files in `eval/results/deepseek-flash/` hold every score, reason and rejected output, and `eval/data/` holds
both references.

### Where the model and the reference disagreed

I went through the v2 disagreements and wrote v3 from them.

| Group | Example | v3 |
|---|---|---|
| Rubric too vague for Organization | Essay S08 lists "First, Second, Third" and gets 5 of 5; the reference says 3 | new level for complete but formulaic essays |
| Rubric too vague for Mechanics | plain sentences without errors get 5 of 5; the reference says 3 | new levels for sentence variety |
| Invalid output | the same criterion listed twice, so the validator rejected it | the prompt names the four criteria in order |
| Reference is doubtful | S17 is about basketball, yet the reference gives 2 points for evidence | nothing changed |

v3 was written and tested on the same 12 essays, so part of its gain may not carry over to new essays.

### Mock provider (self-test)

`MockProvider` is a set of fixed rules that stands in for a model in the tests. CI checks that it still produces the
files in `eval/results/mock/`. Its scores say nothing about a real model.

With it, a batch of 24 essays finished without failures. In a second run I made two essays fail, and the run ended as
`partial` with the other 22 graded.

## Validated and not validated

Validated:
- Live grading with DeepSeek, including retries after invalid output.
- The API, grading queue and database, by tests in CI.
- Grading, editing, publishing and the history page, by one browser test in CI. It uses the mock provider.

Not validated:
- Agreement with a teacher. My scores are one person's opinion.
- Claude and OpenAI models. The code supports them, but I have not run them.
- Other assignments or rubrics.

## How it works

```text
┌───────────────────────────────────────────────────────────────┐
│ Browser                                                       │
│  Next.js 15 App Router (port 3000)                            │
│   • server components read through apiFetch (no client fetch) │
│   • server actions write + revalidatePath                     │
│   • RunProgress subscribes to same-origin SSE proxy           │
└───────────────┬───────────────────────────────┬───────────────┘
                │ REST (server-side)            │ GET /api/events/:runId
                ▼                               ▼ (streams upstream)
┌───────────────────────────────────────────────────────────────┐
│ FastAPI (port 8000)                                           │
│  routers: assignments · submissions · feedback · grading      │
│  grading queue: asyncio pool (4 workers), grading_runs table  │
│  providers: Anthropic | OpenAI | DeepSeek | MockProvider      │
└───────────────┬───────────────────────────────────────────────┘
                │ SQLAlchemy 2.x
                ▼
┌───────────────────────────────────────────────────────────────┐
│ PostgreSQL 16                                                 │
│  courses · assignments · rubric_criteria · students ·         │
│  submissions · grading_runs · grading_run_items ·             │
│  feedback_versions · criterion_scores · published_grades      │
└───────────────▲───────────────────────────────────────────────┘
                │ uses the same essays, prompts and validator
┌───────────────┴───────────────────────────────────────────────┐
│ eval/run_eval.py (no database)                                │
│  DeepSeek or MockProvider → 12 essays → eval/results/*        │
└───────────────────────────────────────────────────────────────┘
```

- **Versions are never changed.** A teacher's edit is a new version that points to the one before it.
- **Review rules.** A grade needs review if a confidence is below 0.65, if the total is within 1 point of the pass mark
  (60%), or if the model's first output was invalid. The API refuses to publish it until a teacher saves a version.
- **Retries.** Invalid output is sent back with the error, up to 3 calls. A failed essay does not stop the batch.
- **Restarts.** Runs are stored in PostgreSQL and continue after a restart without grading an essay twice.

## How to run

You need Python 3.11, Node.js 20 or newer, and Docker.

```bash
cp .env.example .env
make install
docker compose up -d postgres
make migrate && make seed    # demo class with 24 essays
make api-dev                 # http://localhost:8000
make web-dev                 # http://localhost:3000, in a second terminal
```

The default provider is the mock. For a real model, set `LLM_PROVIDER` to `deepseek`, `anthropic` or `openai` in `.env`
and add its API key.

```bash
make test        # needs PostgreSQL
make test-e2e    # browser test
make eval        # mock evaluation and the comparison with my scores, no key or database
make eval-live   # DeepSeek evaluation, needs DEEPSEEK_API_KEY
```

## Limitations

- Twelve made-up essays on one topic, scored by one person and one AI model, are a small test.
- The review rules miss bad grades. With v2, 4 of 36 grades were more than 2 points from mine, and none of
  them was sent to review.
- The queue runs inside the API process, so it does not spread over several servers.
- There is no login. The demo trusts whoever opens it.
- `web/lib/types.ts` is copied from the API schema by hand and can go out of date.

## What I learned

- TODO
- TODO
- TODO

## License

MIT, see [LICENSE](LICENSE).
