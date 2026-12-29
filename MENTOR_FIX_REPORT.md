# PG-02 — Mentor Feedback Corrective Implementation Report

**Date:** 2026-12-29  
**Repository:** `pg-02-tenant-onboarding-and-kyc-agent`  
**Branch:** `main` (no commits, pushes, or branch changes performed)

## 1. Summary of Mentor Feedback Addressed

| Mentor Feedback Item | Status | Resolution |
|---|---|---|
| `PROBLEM.md` ends mid-sentence at `"agreement-term"` | Addressed | Completed the sentence and added Sections 5–7 (`User Stories`, `Success Metrics`, `Scope and Constraints`). |
| Five required user stories are missing | Addressed | Added five user stories in `As a [user], I want [goal], so that [benefit].` format with measurable acceptance criteria. |
| No tool found that allocates a vacant bed after KYC approval | Addressed | Implemented and registered `allocate_bed` in `app/tools/pg_tools.py` and `app/tools/__init__.py`, integrated into `OfflineLLM`, `AgentIntent`, `response_builder.py`, and `system.md`. |
| Agent must reserve a vacant bed and save the final tenant record | Addressed | Atomic SQLite `BEGIN IMMEDIATE` transaction marks the bed `OCCUPIED`, updates the tenant to `BED_ALLOCATED`, persists a unique `bed_allocations` row, and logs a `BED_ALLOCATED` audit event in `onboarding_events`. |
| Daily notes must include exact final pytest summary instead of inconsistent counts | Addressed | Recorded exact final pytest summary (`377 passed, 2 warnings in 84.53s (0:01:24)`) in `EVALS.md` and this report, clearly separated from historical Day 14/15/16 counts. |
| Documentation should include a real example of an agent conversation | Addressed | Captured a genuine end-to-end synthetic FastAPI `/chat` and `/approve` transcript covering KYC validation, warden approval, `allocate_bed`, and DB persistence; added to `README.md` and Section 10 below. |
| Day 14 evaluation report must be ready for submission | Addressed | Preserved `evals/baseline_initial.md` (35/36, 97.22%), `evals/baseline_v1.md` (36/36, 100.00%), `evals/baseline_v1_reproducible.md` (36/36, 100.00%), and `evals/baseline_v2.md` (36/36, 100.00%) untouched, and generated corrective report `evals/baseline_v3_mentor_fix.md` (43/43, 100.00%). |

## 2. Day 2 Documentation Corrections

- Preserved all existing valid content in `PROBLEM.md` (Sections 1–4).
- Repaired the truncated final sentence in Section 4:
  > The agent supports the workflow, but important decisions such as KYC approval and agreement-term approval remain under explicit human control.
- Added:
  - `## 5. User Stories` (five complete stories with measurable acceptance criteria).
  - `## 6. Success Metrics` (zero premature allocations, zero double bookings, zero bypassed approvals, max 3 document follow-up retries, zero unmasked IDs, 100% scripted eval pass rate).
  - `## 7. Scope and Constraints` (synthetic data only, simulated external integrations, human-in-the-loop governance, privacy and metadata-only tracing).
- **Note:** No claim is made that the external Ziro Day 2 portal check has passed, as it cannot be executed from this repository.

## 3. Five Completed User Stories

All five stories use the required format `As a [user], I want [goal], so that [benefit].` with measurable acceptance criteria in `PROBLEM.md`:

1. **Document Collection** — Property manager identifies missing KYC documents and prepares approval-gated follow-up requests (capped at 3 retries).
2. **KYC Verification and Approval** — Warden receives OCR extraction and automated validation results (completeness, guardian details, OCR success, name match, DOB match, minimum age 18, masked ID format) without auto-approval (`kyc_approved: false`, `requires_warden_approval: true`).
3. **Bed Allocation** — Warden reserves a vacant bed for a KYC-approved tenant and persists the final tenant-bed record atomically after explicit human approval.
4. **Agreement and Payment** — PG owner reviews agreement/police-verification drafts and approves explicit positive-integer token advance requests without LLM arithmetic or false payment claims.
5. **Move-in Scheduling** — Property manager verifies persisted KYC, agreement, and payment prerequisites before scheduling a simulated move-in appointment within the active agreement period.

