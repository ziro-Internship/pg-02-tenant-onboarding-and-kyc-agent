# PG-02: Tenant Onboarding & KYC Agent

An AI-powered tenant onboarding and KYC automation system designed for hostels and Paying Guest (PG) accommodations.

## Overview

Tenant onboarding in PG accommodations often involves collecting identity documents, verifying tenant information, preparing rental agreements, and managing payments. Handling these activities manually can lead to delays, incomplete documentation, and compliance risks.

The **Tenant Onboarding & KYC Agent** aims to streamline this process through automated document collection, information extraction, KYC validation, approval workflows, and agreement generation.

## Problem Statement

PG owners and property managers commonly face challenges such as:

- Delays in collecting tenant identity documents.
- Incomplete or incorrect KYC information.
- Manual verification of tenant details.
- Delays in bed allocation and agreement preparation.
- Difficulty maintaining organized tenant records.

## Proposed Solution

The system is designed to provide a structured onboarding workflow:

1. **Document Collection** – Request identity documents and required details from tenants.
2. **Information Extraction** – Extract relevant information from submitted documents using OCR.
3. **KYC Validation** – Check document completeness, age requirements, and consistency of tenant information.
4. **Approval Workflow** – Send validated KYC details to the warden for approval.
5. **Bed Allocation** – Allocate an available bed after the required approval.
6. **Agreement Generation** – Generate rental agreements and police verification documents.
7. **Payment Collection** – Facilitate token advance and rent collection through Razorpay.
8. **Tenant Record Creation** – Store the completed onboarding information.

## Key Features

- Automated KYC document collection.
- OCR-based identity information extraction.
- Tenant information validation.
- Warden approval before bed allocation.
- Automated rental agreement generation.
- Payment integration using Razorpay Test Mode.
- Structured tenant data management.

*Note: These describe the intended project capabilities. Individual features will be implemented and tested during development.*

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Agent Workflow | LangGraph |
| LLM Integration | LangChain |
| Backend API | FastAPI |
| Database | PostgreSQL |
| Document Extraction | Tesseract / PaddleOCR |
| Messaging | WhatsApp Cloud API |
| Payment Integration | Razorpay |
| PDF Generation | Jinja2, WeasyPrint |
| Evaluation & Monitoring | Langfuse |

## Project Structure

```text
pg-02-tenant-onboarding-and-kyc-agent/
│
├── app/                  # Application logic
├── config/               # Configuration files
├── data/                 # Generated project data
├── evals/                # Evaluation components
├── scripts/              # Utility and data generation scripts
├── tests/                # Test cases
│
├── .env.example          # Environment variable template
├── .gitignore
├── requirements.txt      # Python dependencies
├── README.md
├── PROBLEM.md
├── DATA_SCHEMA.md
├── DATA_CARD.md
├── DESIGN.md
└── EVALS.md
```

## Installation and Setup

### Prerequisites

- Python 3.10 or later
- Git
- Visual Studio Code (recommended)

### 1. Clone the Repository

```bash
git clone https://github.com/ziro-Internship/pg-02-tenant-onboarding-and-kyc-agent.git
cd pg-02-tenant-onboarding-and-kyc-agent
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv
```

### 3. Activate the Environment

**Windows PowerShell:**

```powershell
.venv\Scripts\Activate.ps1
```

**Windows Command Prompt:**

```cmd
.venv\Scripts\activate.bat
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure Environment Variables

**Windows PowerShell:**

```powershell
Copy-Item .env.example .env
```

Add the required configuration values to `.env` when needed.

### 6. Generate Sample Data

```bash
python scripts/generate_data.py --rows 200
```

### 7. Run the Application

Run the workflow:

```bash
python -m app.graph
```

Start the API server:

```bash
uvicorn app.api:app --reload
```

The API documentation, if the API starts successfully, is available at:

```text
http://127.0.0.1:8000/docs
```

### 8. Run Tests

```bash
pytest -q
```

## Langfuse Tracing

Tracing is disabled by default and exports metadata only. To opt in, set:

```dotenv
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://us.cloud.langfuse.com
LANGFUSE_TRACING_ENVIRONMENT=development
LANGFUSE_TRACING_ENABLED=true
```

The named API, graph, model, approval, and tool observations record only
allowlisted operational metadata (status, duration, counts, node, and model
mode). Messages, KYC data, credentials, tool arguments, outputs, and thread
identifiers are never exported. Evaluation traces are also off by default; set
`PG02_EVAL_TRACING_ENABLED=true` and `LANGFUSE_TRACING_ENABLED=true` to opt in.
They add only synthetic case and step markers. Use a
separate Langfuse environment for each deployment stage.

## Security and Privacy

- Use synthetic data for development and testing.
- Do not upload real Aadhaar numbers or identity documents to the repository.
- Keep API keys and credentials in the `.env` file.
- Never commit `.env` or other sensitive configuration files.

## Docker deployment

With Docker Engine and Compose installed, run from the project directory:

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f agent
```

