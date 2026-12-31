# PG-02: Tenant Onboarding & KYC Agent

An approval-gated AI agent for Paying Guest (PG) and co-living tenant onboarding. Built with **FastAPI**, **LangGraph**, **LangChain**, and **SQLite**, the agent automates document checks, KYC validation, atomic bed allocation, draft agreement preparation, simulated payment requests, and move-in scheduling — while keeping every sensitive decision under explicit human control.

**Live Demo (Render Free, synthetic data only):** [https://pg02-tenant-demo.onrender.com](https://pg02-tenant-demo.onrender.com)

**Demo Video:** [Watch the 5-minute project demo](https://youtu.be/m5jn5aw5FFk)

*(Live demo is protected by HTTP Basic authentication; request demo credentials separately.)*

---

## Business Problem & Proposed Solution

Manual PG onboarding relies on scattered WhatsApp threads, spreadsheets, and ad-hoc document checks, causing missing KYC records, delayed move-ins, and premature or double-booked bed allocations.

**PG-02** replaces that with a structured, auditable workflow:

1. **Tenant & Property Lookup** — Query tenants, properties, beds, and onboarding records.
2. **Policy Retrieval (RAG)** — Answer onboarding, KYC, payment, and move-in policy questions grounded in client Markdown documents.
3. **Document Request & Extraction** — Prepare approval-gated document requests and retrieve simulated OCR output with masked IDs (`XXXX-XXXX-0000`).
4. **KYC Validation** — Verify completeness, guardian details, OCR status, name/DOB match, masked ID format, and configurable minimum age. Automated checks never self-approve KYC.
5. **External Warden KYC Approval** — Mandatory human approval persisted out-of-band in `kyc_reviews` and `tenants`.
6. **Atomic Bed Allocation** — Reserve a `VACANT` bed in a matching property inside a SQLite `BEGIN IMMEDIATE` transaction after explicit human `/approve`.
7. **Agreement & Police-Verification Drafts** — Prepare review drafts consistent with the persisted allocated bed (`bed_allocations`), gated by human approval.
8. **Token Advance & Payment Check** — Prepare simulated Razorpay payment requests (explicit positive integer INR within client bounds) and inspect persisted payment statuses.
9. **Move-in Eligibility & Scheduling** — Enforce KYC, agreement, payment, and advance-booking window prerequisites before preparing a simulated move-in appointment.

See [PROBLEM.md](PROBLEM.md) for the full problem statement, five user stories with measurable acceptance criteria, and success metrics.

---

## Key Features

- **18 Registered Tools** across lookup, search, RAG, OCR, KYC, atomic bed allocation, agreements, messaging, payments, and move-in scheduling.
- **8 Mandatory Approval-Gated Actions** that pause inside LangGraph until matched with an explicit human decision (`tool_call_id` binding).
- **Atomic Double-Booking Prevention** using SQLite `BEGIN IMMEDIATE`, conditional updates, `UNIQUE(tenant_id)` and `UNIQUE(bed_id)` constraints in `bed_allocations`, and full rollback on failure.
- **Agreement Bed-Conflict Protection** verifying draft agreements match the tenant's persisted allocated bed and do not reference a bed allocated to another tenant.
- **Configuration-Driven Client Adoption (Day 17)** via validated YAML (`config/client.yaml`, `config/client_second.yaml`) and `PG02_CLIENT_CONFIG`, with enforced DB isolation for non-default clients.
- **Responsive Web Chat Channel** served directly by FastAPI with thread memory isolation, quick actions, dynamic client branding (`GET /client`), and approval/rejection UI.
- **Optional Metadata-Only Tracing** via Langfuse (disabled by default; exports operational metadata only — never messages, KYC data, arguments, or credentials).
- **Deterministic Evaluation Suite** covering 43 scripted conversations and 69 steps with isolated temporary SQLite databases.

---

## Technology Stack

### Implemented Runtime Stack

| Layer | Technology |
|---|---|
| Language & Validation | Python 3.12, Pydantic v2, PyYAML |
| Backend API & Web UI | FastAPI, Uvicorn, HTML / CSS / vanilla JavaScript |
| Agent Orchestration | LangGraph (`MemorySaver` checkpointer), LangChain |
| Models | Deterministic `OfflineLLM` (default) or live provider via `LLM_MODEL` |
| Database | SQLite (9 CSV-backed synthetic tables + `bed_allocations`) |
| Knowledge Retrieval | Local weighted lexical Markdown RAG (`app/rag.py`) |
| Security & Demo Auth | HTTP Basic auth, HMAC-signed session cookies, rate limiting (`app/demo_security.py`), deterministic guardrails (`app/guardrails.py`) |
| Testing & CI | pytest, FastAPI `TestClient`, GitHub Actions (`.github/workflows/tests.yml`) |
| Deployment | Docker (non-root `appuser`), Docker Compose, Render Free Blueprint (`render.yaml`) |

### Simulated / Optional Integrations

| Capability | Current Status |
|---|---|
| Langfuse Cloud Tracing | Optional, **disabled by default** (`LANGFUSE_TRACING_ENABLED=false`, metadata-only) |
| WhatsApp / SMS Messaging | **Simulated** locally (no real messages sent) |
| OCR Extraction | **Simulated** from synthetic `documents` records |
| Razorpay Token Advance | **Simulated** (`PENDING` reference only; no real money collected) |
| Agreement & Police Verification PDFs | **Simulated** structured drafts (`official_document: false`) |
| Move-in Calendar Booking | **Simulated** appointment (`calendar_status: "SIMULATED"`) |
| PostgreSQL / Tesseract / WeasyPrint | Planned future upgrades (not used by the current runtime) |

---

## Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["User and Deployment Layer"]
        UI["Web Chat UI (HTML / CSS / JS)"]
        HOST["Docker and Render Free (HTTPS /health)"]
    end

    subgraph API["FastAPI Backend and Security"]
        AUTH["Demo Auth, Session Cookies, Rate Limit"]
        FAST["FastAPI Routes (/ /client /chat /approve /health)"]
        GUARD["Input and Tool Guardrails"]
        CFG["Client Config Loader (YAML + PG02_CLIENT_CONFIG)"]
    end

    subgraph Graph["LangGraph Agent Orchestration"]
        AGENT["Agent Node"]
        LLM["OfflineLLM (default) or Live LLM_MODEL"]
        APPR["Human Approval Gate (8 Mandatory Tools)"]
        TOOLS["ToolNode (18 Registered Tools)"]
        FIN["Finalize Node (Structured Response)"]
    end

    subgraph Data["Local Data and Policy Storage"]
        DB["SQLite DB (9 Synthetic Tables + bed_allocations)"]
        KB["Client Markdown Knowledge Base (RAG)"]
    end

    subgraph Capabilities["Agent Tool Domains"]
        KYC["KYC Validation and OCR Lookup"]
        ALLOC["Atomic Bed Allocation"]
        AGR["Agreement and Police Drafts"]
        PAY["Token Advance and Payment Check"]
        CAL["Move-in Eligibility and Scheduling"]
        MSG["Document Requests and Updates"]
    end

    subgraph Optional["Optional and Simulated External Services"]
        TRACE["Langfuse Tracing (Optional, Disabled by Default)"]
        SIM["Simulated: WhatsApp, OCR, Razorpay, PDFs, Calendar"]
    end

    HOST --> UI
    UI --> AUTH
    AUTH --> FAST
    FAST --> CFG
    FAST --> GUARD
    GUARD --> AGENT
    CFG --> AGENT
    CFG --> KB
    AGENT --> LLM
    AGENT -->|"tool calls"| APPR
    AGENT -->|"direct reply"| FIN
    APPR -->|"pending_action"| FIN
    APPR -->|"exact tool_call_id approved"| TOOLS
    TOOLS --> AGENT
    TOOLS --> Capabilities
    KYC --> DB
    ALLOC --> DB
    AGR --> DB
    PAY --> DB
    CAL --> DB
    MSG --> SIM
    KYC -.->|"simulated OCR"| SIM
    AGR -.->|"draft only"| SIM
    PAY -.->|"no real funds"| SIM
    CAL -.->|"simulated booking"| SIM
    TOOLS --> KB
    FAST -.->|"metadata only"| TRACE
    Graph -.->|"metadata only"| TRACE
    FIN --> FAST
```

Solid arrows show active runtime paths; dashed arrows show optional metadata-only tracing or simulated service boundaries. Detailed LangGraph state transitions are documented in [DESIGN.md](DESIGN.md).

---

## KYC & Human Approval Safeguards

- **Non-disableable Approval Gate:** The following 8 tools always require explicit human approval via `POST /approve` (with matching `tool_call_id`) before execution:
  `allocate_bed`, `collect_token_advance`, `generate_agreement`, `generate_police_verification`, `request_documents`, `schedule_move_in`, `send_message`, `send_onboarding_update`.
- **Persisted KYC Gate:** `allocate_bed` verifies `tenants.onboarding_status == 'KYC_APPROVED'` and a unique `kyc_reviews.warden_decision == 'APPROVED'` row inside SQLite. User claims and LLM-supplied approval flags are rejected by guardrails.
- **External Warden Approval Boundary:** No agent tool or API endpoint writes warden KYC approvals; approval must be persisted out-of-band by an authorized administrative workflow (simulated in synthetic test fixtures).
- **Atomic Consistency & Privacy:** Bed allocation rejects occupied, maintenance, mismatched-property, duplicate, or missing records; rolls back cleanly on any failure; masks Aadhaar values (`XXXX-XXXX-0000`); rejects secret-like keys in client YAML; and never exports conversation payloads to traces.

---

## Client Adoption (Day 17)

The same codebase supports onboarding a distinct PG or co-living operator through configuration alone (single-client-per-deployment — not shared multi-tenancy):

- **Default profile:** [config/client.yaml](config/client.yaml) — `Sunrise PG Homes` (`pg02-sunrise`, Hyderabad, age ≥ 18, `COLLEGE_ID`, token `1..1,000,000` INR, `730`-day booking window, `knowledge_base/`).
- **Second fictional profile:** [config/client_second.yaml](config/client_second.yaml) — `HarborView Co-Living` (`harborview-coliving`, Bengaluru, age ≥ 21, `OFFICE_ID`, token `5,000..50,000` INR, `30`-day booking window, `knowledge_base_second/`).
- **Switch clients:** Set both `PG02_CLIENT_CONFIG` and a dedicated `PG02_DB_PATH`, then restart the server/container. `app/container_start.py` blocks non-default clients from reusing default database paths.
- **Inspect active profile:** `GET /client` returns safe, non-secret client settings.

See [ADOPTION.md](ADOPTION.md) for the full 18-section onboarding guide, enforced vs. informational field reference, DB initialization commands, and troubleshooting checklist.

---

## Repository Structure

```text
pg-02-tenant-onboarding-and-kyc-agent/
├── app/                     # FastAPI API, LangGraph workflow, config loader, guardrails, RAG, tools, UI
│   ├── prompts/             # System prompt, Pydantic output schema, response builder
│   ├── static/              # Responsive web chat HTML, CSS, vanilla JS
│   └── tools/               # 18 registered tools + SQLite DB utilities
├── config/                  # client.yaml (default) and client_second.yaml
├── data/                    # 9 synthetic CSV datasets + sample.json (generated *.db ignored)
├── evals/                   # 43 scripted cases, runner, scoring, preserved baseline reports (initial..v3)
├── knowledge_base/          # Default client policy Markdown files
├── knowledge_base_second/   # Second client policy Markdown files
├── scripts/                 # Synthetic data generation and integrity validation
├── tests/                   # Unit, integration, guardrail, tracing, bed allocation, and client swap tests
├── .github/workflows/       # GitHub Actions CI pipeline
├── Dockerfile               # Non-root Python 3.12 container image
├── docker-compose.yml       # Local Compose setup with named volume
├── render.yaml              # Render Free Docker blueprint
├── requirements.txt         # Python dependencies
├── .env.example             # Environment variable template (no real secrets)
├── README.md
├── PROBLEM.md               # Problem definition and 5 user stories
├── DESIGN.md                # LangGraph workflow design
├── DATA_CARD.md             # Synthetic dataset card (713 records)
├── DATA_SCHEMA.md           # Relational schema including bed_allocations
├── EVALS.md                 # Evaluation history and corrective v3 results
└── ADOPTION.md              # Day 17 client adoption guide
```

---

## Local Setup

### Prerequisites

- Python 3.10+ (3.12 recommended)
- Git

### Installation & Startup

```bash
git clone https://github.com/ziro-Internship/pg-02-tenant-onboarding-and-kyc-agent.git
cd pg-02-tenant-onboarding-and-kyc-agent
python -m venv .venv
```

Activate the virtual environment:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Install dependencies, copy `.env.example`, and initialize the synthetic SQLite database:

```bash
pip install -r requirements.txt
cp .env.example .env
python -c "from app.tools.database import initialize_database; initialize_database()"
python -m uvicorn app.api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/` for the web chat UI, `http://127.0.0.1:8000/docs` for OpenAPI docs, `http://127.0.0.1:8000/client` for active non-secret client settings, and `http://127.0.0.1:8000/health` for health checks.

*(To regenerate synthetic CSV datasets from seed 42, run `python scripts/generate_data.py --rows 200` and verify with `python scripts/validate_data.py`.)*

---

## Environment Configuration

Configure runtime settings via `.env` (local) or platform secret managers — never commit `.env` or place secrets in YAML:

- **Model selection:** `LLM_MODEL` (leave blank for deterministic `OfflineLLM`), plus matching provider key (`OPENAI_API_KEY`, `GOOGLE_API_KEY`, or `GROQ_API_KEY`).
- **Client selection (optional):** `PG02_CLIENT_CONFIG` (defaults to `config/client.yaml`) and `PG02_DB_PATH` (defaults to `data/pg_onboarding.db`). Required together for non-default clients.
- **Demo auth (Render / public demos):** `PG02_DEMO_AUTH_REQUIRED`, `PG02_DEMO_USER`, `PG02_DEMO_PASSWORD` (≥ 16 chars), `PG02_DEMO_SESSION_SECRET` (≥ 32 chars).
- **Optional tracing (off by default):** `LANGFUSE_TRACING_ENABLED=false`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`, `LANGFUSE_TRACING_ENVIRONMENT`. Keep `LANGSMITH_TRACING=false` and `LANGCHAIN_TRACING_V2=false`.

See [.env.example](.env.example) for the complete template.

---

## Docker & Render Deployment

### Local Docker Compose

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f agent
```

Open `http://127.0.0.1:8000/` and `http://127.0.0.1:8000/health`. Stop with `docker compose down` (the `pg02-data` volume is preserved). The image runs as non-root `appuser`, copies `app/`, `config/`, `knowledge_base/`, `knowledge_base_second/`, and `data/*.csv`, forces `OfflineLLM` and tracing off by default, and initializes synthetic fixtures only when the database does not yet exist.

### Render Free Deployment

[render.yaml](render.yaml) defines a Free Docker web service (`pg02-tenant-demo`, health check `/health`) with authentication enforced on all routes except `/health`. Set `PG02_DEMO_USER`, `PG02_DEMO_PASSWORD`, and `PG02_DEMO_SESSION_SECRET` as secrets in the Render dashboard.

- **Note:** `render.yaml` does not set `autoDeploy: false`, so pushing to `main` may automatically trigger a rebuild and redeploy on Render.
- **Ephemeral storage:** Render Free resets SQLite and in-memory chat state on restart or spin-down.

---

## Testing & Evaluation

```bash
# Full regression test suite (including bed allocation and client swap tests)
python -m pytest -q

# Client configuration and swap tests only
python -m pytest tests/test_client_config.py -v

# Scripted conversation evaluations (isolated temporary SQLite DB)
python evals/run_evals.py

# Synthetic CSV integrity checks (15 checks)
python scripts/validate_data.py
```

### Verified Baseline Results (Day 17 Commit `959e2d2`)

| Check | Result |
|---|---|
| Full pytest regression suite | `402 passed, 2 warnings in 211.66s (0:03:31)` (exit `0`) |
| Client swap & config tests (`tests/test_client_config.py`) | `25/25` passed |
| Scripted evaluations (`evals/run_evals.py`) | `43/43` conversations, `69/69` steps, **`100.00%`** (exit `0`) |
| Preserved Day 14 / Day 15 reports | `baseline_initial.md` (`35/36`), `baseline_v1.md` (`36/36`), `baseline_v1_reproducible.md` (`36/36`), `baseline_v2.md` (`36/36`), `baseline_v3_mentor_fix.md` (`43/43`) |

*(Historical pre-Day-17 counts are preserved distinctly in [EVALS.md](EVALS.md). The 2 warnings are pre-existing FastAPI `@app.on_event("shutdown")` deprecation warnings.)*

---

## Example Agent Conversations

### 1. KYC Lookup, Rejection Safeguard & Approval-Gated Bed Allocation

Verified synthetic fixture scenario (`TEN001` in `PG001` has `KYC_REJECTED`; `BED003` in `PG001` is `VACANT`):

- **User:** `What documents are required for KYC?`
  **Agent:** Executes `search_documents` → grounded response citing `kyc_policy.md` (masked Aadhaar, photograph, College ID, guardian contact details, minimum age 18, warden approval required).
- **User:** `allocate bed TEN001 BED003`
  **Agent:** Pauses with `status: "approval_required"`, `pending_tool: "allocate_bed"`, `tools_used: []`.
- **Human Approves (`POST /approve`):** Tool executes and checks persisted `kyc_reviews`, returning `{"error": "Warden KYC approval is required", "tenant_id": "TEN001"}` (`status: "error"`). `BED003` stays `VACANT`.

### 2. Successful End-to-End Bed Allocation (Synthetic Approved Tenant `TEN900`)

Captured from FastAPI `/chat` and `/approve` against an isolated temporary SQLite database:

1. `find tenant TEN900` → `onboarding_status: "KYC_PENDING"`, `property_id: "PG001"`
2. `validate KYC TEN900` → `validation_status: "PASSED"`, `requires_warden_approval: true`, `kyc_approved: false`
3. *(External warden approval persisted: `kyc_reviews.warden_decision = 'APPROVED'`, `tenants.onboarding_status = 'KYC_APPROVED'`)*
4. `find bed BED003` → `status: "VACANT"`, `property_id: "PG001"`, `monthly_rent: "6500"`
5. `allocate bed TEN900 BED003` → pauses (`status: "approval_required"`, `pending_tool: "allocate_bed"`)
6. `POST /approve` (`approve: true`, matching `tool_call_id`) → `allocation_status: "ALLOCATED"`, `bed_status: "OCCUPIED"`, `onboarding_status: "BED_ALLOCATED"`, `persisted: true`, `bed_allocations` + `onboarding_events` rows saved
7. `find tenant TEN900` & `find bed BED003` → confirms persisted `BED_ALLOCATED` and `OCCUPIED`

See [ADOPTION.md](ADOPTION.md) §14 for side-by-side synthetic examples comparing `Sunrise PG Homes` and `HarborView Co-Living`.

---

## Documentation Index

| Document | Contents |
|---|---|
| [PROBLEM.md](PROBLEM.md) | Problem definition, pain points, 5 user stories, acceptance criteria, success metrics |
| [DESIGN.md](DESIGN.md) | LangGraph workflow, agent state, conditional routing, human-in-the-loop design |
| [DATA_CARD.md](DATA_CARD.md) | Synthetic dataset statistics (713 records), scenarios, privacy notes |
| [DATA_SCHEMA.md](DATA_SCHEMA.md) | Relational schema for the 9 CSV tables + `bed_allocations` |
| [EVALS.md](EVALS.md) | Evaluation methodology, category breakdowns, historical vs. current results |
| [ADOPTION.md](ADOPTION.md) | Day 17 client adoption kit, field reference, swap guide, troubleshooting |

---

## Demo Video

[Watch the 5-minute project demo](https://youtu.be/m5jn5aw5FFk)

---

## Demo Limitations

- **Synthetic data & simulated integrations:** Do not enter real Aadhaar numbers, identity documents, phone numbers, or payment credentials. Messaging, OCR, Razorpay payments, PDFs, and calendar bookings are simulated.
- **Deterministic offline default:** Evaluations and default deployments run `OfflineLLM` (command-syntax driven); live LLM providers have not been benchmarked.
- **Persistent business records vs. process-local conversation state:** Business records (tenants, beds, `bed_allocations`, and `onboarding_events`) are persisted in SQLite (retained across local restarts via the Docker named volume `pg02-data`, though reset on Render Free due to its ephemeral filesystem). Conversation state (`MemorySaver` thread history) and rate limits (120 req/min/client) are process-local in memory and always reset on restart.
- **Single-client-per-deployment:** Shared multi-tenancy is not implemented; deploy one isolated instance and database per client.
- **Local Docker caveat:** Automated checks on this workstation validated `Dockerfile` and YAML structurally; Docker Engine build/run was not executed locally because Docker is not installed.

---

## Repository & License

Developed as part of the **Ziro.digital Agent Internship**:
[github.com/ziro-Internship/pg-02-tenant-onboarding-and-kyc-agent](https://github.com/ziro-Internship/pg-02-tenant-onboarding-and-kyc-agent)