## 4. `allocate_bed` Implementation and Security Controls

Implemented in `app/tools/pg_tools.py` and registered in `app/tools/__init__.py`:

- **Tool signature:** `allocate_bed(tenant_id: str, bed_id: str) -> str` (no LLM-supplied approval flags accepted; `guardrails.validate_tool_call` rejects unexpected parameters).
- **Mandatory human approval:** Added `"allocate_bed"` to `NEEDS_APPROVAL`. Execution pauses in LangGraph at `approval_required` and proceeds only after exact `tool_call_id` matching approval via `/approve`. Unsolicited `approved: True` state cannot bypass the gate.
- **Persisted KYC verification:** Reads `tenants.onboarding_status` and `kyc_reviews.warden_decision` inside the transaction. Requires `onboarding_status == 'KYC_APPROVED'` and a unique `kyc_reviews` row with `warden_decision == 'APPROVED'`.
- **Input & business validation:** Rejects blank/malformed IDs via `validate_identifier`, missing tenants, existing tenant allocations (in `bed_allocations` or `agreements`, or status `BED_ALLOCATED`), missing beds, property mismatches (`bed.property_id != tenant.property_id`), already-allocated beds, and non-`VACANT` beds (`OCCUPIED`, `MAINTENANCE`).
- **Integration points:**
  - `app/tools/__init__.py`: Registered in `TOOLS` and `NEEDS_APPROVAL`.
  - `app/llm.py`: Added `allocate bed <tenant_id> <bed_id>` command pattern, incomplete-command prefix guard, and greeting mention.
  - `app/prompts/output_schema.py`: Added `AgentIntent.BED_ALLOCATION = "bed_allocation"`.
  - `app/prompts/response_builder.py`: Mapped `"allocate_bed"` intent and post-allocation `next_action`.
  - `app/prompts/system.md`: Documented tool usage, approval requirement, and explicit command format.
  - `app/tools/document_tools.py` & `app/tools/calendar_tools.py`: Updated status gate from `== "KYC_APPROVED"` to `in {"KYC_APPROVED", "BED_ALLOCATED"}` while keeping `kyc_reviews.warden_decision == 'APPROVED'`, agreement, and payment checks strictly required. Added `bed_allocations` conflict checks in `document_tools._prepare_document` so agreement/police-verification drafts cannot reference a bed that conflicts with the tenant's persisted allocation or is allocated to another tenant.
- **Warden KYC approval boundary:** Verified no agent tool or API endpoint writes `kyc_reviews.warden_decision = 'APPROVED'` or sets `tenants.onboarding_status = 'KYC_APPROVED'`. Persisting warden KYC approval intentionally requires an external authorized administrative workflow (simulated in synthetic fixtures/tests); the agent strictly reads and verifies persisted approval before allocating a bed.
- **Tracing & demo security:** Unchanged metadata-only Langfuse allowlist (`app/tracing.py`, `app/observability.py`) and demo authentication/session isolation (`app/demo_security.py`). Tool arguments and outputs are never exported to traces.

## 5. Database Changes and Transaction Behavior

- **Non-destructive schema addition:** Added `ALLOCATION_TABLE_SQL` and `ensure_bed_allocations_table()` in `app/tools/database.py` (called lazily by `allocate_bed` and during `initialize_database`).
- **Existing 9 CSV-backed tables untouched:** `"bed_allocations"` is intentionally not added to `TABLES` so CSV fixture loading, `scripts/validate_data.py`, and existing database tests remain intact.
- **Uniqueness constraints:**
  - `allocation_id TEXT PRIMARY KEY`
  - `tenant_id TEXT NOT NULL UNIQUE` (prevents duplicate allocations per tenant)
  - `bed_id TEXT NOT NULL UNIQUE` (prevents double booking per bed)
  - `property_id TEXT NOT NULL`, `monthly_rent TEXT`, `allocated_at TEXT NOT NULL`, `status TEXT NOT NULL`