Open http://127.0.0.1:8000/ and check http://127.0.0.1:8000/health.
Stop the container with `docker compose down`; the named `pg02-data` volume
is retained. Startup initializes the synthetic CSV fixtures only when the
database does not already exist. The container uses a non-root user, disables
tracing and runs the offline model by default. It does not load `.env` or copy
local databases into the image. Chat history is in memory and is lost on restart.

### Render Free demo

The included `render.yaml` describes a Free Docker web service with `/health`
as its health check. Configure `PG02_DEMO_USER`, `PG02_DEMO_PASSWORD` (at least
16 characters), and `PG02_DEMO_SESSION_SECRET` (at least 32 random characters)
as secrets in Render; do not commit them. Render supplies `PORT`. Render mode
requires HTTP Basic authentication for the UI, static assets and API, sets
secure session cookies, isolates conversations per browser session, disables
tracing, and forces the offline model. `/health` stays public. Deploy only
synthetic data and keep all external integrations simulated.

The application rate limit is process-local (120 requests per client address
per minute); proxy addressing may aggregate visitors and restarts clear limits
and sessions. Use one instance and HTTPS, and apply platform-level abuse controls
for stronger protection. Render Free's filesystem is ephemeral: SQLite and
in-memory conversation state are reset on restart or spin-down. Local Compose
continues to use its named volume and loopback port 8000. No public demo URL has
been verified yet.

## Development Status

This project is being developed as part of the Ziro.digital Agent Internship.

Implementation and testing will progress incrementally, with individual components integrated into the complete onboarding workflow.

## Repository

