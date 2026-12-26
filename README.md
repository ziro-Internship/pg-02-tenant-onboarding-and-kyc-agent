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