- **Atomicity & concurrency:** Uses `sqlite3.connect(db_path, timeout=30.0, isolation_level=None)` with `PRAGMA busy_timeout = 30000` and an explicit `BEGIN IMMEDIATE` transaction performing:
  1. All validation reads under the write lock.
  2. Conditional `UPDATE beds SET status = 'OCCUPIED' WHERE bed_id = ? AND property_id = ? AND status = 'VACANT'` (verifying `rowcount == 1`).
  3. Conditional `UPDATE tenants SET onboarding_status = 'BED_ALLOCATED' WHERE tenant_id = ? AND onboarding_status = 'KYC_APPROVED'` (verifying `rowcount == 1`).
  4. `INSERT INTO bed_allocations (...)`.
  5. `INSERT INTO onboarding_events (...)` (`event_type = 'BED_ALLOCATED'`).
  6. `COMMIT`, with explicit `ROLLBACK` on every error, validation failure, `sqlite3.IntegrityError`, or unexpected exception.

## 6. Files Created or Modified

**Created:**
- `tests/test_allocate_bed.py`
- `evals/baseline_v3_mentor_fix.md`
- `MENTOR_FIX_REPORT.md`

**Modified:**
- `PROBLEM.md`
- `DATA_SCHEMA.md`
- `EVALS.md`
- `README.md`
- `app/tools/database.py`
- `app/tools/pg_tools.py`
- `app/tools/__init__.py`
- `app/tools/document_tools.py`
- `app/tools/calendar_tools.py`
- `app/llm.py`
- `app/prompts/output_schema.py`
- `app/prompts/response_builder.py`
- `app/prompts/system.md`
- `evals/conversations.yaml`
- `evals/run_evals.py`
- `tests/test_eval_database.py`
- `tests/test_llm.py`

## 7. Tests Added

Added 29 tests in `tests/test_allocate_bed.py` and 3 parametrized cases in `tests/test_llm.py` (32 new tests total; suite grew from 345 baseline tests to 377):

- Successful allocation and fresh-connection DB persistence (`beds`, `tenants`, `bed_allocations`, `onboarding_events`).
- Blocked before KYC approval: `TEN001` (`KYC_REJECTED`), `TEN004` (`DOCUMENTS_PENDING`), `TEN009` (`KYC_PENDING`).
- Blocked when `tenants.onboarding_status = 'KYC_APPROVED'` but `kyc_reviews.warden_decision = 'PENDING'` or review row is missing.
- Rejection of LLM-supplied approval flags (`approved`, `kyc_approved`, `warden_approved`).
- Missing and invalid tenant IDs (`TEN999`, blank, `BAD-ID`) and bed IDs (`BED999`, blank, `BAD-BED`).
- Occupied bed (`BED001`) and `MAINTENANCE` bed rejection.
- Property mismatch rejection (`TEN900` in `PG001` vs vacant `BED012` in `PG002`).
- Duplicate tenant allocation and pre-existing agreement conflict (`TEN002` / `AGR001`).
- Sequential double booking prevention.
- Concurrent allocation race test (`ThreadPoolExecutor` with 6 synchronized threads racing for `BED003`: exactly 1 succeeds, 5 fail cleanly, DB consistent).
- Transaction rollback verified via SQLite `BEFORE INSERT ON onboarding_events` trigger raising `ABORT` (bed stays `VACANT`, tenant stays `KYC_APPROVED`, zero `bed_allocations` rows, zero new `BED_ALLOCATED` events for `TEN900`).
- Missing database error handled cleanly without creating a stray file.
- Agent-level FastAPI `/chat` and `/approve` workflow: approval pause, wrong `tool_call_id` 409, valid approval persistence, rejection leaves DB unchanged, unsolicited `approved: True` blocked.
- Downstream continuity: `generate_agreement`, `check_move_in_eligibility`, and `schedule_move_in` continue working after `BED_ALLOCATED` while keeping agreement and payment prerequisites strictly enforced.
- Agreement bed-conflict protection: rejects generating an agreement when `agreements.bed_id` conflicts with the tenant's persisted `bed_allocations.bed_id` or points to a bed allocated to another tenant.
- Full agent-level onboarding sequence (`test_full_agent_onboarding_sequence_after_kyc`): `validate KYC` → persisted warden KYC approval → `allocate bed` (approval + persistence) → `generate agreement` (matching `BED003`) → `collect token advance` (`BED_ALLOCATED` compatible) → `check payment status` → `check move-in eligibility` → `schedule move-in` (approval + simulated appointment).
- `OfflineLLM` command parsing for `allocate bed TEN900 BED003` and incomplete command rejection (`allocate bed`, `allocate bed TEN900`).

