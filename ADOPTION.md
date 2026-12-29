# Day 17 — Client Adoption Kit (`ADOPTION.md`)

A practical guide for adopting the **PG-02 Tenant Onboarding & KYC Agent** for a new PG or co-living operator through configuration alone — without modifying source code.

## 1. Purpose and Supported Adoption Model

- **Model:** Single-client-per-deployment, configuration-driven adoption.
- One operator runs its own container/process pointing `PG02_CLIENT_CONFIG` to its YAML profile, with its own SQLite database path (`PG02_DB_PATH`) and its own knowledge-base directory.
- **Not multi-tenant:** This repository does **not** claim production multi-tenancy inside a single shared process/database. Deploy one isolated instance and database per client.

## 2. Prerequisites

- Python 3.12+ (or Docker Engine with Compose for container deployment).
- Installed dependencies from `requirements.txt`.
- Operator-owned synthetic or authorized onboarding dataset matching `DATA_SCHEMA.md`.
- Client-specific Markdown policy files (optional; defaults to `knowledge_base/`).
- Environment variables for secrets (`PG02_DEMO_USER`, `PG02_DEMO_PASSWORD`, `PG02_DEMO_SESSION_SECRET`, optional `LLM_MODEL` / API keys).

## 3. Client Configuration Structure

Configurations live under `config/` as validated YAML mappings parsed by [app/config.py](app/config.py). Unknown keys and secret-like keys (`api_key`, `password`, `secret`, `private_key`, `credential`, `access_token`, `refresh_token`) are strictly rejected.

## 4. Configuration Field Reference

Every field below is actively consumed by the application (no unused decorative keys). Fields are split into **operationally enforced rules** (which block or alter tool behavior) and **informational / branding / prompt-context fields** (returned by `GET /client`, greetings, and system prompt context without hard-blocking database writes):

### Operationally enforced rules

| Field | Type & Constraints | Default (`config/client.yaml`) | Consumer(s) |
|---|---|---|---|
| `kyc.minimum_age` | strict int, `18..100` (safety floor 18) | `18` | `validate_kyc_fields` (`age_valid` check) |
| `kyc.required_documents` | subset of `AADHAAR`, `PHOTO`, `COLLEGE_ID`, `OFFICE_ID`; must include `AADHAAR` and `PHOTO` | `["AADHAAR","PHOTO","COLLEGE_ID"]` | `validate_kyc_fields`, `request_documents` |
| `agreement.currency` | `"INR"` only | `INR` | `generate_agreement` draft currency |
| `agreement.require_owner_review` | strict bool; must be `true` | `true` | Validated non-disableable at config load |
| `payments.currency` | `"INR"` only | `INR` | `collect_token_advance` currency |
| `payments.min_token_advance` | strict int, `1..max_token_advance` | `1` | `collect_token_advance` rejects smaller amounts |
| `payments.max_token_advance` | strict int, `>= min_token_advance` and `<= 1000000` | `1000000` | `collect_token_advance` rejects larger amounts |
| `scheduling.max_advance_days` | strict int, `1..730` | `730` | `schedule_move_in` rejects dates past `today + N days` |
| `knowledge_base.directory` | relative path inside repo root (no `..`); must exist with `*.md` | `knowledge_base` | `app/rag.py`, `search_documents` |
| `knowledge_base.top_k` | strict int, `1..10` | `3` | `search_documents` result limit |
| `security.needs_approval` | must contain all 8 mandatory tools | all 8 mandatory tools | `app/config.py` validation (cannot disable any mandatory tool) |

### Informational / branding / prompt-context fields

| Field | Type & Constraints | Default (`config/client.yaml`) | Consumer(s) |
|---|---|---|---|
| `client.client_id` | lowercase slug `[a-z0-9_-]`, 2–50 chars | `pg02-sunrise` | `GET /client`, `request_documents`, prompt context |
| `client.display_name` | string, 2–100 chars | `Sunrise PG Homes` | `GET /client`, `OfflineLLM` greeting, `chat.js`, `request_documents`, payment error text, prompt context |
| `client.brand_badge` | string, 1–6 chars | `PG` | `GET /client`, `chat.js` sidebar badge |
| `client.city` | string, 2–60 chars | `Hyderabad` | `GET /client`, `OfflineLLM` greeting, `chat.js`, prompt context |
| `client.timezone` | `UTC` or IANA zone | `Asia/Kolkata` | `GET /client`, prompt context |
| `support.contact_hours` | `HH:MM-HH:MM` (24h) | `09:00-21:00` | `GET /client`, prompt context |
| `support.email` | email format | `onboarding@sunrise-pg.example.test` | `GET /client`, prompt context |
| `properties.allowed_cities` | non-empty list of strings | `["Hyderabad"]` | `GET /client`, prompt context (does not hard-block DB records) |
| `kyc.max_retries` | strict int, `1..5` | `3` | `validate_kyc_fields` response metadata, `GET /client`, prompt context (not enforced as a persistent DB retry lock) |