[PG-02 – Tenant Onboarding & KYC Agent](https://github.com/ziro-Internship/pg-02-tenant-onboarding-and-kyc-agent)

## Web Chat Channel (Day 12)

The project includes a responsive browser-based chat channel
served directly by FastAPI.

### Start the web channel

Run the following command:

    python -m uvicorn app.api:app --host 127.0.0.1 --port 8000

Open http://127.0.0.1:8000/ in your browser.

### Supported features

- Responsive browser-based chat interface.
- Unique conversation thread identifiers.
- Conversation memory and thread isolation.
- Knowledge base retrieval with source references.
- Synthetic tenant and payment record lookup.
- Human approval and rejection controls.
- Pending tool name and argument inspection.
- Tool-call ID matching for browser approval.
- Structured response status and executed tool display.
- Input validation and error handling.
- Loading indicators and API connection status.
- New conversation functionality.

### Example commands

- hello
- What documents are required for KYC?
- My tenant ID is TEN001
- What is my tenant ID?
- find tenant TEN002
- check payment PAY001
- send TestUser: Synthetic message
- allocate bed TEN900 BED003
- collect token advance TEN002 2000

### Channel architecture

| Endpoint | Purpose |
|---|---|
| GET / | Web chat interface |
| GET /static/styles.css | Frontend styling |
| GET /static/chat.js | Frontend logic |
| GET /health | API health |
| POST /chat | Submit a user message |
| POST /approve | Approve or reject a pending action |

The frontend uses HTML, CSS and vanilla JavaScript.
No additional frontend dependencies are required.

### Safety and limitations

This channel is intended for local demonstration using
synthetic data. Messaging and payments remain simulated.

Sensitive tool execution is controlled by the existing
LangGraph approval and validation workflow.

Browser approval requests include the pending tool-call ID.
Legacy API clients may omit this field for compatibility.

Conversation memory is process-local. Reloading the page
starts a new browser conversation.

The optional demo authentication is not production identity management.
Do not enter real tenant identity documents or payment credentials.

### Channel tests

Run:

    python -m pytest tests/test_web_channel.py -v

## Real Synthetic Agent Conversation Example

The following end-to-end transcript was captured directly from the FastAPI `/chat` and `/approve` endpoints running `OfflineLLM` against an isolated temporary SQLite database initialized from the synthetic CSV fixtures plus a synthetic tenant `TEN900` (`PG001`). No real tenant data or shared database was modified.

1. **Tenant lookup** — `POST /chat`: `find tenant TEN900`
   - Tool executed: `lookup_tenant`
   - Result: `onboarding_status: "KYC_PENDING"`, `property_id: "PG001"`
2. **Automated KYC validation** — `POST /chat`: `validate KYC TEN900`
   - Tool executed: `validate_kyc_fields`
   - Result: `validation_status: "PASSED"`, all 7 checks `true`, `requires_warden_approval: true`, `kyc_approved: false`
   - Next action: `"Obtain human warden approval before proceeding."`
3. **Warden KYC approval persisted** (out-of-band human action in synthetic DB)
   - Updated: `kyc_reviews.warden_decision = 'APPROVED'` (`reviewed_by = 'Warden_001'`), `tenants.onboarding_status = 'KYC_APPROVED'`
4. **Vacant bed lookup** — `POST /chat`: `find bed BED003`
   - Tool executed: `lookup_bed`
   - Result: `bed_id: "BED003"`, `property_id: "PG001"`, `room_number: "102"`, `bed_number: "A"`, `monthly_rent: "6500"`, `status: "VACANT"`
5. **Bed allocation requested (pauses for human approval)** — `POST /chat`: `allocate bed TEN900 BED003`
   - HTTP `200`, `tools_used: []`, `status: "approval_required"`, `intent: "bed_allocation"`, `requires_approval: true`
   - `pending_action`: `{"name": "allocate_bed", "args": {"tenant_id": "TEN900", "bed_id": "BED003"}, "id": "call_3196e5b9", "type": "tool_call"}`
6. **Human approves allocation** — `POST /approve`: `{"thread_id": "demo-onboarding-ten900", "approve": true, "tool_call_id": "call_3196e5b9"}`
   - HTTP `200`, `pending_action: null`, `status: "completed"`, `tools_used: ["allocate_bed"]`
   - Result payload:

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

   - Next action: `"Prepare the rental agreement draft and obtain PG-owner approval."`
7. **Post-allocation persistence verified** — `find tenant TEN900` and `find bed BED003`
   - `tenants.onboarding_status`: `"BED_ALLOCATED"`
   - `beds.status`: `"OCCUPIED"`
   - `bed_allocations` row: `('ALLOC_F916D8E18545', 'TEN900', 'BED003', 'PG001', '6500', '2026-12-29T08:11:18+00:00', 'ALLOCATED')`
   - `onboarding_events` row: `('EVT_12AAC1660DFB', 'TEN900', 'BED_ALLOCATED', 'Bed BED003 allocated to tenant TEN900.', 'AGENT')`

See [EVALS.md](EVALS.md) and [evals/baseline_v3_mentor_fix.md](evals/baseline_v3_mentor_fix.md) for the full corrective evaluation results, historical vs. current test counts, and preserved Day 14/15/v3 reports.

## Client Adoption Kit (Day 17)

The same codebase supports onboarding a different PG or co-living operator through configuration alone — no source code changes required:

- Default profile: `config/client.yaml` (`Sunrise PG Homes`, Hyderabad, age ≥18, `COLLEGE_ID`, `knowledge_base/`)
- Second fictional client profile: `config/client_second.yaml` (`HarborView Co-Living`, Bengaluru, age ≥21, `OFFICE_ID`, `knowledge_base_second/`)
- Switch clients by setting `PG02_CLIENT_CONFIG=config/client_second.yaml` and a separate `PG02_DB_PATH`.
- Inspect active non-secret client settings at `GET /client`.
- Mandatory KYC, human approval, and security safeguards cannot be disabled via configuration.

See [ADOPTION.md](ADOPTION.md) for the complete onboarding guide, field reference, verification results, and troubleshooting checklist.