Updated `tests/test_eval_database.py` assertion from `"Passed: 36/36"` to `"Passed: 43/43"` to match the expanded evaluation suite without weakening the 100% check.

## 8. Exact Final Pytest Summary Line

Command executed: `ziro\Scripts\python.exe -m pytest -q` (outside sandbox so `os.link` NTFS hardlink test in pre-existing `tests/test_container_start.py` runs accurately)

```text
377 passed, 2 warnings in 84.53s (0:01:24)
```

Exit code: `0`.

Historical test counts preserved for transparency (clearly distinct from current result):
- Day 14 initial (historical): `321 passed`
- Day 14 after CI fix (historical): `324 passed`
- Day 15 after Langfuse tracing (historical): `338 passed`
- Day 16 pre-fix baseline (in sandbox): `1 failed, 344 passed, 2 warnings` (the single sandbox failure was `os.link` `WinError 5: Access is denied`, which passed `3 passed` outside the sandbox)

## 9. Evaluation Results and Pass Rate

Command executed: `ziro\Scripts\python.exe evals/run_evals.py`

- **Exit code:** `0`
- **Total conversations:** `43` (36 preserved Day 14/15 cases E01–E36 + 7 new bed allocation cases E37–E43)
- **Steps executed:** `69/69`
- **Passed:** `43`
- **Failed:** `0`
- **Pass rate:** **`100.00%` (43/43)**
- **Saved corrective report:** `evals/baseline_v3_mentor_fix.md` (auto-generated gitignored copy at `evals/report.md`)
- **Preserved historical reports (untouched):**
  - `evals/baseline_initial.md` — 35/36 (97.22%)
  - `evals/baseline_v1.md` — 36/36 (100.00%) — Day 14 submission ready
  - `evals/baseline_v1_reproducible.md` — 36/36 (100.00%) — Day 14 reproducible submission ready
  - `evals/baseline_v2.md` — 36/36 (100.00%) — Day 15 post-tracing

## 10. Genuine Synthetic Conversation Example

Captured by executing FastAPI `TestClient` against `OfflineLLM` and an isolated temporary SQLite database initialized from committed CSV fixtures plus synthetic tenant `TEN900` (`PG001`).

1. **USER:** `find tenant TEN900` (`HTTP 200`, `tools_used: ["lookup_tenant"]`)  
   Returns `TEN900` with `property_id: "PG001"`, `onboarding_status: "KYC_PENDING"`.
2. **USER:** `validate KYC TEN900` (`HTTP 200`, `tools_used: ["validate_kyc_fields"]`)  
   Returns `validation_status: "PASSED"` (all 7 checks `true`), `requires_warden_approval: true`, `kyc_approved: false`, `next_action: "Obtain human warden approval before proceeding."`.
