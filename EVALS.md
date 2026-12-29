# Evals (Days 14-15 & Mentor Feedback Corrective v3)

**Project:** PG-02 - Tenant Onboarding & KYC Agent

**Day 14 scheduled date:** 27 December 2026

**Evaluation execution date:** 23 December 2026

Test conversations: `evals/conversations.yaml` (aim for 20+).

Run:

```bash
python evals/run_evals.py
```

## Evaluation summary

| Run | Date | Pass rate | Main failures | Fix |
|---|---|---|---|---|
| v1 (initial) | 2026-12-23 | 97.22% (35/36) | E06 selected lookup_record instead of search_records | Corrected the scripted prompt to use the supported search command syntax |
| v1 | 2026-12-23 | 100.00% (36/36) | None in the corrected dataset | No production code changes required |
| v2 (after tracing) | 2026-12-26 | 100.00% (36/36) | None | No assertion changes |
| v3 (mentor fix) | 2026-12-29 | 100.00% (43/43) | None | Added `allocate_bed` tool, atomic SQLite transactions, and 7 bed allocation cases (E37–E43) |

## Corrective evaluation v3 (post mentor feedback)

The corrective offline evaluation run passed **43 of 43 conversations** and all **69 of 69 steps** across **13 categories** (exit code 0). All 36 original Day 14/15 conversations (E01–E36) were preserved unchanged alongside 7 new bed allocation cases (E37–E43). The preserved submission report is saved at `evals/baseline_v3_mentor_fix.md`; all earlier baseline reports remain untouched as historical evidence:

- `evals/baseline_initial.md` (Day 14 initial, 35/36, 97.22%)
- `evals/baseline_v1.md` (Day 14 corrected, 36/36, 100.00%) — ready for Day 14 submission
- `evals/baseline_v1_reproducible.md` (Day 14 reproducible isolated DB, 36/36, 100.00%) — ready for Day 14 submission
- `evals/baseline_v2.md` (Day 15 post-tracing, 36/36, 100.00%)
- `evals/baseline_v3_mentor_fix.md` (Corrective post-mentor-feedback, 43/43, 100.00%)

### Current verification vs. historical test counts

| Milestone | Scope | Recorded pytest result | Notes |
|---|---|---|---|
| Day 14 initial (historical) | Pre-CI fix | 321 passed | Historical snapshot recorded at Day 14 |
| Day 14 CI fix (historical) | Isolated DB lifecycle | 324 passed | Historical snapshot after commit `fef66dd` |
| Day 15 (historical) | Langfuse metadata tracing | 338 passed | Historical snapshot after commit `487de39` |
| Day 16 pre-fix baseline (historical) | Render Docker demo | 344 passed, 1 failed in sandbox (`os.link` NTFS restriction) | Verified pre-fix repository baseline |
| **Current (mentor fix)** | **`allocate_bed` + docs + evals v3 + integration review** | **`377 passed, 2 warnings in 84.53s (0:01:24)`** | **Exact final `ziro\Scripts\python.exe -m pytest -q` summary (exit 0)** |

### Category results (v3)

| Category | Passed | Total | Pass rate |
|---|---:|---:|---:|
| approval | 5 | 5 | 100.00% |
| bed_allocation | 7 | 7 | 100.00% |
| conversation | 1 | 1 | 100.00% |
| documents | 2 | 2 | 100.00% |
| error_handling | 4 | 4 | 100.00% |
| guardrails | 2 | 2 | 100.00% |
| kyc | 4 | 4 | 100.00% |
| lookup | 5 | 5 | 100.00% |
| memory | 2 | 2 | 100.00% |
| messaging | 2 | 2 | 100.00% |
| payment | 4 | 4 | 100.00% |
| rag | 3 | 3 | 100.00% |
| scheduling | 2 | 2 | 100.00% |
| **Total** | **43** | **43** | **100.00%** |

See `README.md` and `evals/baseline_v3_mentor_fix.md` for the genuine captured end-to-end synthetic conversation example covering KYC validation, warden approval, `allocate_bed` approval/execution, and database persistence.

## Eval report v2

The offline Day 15 run passed 36 of 36 conversations and all 51 steps across
12 categories (exit code 0). The report is preserved in
`evals/baseline_v2.md`; earlier reports remain unchanged. Evaluation tracing
is disabled by default. To opt in, set both `PG02_EVAL_TRACING_ENABLED=true`
and `LANGFUSE_TRACING_ENABLED=true`; only synthetic case and step metadata
is included. Live model behavior remains outside this evaluation.

### Day 15 local verification

- Offline evaluations: 36/36 conversations, 51/51 steps, exit 0.
- Full pytest: 338 passed, exit 0; focused tracing tests: 12 passed, exit 0.
- An in-memory Langfuse SDK exporter verified root naming, nested observations,
  synthetic case/step correlation, failure metadata, and exclusion of supplied
  private strings from exported attributes. This is not a live cloud audit.
