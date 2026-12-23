# Evals (Days 14-15)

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
| v2 (after tracing) | | | | |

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
| `evals/conversations.yaml` | 36 scripted evaluation conversations |
| `evals/run_evals.py` | Automated conversation evaluation runner |
| `evals/scoring.py` | Deterministic assertion and scoring logic |
| `evals/__init__.py` | Evaluation package initialization |
| `evals/baseline_initial.md` | Preserved initial 97.22% evaluation report |
| `evals/baseline_v1.md` | Preserved corrected 100.00% evaluation report |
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

The v2 evaluation remains reserved for Day 15 after tracing.