3. **Out-of-band warden decision persisted in synthetic DB:**  
   `kyc_reviews.warden_decision = 'APPROVED'` (`reviewed_by = 'Warden_001'`), `tenants.onboarding_status = 'KYC_APPROVED'`.
4. **USER:** `find bed BED003` (`HTTP 200`, `tools_used: ["lookup_bed"]`)  
   Returns `BED003`, `property_id: "PG001"`, `room_number: "102"`, `bed_number: "A"`, `monthly_rent: "6500"`, `status: "VACANT"`.
5. **USER:** `allocate bed TEN900 BED003` (`HTTP 200`, `tools_used: []`, `status: "approval_required"`, `intent: "bed_allocation"`)  
   `pending_action`: `{"name": "allocate_bed", "args": {"tenant_id": "TEN900", "bed_id": "BED003"}, "id": "call_3196e5b9", "type": "tool_call"}`.
6. **HUMAN APPROVAL:** `POST /approve` with `{"thread_id": "demo-onboarding-ten900", "approve": true, "tool_call_id": "call_3196e5b9"}` (`HTTP 200`, `status: "completed"`, `tools_used: ["allocate_bed"]`, `pending_action: null`)  
   Tool result:
   ```json
   {
     "allocation_id": "ALLOC_F916D8E18545",
     "tenant_id": "TEN900",
     "bed_id": "BED003",
     "property_id": "PG001",
     "room_number": "102",
     "bed_number": "A",
     "monthly_rent": "6500",
     "allocation_status": "ALLOCATED",
     "bed_status": "OCCUPIED",
     "onboarding_status": "BED_ALLOCATED",
     "allocated_at": "2026-12-29T08:11:18+00:00",
     "event_id": "EVT_12AAC1660DFB",
     "persisted": true,
     "message": "Bed BED003 allocated to tenant TEN900 and final tenant record saved."
   }
   ```
   `next_action`: `"Prepare the rental agreement draft and obtain PG-owner approval."`.
7. **USER:** `find tenant TEN900` (`HTTP 200`)  
   Confirmed persisted `onboarding_status: "BED_ALLOCATED"`.
8. **USER:** `find bed BED003` (`HTTP 200`)  
   Confirmed persisted `status: "OCCUPIED"`.
9. **Database verification:**
   - `bed_allocations`: `('ALLOC_F916D8E18545', 'TEN900', 'BED003', 'PG001', '6500', '2026-12-29T08:11:18+00:00', 'ALLOCATED')`
   - `onboarding_events`: `('EVT_12AAC1660DFB', 'TEN900', 'BED_ALLOCATED', 'Bed BED003 allocated to tenant TEN900.', 'AGENT')`

## 11. Verification Commands and Exit Codes

| Command | Exit Code | Result |
|---|---:|---|
| `ziro\Scripts\python.exe -m pytest -q` (outside sandbox) | 0 | `377 passed, 2 warnings in 84.53s (0:01:24)` |
| `ziro\Scripts\python.exe evals/run_evals.py` | 0 | `Passed: 43/43`, `Failed: 0`, `Pass rate: 100.00%` |
| `ziro\Scripts\python.exe -m compileall -q app tests evals` | 0 | Clean compilation |
| `ziro\Scripts\python.exe -m pip check` | 0 | `No broken requirements found.` |
| `ziro\Scripts\python.exe scripts/validate_data.py` | 0 | All 15 CSV integrity checks passed |
| YAML validation (`docker-compose.yml`, `render.yaml`, `.github/workflows/tests.yml`, `evals/conversations.yaml`) | 0 | All 4 YAML files parsed cleanly |
| `Dockerfile` directive check (`Select-String`) | 0 | Verified base image, `PG02_DB_PATH`, `LANGFUSE_TRACING_ENABLED=false`, `USER appuser`, `HEALTHCHECK`, `CMD` |
| Secret pattern scan across tracked source/docs | 0 | No secret patterns matched |
| `git diff --check` | 0 | No whitespace or conflict-marker errors |
| `docker` binary availability check (`where.exe docker`) | 1 | Docker not installed locally (not installed per instructions) |