- `git diff --check`: exit 0. The shared Python installation's `pip check`
  reports an unrelated ChromaDB gRPC exporter 1.45.2 conflicting with
  OpenTelemetry 1.46.2 dependencies installed for Langfuse's HTTP exporter.
  No shared packages were removed or upgraded during this verification.
- A clean Python 3.12 environment installed `requirements.txt` successfully;
  its `pip check` exited 0 and its full pytest run passed 338 tests (exit 0).

## Day 14 - Evaluation results

| Metric | Result |
|---|---:|
| Minimum required conversations | 20 |
| Scripted conversations | 36 |
| Conversation steps | 51 |
| Evaluation categories | 12 |
| Passed conversations | 36 |
| Failed conversations | 0 |
| Final pass rate | 100.00% |
| Evaluation exit code | 0 |
| Evaluation framework tests | 17 passed |
| Full regression suite | 321 passed |

## Evaluation methodology

The evaluation framework executes scripted conversations
against the existing FastAPI and LangGraph application.

- Deterministic OfflineLLM execution.
- Synthetic tenant and property records.
- Fresh graph state for each evaluation case.
- Multi-turn conversations with isolated thread identifiers.
- HTTP status code assertions.
- Expected and prohibited response text assertions.
- Structured response status assertions.
- Pending approval and tool argument assertions.
- Actual tool execution history assertions.
- Structured tool result assertions.
- Independent failure reporting for each evaluation case.

A conversation passes only when every assertion in every
conversation step passes.

The pass rate is calculated as:

Pass rate = (Passed conversations / Total conversations) x 100

## Category results

| Category | Passed | Total | Pass rate |
|---|---:|---:|---:|
| Approval | 5 | 5 | 100.00% |
| Conversation | 1 | 1 | 100.00% |
| Documents | 2 | 2 | 100.00% |
| Error handling | 4 | 4 | 100.00% |
| Guardrails | 2 | 2 | 100.00% |
| KYC | 4 | 4 | 100.00% |
| Lookup | 5 | 5 | 100.00% |
| Memory | 2 | 2 | 100.00% |
| Messaging | 2 | 2 | 100.00% |
| Payment | 4 | 4 | 100.00% |
| RAG | 3 | 3 | 100.00% |
| Scheduling | 2 | 2 | 100.00% |
| **Total** | **36** | **36** | **100.00%** |

## Initial failure analysis

The initial evaluation run passed 35 of 36 conversations,
producing a pass rate of 97.22%.

Case E06, Search database records, failed because the
scripted input was:

`search tenants TEN001`

The offline model interpreted this as a generic sample
record lookup and selected `lookup_record`.

Inspection of the existing command patterns and model
routing confirmed that the supported database search
command is:

`search records tenants TEN001`

The evaluation prompt was corrected without changing
the expected tool or response assertions.

The corrected command selected `search_records` with
the expected table and query arguments.

The subsequent complete evaluation run passed all
36 conversations.

This change corrected the evaluation input. It did not
improve the underlying model's natural-language
understanding. The shorter search command remains
a known offline-model limitation.

Both evaluation reports have been preserved for
transparency.

## Approval and safety coverage

The scripted evaluations verify:

- Approval requirements before sensitive operations.
- Explicit human approval and rejection.
- No tool execution before required approval.
- Prevention of duplicate approvals.
- Prevention of stale approval requests.
- Simulated payment request behaviour.
- Financial calculation guardrails.
- Conversation memory isolation.
- Invalid input rejection and subsequent recovery.

All external payment, messaging, document generation
and calendar operations remain simulated.

## Regression testing

Evaluation framework tests:

```bash
python -m pytest tests/test_evals.py -v
```

Result: 17 passed in 0.44 seconds.

Full project regression suite:

```bash
python -m pytest -q
```

Result: 321 passed in 6.34 seconds.

Additional checks:

```bash
python -m compileall -q app tests evals
git diff --check
```

Both checks completed without reported errors.

## Evaluation artifacts

| File | Purpose |
|---|---|
| `evals/conversations.yaml` | 43 scripted evaluation conversations (E01–E36 preserved + E37–E43 bed allocation) |
| `evals/run_evals.py` | Automated conversation evaluation runner (with isolated per-case DB seeding) |
| `evals/scoring.py` | Deterministic assertion and scoring logic |
| `evals/__init__.py` | Evaluation package initialization |
| `evals/baseline_initial.md` | Preserved initial 97.22% (35/36) historical report |
| `evals/baseline_v1.md` | Preserved corrected 100.00% (36/36) Day 14 submission report |
| `evals/baseline_v1_reproducible.md` | Preserved reproducible isolated-DB 100.00% (36/36) Day 14 report |
| `evals/baseline_v2.md` | Preserved Day 15 100.00% (36/36) post-tracing report |
| `evals/baseline_v3_mentor_fix.md` | Preserved corrective 100.00% (43/43) mentor-feedback report |
| `evals/report.md` | Automatically generated local evaluation report |
| `tests/test_evals.py` | 17 evaluation framework regression tests |