## 5. Steps to Onboard a New Client

1. Copy `config/client.yaml` to `config/client_<operator>.yaml`.
2. Update `client`, `support`, `properties`, `kyc`, `agreement`, `payments`, `scheduling`, and `knowledge_base` with the new operator's details (never add secrets).
3. Create a dedicated policy directory (e.g., `knowledge_base_<operator>/`) containing at least one Markdown (`.md`) file.
4. Prepare an isolated SQLite database path via `PG02_DB_PATH` loaded with data matching `DATA_SCHEMA.md`.
5. Set `PG02_CLIENT_CONFIG=config/client_<operator>.yaml` and start the application.
6. Verify `GET /health` returns `{"ok": true}` and `GET /client` reflects the new operator profile.

## 6. Steps to Select, Switch, or Roll Back a Client Configuration

**Restart requirement:** Always **stop and restart** the server/container when switching clients. `app/tools/database.py` binds `DEFAULT_DB_PATH` at import time, and `MemorySaver` stores conversation history in process memory. Always switch `PG02_CLIENT_CONFIG`, `PG02_DB_PATH`, and the knowledge base together:

- **Default client (no env var required):** Leave `PG02_CLIENT_CONFIG` unset (loads `config/client.yaml`, `knowledge_base/`, and `data/pg_onboarding.db` or `/app/storage/pg_onboarding.db`).
- **Switch to second client (PowerShell):**
  ```powershell
  $env:PG02_CLIENT_CONFIG = "config/client_second.yaml"
  $env:PG02_DB_PATH = "data/harborview_demo.db"
  # Restart uvicorn after setting both variables.
  python -m uvicorn app.api:app --host 127.0.0.1 --port 8000
  ```
- **Switch to second client (Linux/Docker):**
  ```bash
  PG02_CLIENT_CONFIG=config/client_second.yaml PG02_DB_PATH=/app/storage/harborview.db
  # Restart container with a dedicated volume mounted at /app/storage.
  ```
- **Rollback to default client:** Stop the process/container, unset `PG02_CLIENT_CONFIG`, restore `PG02_DB_PATH` (or unset it to use `data/pg_onboarding.db`), and restart. Knowledge base retrieval automatically reverts to `knowledge_base/` (RAG reads files fresh from disk; no stale KB cache).
- **Database isolation guard:** `app/container_start.py` calls `validate_client_database_isolation()` and refuses to start a non-default client if `PG02_DB_PATH` is unset or points to the default client database (`data/pg_onboarding.db` or `/app/storage/pg_onboarding.db`).
- **Fail-fast behavior:** When `PG02_CLIENT_CONFIG` is explicitly set to a missing, unreadable, malformed, unsafe, or invalid file, the loader raises `ClientConfigError` with no silent fallback.

## 7. Default and Second-Client Examples

| Setting | Default (`config/client.yaml`) | Second Client (`config/client_second.yaml`) |
|---|---|---|
| `client_id` | `pg02-sunrise` | `harborview-coliving` |
| `display_name` | `Sunrise PG Homes` | `HarborView Co-Living` |
| `brand_badge` | `PG` | `HV` |
| `city` | `Hyderabad` | `Bengaluru` |
| `support.contact_hours` | `09:00-21:00` | `08:00-22:00` |
| `kyc.minimum_age` | `18` | `21` |
| `kyc.required_documents` | `AADHAAR`, `PHOTO`, `COLLEGE_ID` | `AADHAAR`, `PHOTO`, `OFFICE_ID` |
| `kyc.max_retries` | `3` | `2` |
| `payments.min_token_advance` | `1` INR | `5000` INR |
| `payments.max_token_advance` | `1000000` INR | `50000` INR |
| `scheduling.max_advance_days` | `730` | `30` |
| `knowledge_base.directory` | `knowledge_base` | `knowledge_base_second` |
| `knowledge_base.top_k` | `3` | `2` |

## 8. Data Preparation, Database Initialization, and Isolation Requirements

- Prepare client data in the 9 CSV table formats documented in `DATA_SCHEMA.md` (with masked IDs only).
- Assign a distinct `PG02_DB_PATH` per client deployment so SQLite files are completely isolated.
- **Initialize a new synthetic demo database** (reads the 9 fixture CSVs from `data/*.csv` and creates `bed_allocations`):
  ```powershell
  python -c "from pathlib import Path; from app.tools.database import initialize_database; initialize_database(Path('data/harborview_demo.db'))"
  ```