## 12. Git Status

Branch: `main` (up to date with `origin/main`; no commits, pushes, or branch changes made).

- **Modified (17 files):**
  `DATA_SCHEMA.md`, `EVALS.md`, `PROBLEM.md`, `README.md`, `app/llm.py`, `app/prompts/output_schema.py`, `app/prompts/response_builder.py`, `app/prompts/system.md`, `app/tools/__init__.py`, `app/tools/calendar_tools.py`, `app/tools/database.py`, `app/tools/document_tools.py`, `app/tools/pg_tools.py`, `evals/conversations.yaml`, `evals/run_evals.py`, `tests/test_eval_database.py`, `tests/test_llm.py`
- **Untracked (3 files):**
  `evals/baseline_v3_mentor_fix.md`, `tests/test_allocate_bed.py`, `MENTOR_FIX_REPORT.md`

## 13. Remaining Blockers or Unverified Checks

- **Docker build/run:** Docker Engine is not installed on this workstation; only YAML and `Dockerfile` structural checks were verified locally.
- **Ziro Day 2 portal verification:** Cannot be verified from the local repository.
- **Live LLM providers & external integrations:** Evaluations use deterministic `OfflineLLM` and simulated external integrations (WhatsApp, OCR, Razorpay, calendar, PDFs).
- **Render live deployment & cloud Langfuse export:** Intentionally not performed per instructions.
- **FastAPI deprecation warning (pre-existing):** `app/api.py:194` uses `@app.on_event("shutdown")`; left unchanged to minimize scope.

## 14. Independent Implementation Decisions

1. **Dedicated `bed_allocations` table (non-destructive):** Added via `CREATE TABLE IF NOT EXISTS` with `UNIQUE(tenant_id)` and `UNIQUE(bed_id)` without adding it to `TABLES`, preserving all 9 CSV-backed tables, `scripts/validate_data.py`, and historical fixture counts.
2. **Placed `allocate_bed` in `app/tools/pg_tools.py`:** Automatically integrates with existing `DEFAULT_DB_PATH` monkeypatching across the repo without breaking module conventions.
3. **Preserved downstream flow after `BED_ALLOCATED`:** Allowed `{"KYC_APPROVED", "BED_ALLOCATED"}` in `document_tools._prepare_document` and `calendar_tools._check_eligibility` while keeping `kyc_reviews.warden_decision == 'APPROVED'`, agreement, and token advance checks strictly required.
4. **Per-case isolated seeding in `evals/run_evals.py`:** Added optional `seed_approved_tenant: true` flag to seed `TEN900` inside a per-case temporary DB so committed CSV fixtures remain unmodified and cases E37–E43 cannot interfere with each other.
5. **Pre-existing `test_container_start.py` sandbox behavior:** Confirmed `os.link` passes outside the Windows sandbox (`3 passed in 6.04s`) without modifying `app/container_start.py`.

## 15. Readiness for Manual GitHub Submission

Ready for manual review, staging, commit, and push.

- All required local checks pass (`377 passed`, `43/43` evals at `100.00%`, `pip check` clean, `validate_data.py` clean, `compileall` clean, `git diff --check` clean, secret/unintended-content scan across all 20 changed/new files clean).
- Targeted integration review confirmed: payment tools work after `BED_ALLOCATED`, agreement drafts cannot assign a conflicting allocated bed, `.github/workflows/tests.yml` has no obsolete hardcoded evaluation or tool counts, and warden KYC approval persistence intentionally remains an external administrative workflow.
- All existing Day 14/15/16 functionality, security controls, tracing, Docker config, and historical evaluation reports are preserved.
- No commits, pushes, or branch changes were performed.