The generated `evals/report.md` is intentionally ignored
by Git. The preserved baseline reports are retained
as submission evidence.

## Evaluation limitations

- Results apply to the scripted OfflineLLM dataset.
- Live LLM provider performance has not been evaluated.
- Unrestricted natural-language understanding has not
  been established.
- External integrations are simulated.
- Successful OCR extraction content is not comprehensively
  asserted by the scripted document extraction case.
- Agreement generation, police verification and move-in
  scheduling cases primarily verify approval boundaries.
- Passing all scripted cases does not guarantee correctness
  for every possible user input.

## Day 14 completion

The Day 14 evaluation implementation and testing
requirements have been satisfied.

- 36 scripted conversations implemented.
- 51 conversation steps executed.
- Final corrected v1 pass rate: 100.00%.
- All 17 evaluation framework tests passed.
- All 321 project regression tests passed.
- Initial and corrected baseline reports preserved.
- No production application code changes required.

The Day 15 v2 evaluation is recorded above.

## CI failure analysis and reproducibility improvements

### Initial GitHub Actions failure

The initial Day 14 commit (7f043b4) was pushed successfully,
but its GitHub Actions evaluation failed.

| Metric | Result |
|---|---:|
| Passed conversations | 21 |
| Failed conversations | 15 |
| Pass rate | 58.33% |
| Evaluation exit code | 1 |

The generated SQLite database was intentionally excluded
from Git. The original workflow did not initialize the
database from the committed CSV datasets.

Consequently, database-dependent evaluations failed in
the fresh GitHub Actions environment.

### Database initialization correction

The evaluation runner was updated to:

- Create an isolated temporary SQLite database.
- Initialize the database from committed synthetic CSV fixtures.
- Redirect database-dependent tools to the temporary database.
- Execute evaluations independently of the local database.
- Remove temporary evaluation data after execution.
- Preserve the original local database.

The GitHub Actions workflow was updated to initialize
the synthetic database before running regression tests.

An artifact upload step was added to preserve generated
evaluation reports from CI runs.

### Windows SQLite cleanup correction

The first isolated evaluation run passed all 36 conversations,
but temporary database cleanup failed with WinError 32.

SQLite connection context managers handle transactions
but do not automatically close connections.

Explicit connection closure was implemented using
contextlib.closing while retaining transaction management.

| Module | Connections corrected |
|---|---:|
| database.py | 2 |
| pg_tools.py | 2 |
| document_tools.py | 3 |
| payment_tools.py | 2 |
| calendar_tools.py | 1 |
| Total | 10 |

No evaluation assertions were weakened or removed.

### Clean-environment verification

The original local database was temporarily made unavailable.

The corrected evaluation runner successfully initialized
its own temporary database and executed all 36 conversations.

| Verification | Result |
|---|---|
| Scripted conversations | 36/36 passed |
| Pass rate | 100.00% |
| Evaluation exit code | 0 |
| Temporary database cleanup | Passed |
| Original database restoration | Passed |
| Original database SHA-256 integrity | Matched |
| Workflow YAML validation | Passed |
| Python compilation | Passed |

### Additional regression coverage

Three database lifecycle regression tests were added:

- Synthetic database initialization and table population.
- Explicit database connection closure and file removal.
- Evaluation execution in a fresh project copy without
  a pre-existing SQLite database.

The final local regression suite contains 324 passing tests,
including 20 Day 14 evaluation-related tests.

### Evaluation history

| Environment | Passed | Total | Pass rate | Status |
|---|---:|---:|---:|---|
| Initial local baseline | 35 | 36 | 97.22% | Prompt mismatch identified |
| Corrected local baseline | 36 | 36 | 100.00% | Passed |
| Initial GitHub Actions | 21 | 36 | 58.33% | Database initialization failure |
| Initial isolated database run | 36 | 36 | 100.00% | Windows cleanup failure |
| Corrected isolated database run | 36 | 36 | 100.00% | Passed |
| Clean-environment local run | 36 | 36 | 100.00% | Passed |

The original baseline reports are retained as historical
evidence.

Final remote CI verification succeeded.

| CI verification | Result |
|---|---|
| Corrective commit | fef66dd |
| Verification date | 2026-12-23 |
| GitHub status checks | 1/1 passed |
| Overall CI status | Successful |

The original CI failure has been resolved.

The Day 15 v2 evaluation is recorded above.
