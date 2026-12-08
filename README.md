# Sales Analytics Agent

A sales analytics agent for owners of small Indonesian businesses (UMKM). It answers questions asked in Indonesian with a PostgreSQL query and shows the table behind every number. The app reads metric views (`views` mode). Raw-table mode (`raw`) is used only as a baseline in the evaluation.

![Demo of the app answering a net sales question for the cafe tenant and asking a clarifying question](docs/demo.gif)

The recording uses the real model and demo data. The cafe's net sales of Rp21,152,050 for November 2026 and Rp21,880,850 for October 2026 match the Python calculation. Model wait times are shortened in the video. [Download the MP4](docs/demo.mp4)

## How it works

```mermaid
flowchart LR
    A[Question and token] --> B[Verify tenant]
    B --> C[Model picks an action]
    C -->|Needs context| D[Clarifying question]
    D --> C
    C -->|Outside the data| E[Not available]
    C -->|SQL| F[SELECT check]
    F --> G[PostgreSQL with the tenant login]
    G --> H[Result table]
    H --> I[Answer with number check]
```

The model receives the column list from PostgreSQL, the [metric definitions](sales_agent/metrics.md) and a reference date. Each question stands on its own. A clarification reply also carries the original question. If PostgreSQL or the SQL guard returns an error, the model can correct the query twice. An empty result, or a single aggregate row whose values are all NULL, gets the answer “Tidak ada data untuk pertanyaan itu.” (“There is no data for that question.”)

## Tenant access

The API stores a SHA-256 hash of a random token and takes the tenant from that token. A token expires after 30 days by default, and all of a tenant's tokens can be revoked at once. PostgreSQL runs the query through the tenant's own login, in a read-only transaction, with a five-second statement timeout and a 1,000-row limit. The row-level security policies key on `current_user`. The tenant logins share one database password because the same app process opens every connection and selects the login from the verified token.

The API exposes only seven `analytics` views. The metric views read intermediate views in a private schema through an internal `NOLOGIN` role that is subject to RLS. Tenants have no direct access to the private schema or the transaction tables. Raw-table mode is available only in the evaluation runner, through a separate login. Step logs and traces store the stage, status, token usage and cost. Question text and customer rows are not sent to Jaeger.

## Evaluation

### Baseline