- **Real or custom client data:** `initialize_database()` always imports from `data/*.csv`. For a separate operator's own records, populate that client's isolated SQLite database externally using the schema in `DATA_SCHEMA.md` (plus `ensure_bed_allocations_table()` from `app/tools/database.py`), then set `PG02_DB_PATH` to that file. Never overwrite `data/*.csv` with real tenant PII.
- **Docker containers:** Mount a separate named volume per client container so each deployment keeps its own `/app/storage/<client>.db`.
- Startup guard (`validate_client_database_isolation()`) blocks non-default clients from accidentally opening `data/pg_onboarding.db` or `/app/storage/pg_onboarding.db`.
- Never share a single SQLite database or process memory across unrelated clients.

## 9. Knowledge-Base Customization

- Place operator-specific policy documents (`.md`) inside the directory referenced by `knowledge_base.directory`.
- Path traversal (`..`) and absolute paths are rejected; symlinks outside the corpus are ignored by `app/rag.py`.
- Example second-client corpus: `knowledge_base_second/harborview_kyc_policy.md` and `knowledge_base_second/harborview_payment_move_in_policy.md`.

## 10. Environment Variables and Secret Management

- Keep all credentials and secrets in `.env` (local) or platform secret managers (Render/Docker secrets):
  - `LLM_MODEL`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `GROQ_API_KEY`
  - `PG02_DEMO_USER`, `PG02_DEMO_PASSWORD` (≥16 chars), `PG02_DEMO_SESSION_SECRET` (≥32 chars)
  - `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`, `LANGFUSE_TRACING_ENABLED`
- Non-secret runtime selectors:
  - `PG02_CLIENT_CONFIG` (optional; defaults to `config/client.yaml`)
  - `PG02_DB_PATH` (optional; defaults to `data/pg_onboarding.db`)
- YAML files are checked at load time and rejected if they contain secret-like keys.

## 11. Local and Docker Startup Instructions

**Local (Windows PowerShell):**
```powershell
$env:PG02_CLIENT_CONFIG = "config/client_second.yaml"
$env:PG02_DB_PATH = "data/harborview_demo.db"
python -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

**Docker Compose:**
`Dockerfile` copies `config/` and `knowledge_base_second/` into the image while leaving `PG02_CLIENT_CONFIG` unset so the default Render/Compose behavior remains unchanged. To run a different client in Docker, pass `PG02_CLIENT_CONFIG=config/client_second.yaml` and mount a separate volume for `/app/storage`.

## 12. Render Deployment Considerations

- Existing live demo (`https://pg02-tenant-demo.onrender.com`) keeps default `config/client.yaml` when `PG02_CLIENT_CONFIG` is unset.
- **Auto-deploy notice:** `render.yaml` does not set `autoDeploy: false`, so pushing commits to `main` may automatically trigger a Render rebuild and redeploy of `pg02-tenant-demo`. Review changes carefully before pushing.
- To deploy a second operator on Render, create a separate Render service with its own `PG02_CLIENT_CONFIG`, `PG02_DB_PATH` (e.g., `/app/storage/harborview.db`), `PG02_DEMO_USER`, `PG02_DEMO_PASSWORD`, and `PG02_DEMO_SESSION_SECRET`.
- Remember Render Free has an ephemeral filesystem (SQLite and chat memory reset on restart). Do not expose real tenant PII on Free demo services.

## 13. Client Swap Test Instructions and Actual Results

Run the automated swap tests:
```bash
python -m pytest tests/test_client_config.py -v
```
Actual result: **`25 passed`** inside full suite (`402 passed, 2 warnings in 93.45s (0:01:33)`, exit code `0`), verifying:
- Default and second-client loading via `PG02_CLIENT_CONFIG`.
- Missing file, directory path, malformed YAML, empty YAML, unknown field, secret-key, invalid age/doc/currency/range/hours/email/path-traversal, and approval-disable rejection.
- End-to-end behavioral differences across branding, KYC age/docs/retries, `request_documents`, `collect_token_advance`, `schedule_move_in`, and client-specific RAG.
- Separate-DB data isolation and rollback back to default client behavior.

## 14. Genuine Synthetic Behavioral Examples

Captured from isolated temporary SQLite databases using `OfflineLLM` and FastAPI `TestClient` (same 19-year-old synthetic tenant age, `2000` INR payment attempt, and `45`-day move-in attempt):

