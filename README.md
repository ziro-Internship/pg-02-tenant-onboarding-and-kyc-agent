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

## Security and Privacy

- Use synthetic data for development and testing.
- Do not upload real Aadhaar numbers or identity documents to the repository.
- Keep API keys and credentials in the `.env` file.
- Never commit `.env` or other sensitive configuration files.

## Development Status

This project is being developed as part of the Ziro.digital Agent Internship.

Implementation and testing will progress incrementally, with individual components integrated into the complete onboarding workflow.

## Repository

[PG-02 – Tenant Onboarding & KYC Agent](https://github.com/ziro-Internship/pg-02-tenant-onboarding-and-kyc-agent)