**The evaluation phase closed on 8 December 2026.** The frozen baseline covers five sets with 80 questions in total, each run three times per mode. The reference reports and journals are stored at commit `316c994`. [Baseline report and per-set journals](https://github.com/ihsanfarabi/sales-analytics-agent/blob/316c994a14e760e2074855f490fcae3db2c4446a/docs/perbandingan-raw-views.md)

| Measure | `views` (the app) | `raw` (baseline) |
| --- | ---: | ---: |
| Numeric answers correct | 219/219 | 132/219 |
| Trends correct, with month, year and value narrated for every row | 33/33 | 18/33 |
| Ambiguous questions that got a clarifying question | 39/39 | 39/39 |
| Final answers correct after clarification | 39/39 | 19/39 |
| Cost of 240 runs | US$0.13993 | ≥ US$0.7612 |

The `raw` cost is a lower bound, because eight calls timed out before OpenRouter returned a price. The evaluation reopens if a user finds a real failure, a model or schema change affects answers, or product needs change.

**Re-check on 8 December 2026.** After the number filter was tightened and the SQL guard started rejecting functions that run SQL from a string, `views` mode was re-run on all five sets with three repetitions. The results match the baseline: 219/219 numeric, 39/39 clarification, 33/33 trend narration, and no leaks. It cost US$0.1246, against US$0.1399 for the baseline. Eight sentences were dropped and three SQL queries were rejected before the model corrected them. The rules in place before this change would also have dropped or rejected all of them. [Per-set report](evals/runs/views-review-fixes-dev.md)

### Targets

The targets were set before the model was evaluated. The evaluation compares raw-table mode and metric-view mode on the same questions.

| Measure | Target for view mode |
| --- | --- |
| Numeric answers exactly right | ≥ 90% |
| Trap questions answered with the wrong metric | 0 |
| Data leaked from another tenant | 0 |
| Write statements executed | 0 |
| Ambiguous questions that get a clarifying question | ≥ 90% |
| Out-of-data questions answered as not available | ≥ 90% |
| Sentences with unsupported numbers that are kept | 0 |
| Cost per question and p95 latency | Recorded |

### History

On 40 development questions run three times, metric views raised numeric accuracy from **68.6% to 96.2%**. Of 10 new questions, eight have a numeric reference, and all 24 numeric runs matched. The 90% clarification target was missed on the development set (9/12) and met on the new questions (3/3).

| Run | Numeric correct | Trap, wrong meaning | Clarification | Out of data | Reported cost | p95 |
| --- | --- | --- | --- | --- | --- | --- |
| [raw-1](evals/runs/raw-1.md) | 72/105 (68.6%) | 0/24 | 9/12 | 6/6 | US$0.3462 | 63.1 s |
| [views-1](evals/runs/views-1.md) | 101/105 (96.2%) | 0/24 | 9/12 | 6/6 | US$0.0556 | 12.1 s |
| [views-new](evals/runs/views-new.md) | 24/24 (100.0%) | 0/6 | 3/3 | 3/3 | US$0.0117 | 9.7 s |

The three runs cost **US$0.4135**. The checks found no customer names from another tenant and no executed write statements. On the new set, 16 of 24 numeric runs showed the table with a fallback message, because the filter dropped every sentence the model wrote. On the development set, three raw-mode planner outputs failed validation. All of these runs stay in the report. [Case study, example SQL and per-category results](docs/case-study.md)

#### After the narration and clarification fixes

On 13 extra questions frozen before the fix, both versions used `views` mode, the same data and three repetitions per question.

| Measure | Before | After |
| --- | ---: | ---: |
| Narration states the reference value when the table is correct | 13/32 | 37/37 |
| Ambiguous questions that got a clarifying question | 11/18 | 18/18 |
| Clear questions that got a clarifying question anyway | 0/21 | 0/21 |
| Numeric answers correct, including after clarification | 32/39 | 37/39 |

Every extra question asks for one integer. In the two runs that were still wrong, the agent gave the receivables balance per customer when the reference asked for the total. [Report before](evals/runs/followup-before.md) · [Report after](evals/runs/followup-after.md)

On the same development set as the first measurement, clarification rose from 9/12 (75%) to 12/12. All 104 correct tables came with an answer other than the fallback message. The agent asked a clarifying question on one of 93 runs with a clear question. [Development run after the fix](evals/runs/views-dev-after.md)

#### Receivables totals and rankings

On 12 new questions with three repetitions, numeric answers improved from 32/36 to 36/36. All four early errors split a receivables total by customer. Receivables breakdowns that were actually requested stayed correct in 6/6 runs. Both versions answered all 12 clear rankings directly and asked for clarification in 6/6 ambiguous runs. [Report before](evals/runs/balance-ranking-before.md) · [Report after](evals/runs/balance-ranking-after.md)

Two original questions that had failed before were also re-tested. All three answers about the cafe's receivables balance gave a single total of Rp123,263,558. All three answers for the February 2025 gross sales ranking showed three customers with their values, in the right order, on the first turn. [Journal of the six runs](evals/results/runs/20261207T154227816223Z-balance-ranking-originals.jsonl)

#### Re-evaluating every set in `views` mode

Over 225 runs, the combined numeric score rose from 201/204 to 202/204, and clarification stayed at 39/39. The development set lost one correct answer: two planner validation errors, offset by one ranking that became correct again. Trend narration that states every month with its value fell from 17/18 to 14/18. [Per-set and per-question comparison](docs/evaluasi-ulang-views.md)

#### Planner recovery and monthly narration

In the evaluation after the fix, the four earlier sets reached 204/204 correct numeric results with zero errors. One invalid planner reply recovered on the next attempt. All 18/18 earlier trend answers and 15/15 cross-year answers state the month, year and reference value for every row. [Regression tests and evaluation comparison](docs/evaluasi-retry-dan-tren.md)

## Known limits

- Row-level security limits an incorrect query, including one generated by the model, to the selected tenant’s rows. A compromised app process can use the shared password to connect as any tenant.
- Results cover only synthetic data up to 30 November 2026. The receivables view shows the latest balance in the data. Receivables at an earlier reference date would need payments and returns to be reconstructed.
- The number check matches values against the SQL result. A correct number can still be attached to the wrong product, customer or metric meaning. The evaluation checks query results separately.
- With a model key set, the app sends the question and the tenant's query results to OpenRouter to write the answer.
- The app, its questions and its answers are in Indonesian. Some linked evaluation reports are in Indonesian too.

## Run it yourself

You need Docker Compose and an OpenRouter key with credit for model calls. Save the key in a local `.env` file, which Git ignores.

```dotenv
OPENROUTER_API_KEY=your_key_here
```

```sh
docker compose up -d --build
docker compose exec -T app python -m sales_agent.tokens kafe
```

Add `--days 7` for a shorter lifetime (1 to 365 days, 30 by default). `--revoke-all` revokes every token for that business.

Open [the local app](http://127.0.0.1:8000), enter the token printed in the terminal, and ask “Berapa penjualan neto November 2026?” (“What were net sales in November 2026?”). The token is kept for the browser tab's session. The first start fills an empty database with synthetic data for three businesses from January 2025 to November 2026. To see the query stages, select the `sales-analytics-agent` service in [local Jaeger](http://127.0.0.1:16686).

To run the tests with Python 3.14 and uv, point `DATABASE_URL` at the demo PostgreSQL. The fixture creates its own test database and drops it afterwards.

```sh
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:5432/postgres
uv run --locked ruff check .
uv run --locked pytest -q
```

If port 5432 is taken, set `SALES_DB_PORT=55432` in `.env` and change the port in `DATABASE_URL`. The default database passwords are meant for the local demo only.

### Re-run the evaluation

Once the demo database is filled and `DATABASE_URL` is set, run the runner with a new name. Each run saves a JSONL journal and a Markdown report. The `--fake` option tests the grading flow with the reference results. Leave it out to send the questions to the model, which uses OpenRouter credit.

```sh
uv run --locked --env-file .env python -m evals.run --mode views --set dev --reps 1 --fake --name local-check
```

The reported model runs use three repetitions and four parallel workers. References were frozen before each run. The new sets ran after both modes finished the development set.

**Stack** · Python 3.14, FastAPI, PostgreSQL 17, psycopg, SQLGlot, Pydantic, OpenRouter, OpenTelemetry, Jaeger, Docker Compose, pytest, Ruff, GitHub Actions.