**Default Client (`pg02-sunrise` / `Sunrise PG Homes`, tenant `TEN801`, `COLLEGE_ID`):**
- `hello` → `"I am the Sunrise PG Homes Tenant Onboarding and KYC Agent (Hyderabad)..."`
- `validate_kyc_fields("TEN801")` → `validation_status: "PASSED"`, `minimum_age: 18`, `max_retries: 3`, `kyc_approved: false`
- `request_documents("TEN801")` → includes `"College ID"`, `client_id: "pg02-sunrise"`
- `collect_token_advance("TEN801", 2000)` → `payment_status: "PENDING"`, `amount: 2000`, `currency: "INR"`
- `search_documents("KYC required documents")` → top source `kyc_policy.md`
- `schedule_move_in("TEN801", +45d)` → passes advance-window check (stops at missing agreement/payment prerequisites)

**Second Client (`harborview-coliving` / `HarborView Co-Living`, tenant `TEN802`, `OFFICE_ID`):**
- `hello` → `"I am the HarborView Co-Living Tenant Onboarding and KYC Agent (Bengaluru)..."`
- `validate_kyc_fields("TEN802")` → `validation_status: "REVIEW_REQUIRED"`, `checks.age_valid: false`, `minimum_age: 21`, `max_retries: 2`, `kyc_approved: false`
- `request_documents("TEN802")` → includes `"Office ID"` (no `"College ID"`), `client_id: "harborview-coliving"`
- `collect_token_advance("TEN802", 2000)` → `{"error": "Amount must be at least 5000 INR for HarborView Co-Living"}`
- `search_documents("KYC required documents")` → top source `harborview_kyc_policy.md`
- `schedule_move_in("TEN802", +45d)` → `{"error": "Move-in date exceeds the maximum advance booking window (30 days)"}`

## 15. Security Safeguards and Non-Configurable Approval Requirements

The following safeguards are enforced in code and **cannot** be disabled through YAML:
- All 8 mandatory human-approval tools (`send_message`, `request_documents`, `send_onboarding_update`, `allocate_bed`, `collect_token_advance`, `schedule_move_in`, `generate_agreement`, `generate_police_verification`).
- Persisted warden KYC approval (`tenants.onboarding_status == 'KYC_APPROVED'` and unique `kyc_reviews.warden_decision == 'APPROVED'`) before bed allocation.
- `agreement.require_owner_review` must remain `true`.
- `kyc.minimum_age` floor of `18` years and mandatory `AADHAAR` + `PHOTO` documents.
- `payments.max_token_advance` global ceiling of `1,000,000` INR.
- Secret-key rejection in YAML and metadata-only Langfuse tracing.

## 16. Troubleshooting and Rollback Instructions

| Symptom | Cause | Fix |
|---|---|---|
| `ClientConfigError: file not found` | `PG02_CLIENT_CONFIG` points to a wrong path | Fix the path relative to repo root or unset to revert to default. |
| `ClientConfigError: Malformed YAML` | Syntax error in YAML | Validate indentation/quotes and rerun `python -c "from app.config import load_client_config; load_client_config('...')"`. |
| `ClientConfigError: Secret-like key` | Credential placed in YAML | Remove key from YAML and place in `.env` or secret manager. |
| `ClientConfigError: Mandatory human-approval tools cannot be disabled` | Tool removed from `security.needs_approval` | Restore all 8 mandatory tools. |
| Rollback to default client | Stop app, unset `PG02_CLIENT_CONFIG` and restore/unset `PG02_DB_PATH`, then restart | App reverts cleanly to `config/client.yaml`, `knowledge_base/`, and default DB together. |

## 17. Known Limitations

- Single-client-per-deployment model (not shared multi-tenancy).
- Only `INR` currency and the 4 supported document types (`AADHAAR`, `PHOTO`, `COLLEGE_ID`, `OFFICE_ID`) are currently supported.
- Live LLM providers and external integrations (WhatsApp, OCR, Razorpay, calendar, PDFs) remain simulated in this demo.
- Process-local chat memory and rate limiting reset on restart.
- `ADOPTION.md` verification did not build/run Docker locally (Docker Engine is not installed on this machine) and did not redeploy the existing Render service.

## 18. Client Adoption Acceptance Checklist

- [ ] New client YAML created in `config/` with zero secrets or credentials.
- [ ] `load_client_config()` passes with zero errors.
- [ ] Dedicated `knowledge_base_<client>/` created with ≥1 `.md` policy file.
- [ ] Dedicated `PG02_DB_PATH` initialized with synthetic/authorized data matching `DATA_SCHEMA.md`.
- [ ] `GET /health` returns `{"ok": true}` and `GET /client` matches expected operator profile.
- [ ] Mandatory KYC and human-approval gates verified intact.
- [ ] Swap test (`tests/test_client_config.py`) passes after customization.
