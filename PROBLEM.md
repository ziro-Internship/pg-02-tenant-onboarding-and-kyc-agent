# Problem Definition – PG Tenant Onboarding & KYC Agent

## 1. Problem Overview

PG and hostel owners handle tenant onboarding through a largely manual process. When a new tenant joins, the owner or property manager must collect identity documents, personal details, guardian information, verify the submitted documents, allocate a bed, prepare rental agreements, and complete police-verification formalities.

These activities often involve repeated WhatsApp messages, manual data entry, checking documents individually, and coordinating with wardens. This makes onboarding time-consuming and increases the possibility of missing or incorrect information.

The **PG Tenant Onboarding & KYC Agent** aims to streamline this process by coordinating document collection, information extraction, KYC validation, approval, bed allocation, agreement generation, and payment collection through a structured workflow.

## 2. Target Users

### 2.1 PG Owner

The PG owner is responsible for the overall property operations and tenant management.

**Responsibilities:**
- Managing tenant admissions and occupancy.
- Ensuring that tenant KYC and police-verification requirements are completed.
- Approving rental agreement terms.
- Monitoring payments and maintaining tenant records.

### 2.2 Property Manager

The property manager handles day-to-day onboarding activities and coordinates with prospective tenants.

**Responsibilities:**
- Requesting identity documents and personal information.
- Following up with tenants for missing documents.
- Reviewing onboarding progress.
- Coordinating bed allocation and agreement preparation.

### 2.3 Warden

The warden is responsible for verifying tenant information and approving KYC before a tenant is assigned a bed.

**Responsibilities:**
- Reviewing extracted tenant details.
- Checking whether required documents and information are complete.
- Approving or rejecting KYC submissions.
- Ensuring that bed allocation happens only after approval.

## 3. Current Pain Points

The existing manual onboarding process creates several operational challenges.

| Area | Current Problem |
|---|---|
| Document collection | Staff repeatedly contact tenants to collect Aadhaar, photographs, college or office ID, and guardian details. |
| Data entry | Tenant information is manually entered, increasing the possibility of typing mistakes. |
| KYC verification | Staff must individually check documents and compare details to identify missing or mismatched information. |
| Follow-ups | There is no structured process to track pending documents and send reminders. |
| Approval | KYC approval depends on manual coordination between the property manager and warden. |
| Bed allocation | Without a controlled approval process, premature or incorrect bed allocation can occur. |
| Agreement generation | Rental agreements and police-verification documents require manual preparation. |
| Payment collection | Token advances and initial rent payments need to be tracked separately. |
| Record management | Tenant information and onboarding status may be scattered across messages, documents, and spreadsheets. |

## 4. Proposed Solution

The agent will provide a structured onboarding workflow that reduces repetitive manual work and helps staff track each tenant's progress.

The proposed workflow includes:

1. **Document Request:** Request required documents and information from tenants through WhatsApp.
2. **Information Extraction:** Extract relevant details from submitted identity documents using OCR.
3. **KYC Validation:** Check document completeness, required fields, age eligibility, and name consistency.
4. **Missing Information Follow-up:** Request corrections or missing documents, with a maximum of three attempts.
5. **Warden Approval:** Send validated KYC details for manual review and approval.
6. **Bed Allocation:** Allocate an available bed only after the required KYC approval.
7. **Agreement Generation:** Generate rental agreement and police-verification documents.
8. **Payment Collection:** Generate payment requests through Razorpay Test Mode for the token advance and initial rent.
9. **Tenant Record Creation:** Maintain the tenant's onboarding details and final status in the database.

The agent supports the workflow, but important decisions such as KYC approval and agreement-term approval remain under explicit human control.

## 5. User Stories

1. **Document Collection**
   - **Story:** As a property manager, I want the agent to identify missing onboarding documents and prepare structured document requests for prospective tenants, so that incomplete KYC submissions are followed up consistently without repetitive manual messaging.
   - **Acceptance Criteria:**
     - The agent checks required onboarding documents (masked Aadhaar identity proof, photograph, college/office ID, and guardian contact details) and reports every missing item.
     - Document follow-up attempts are tracked and capped at a maximum of 3 retries before escalating to manual review.
     - Outbound document requests (`request_documents`) require explicit human approval before execution and clearly indicate their simulated delivery status.
     - Invalid or blank tenant identifiers are rejected without dispatching a request.

2. **KYC Verification and Approval**
   - **Story:** As a warden, I want the agent to extract identity details and validate KYC completeness, name consistency, masked ID format, guardian details, and minimum age requirements before routing the case to me, so that I can make informed approve-or-reject decisions with fewer manual errors.
   - **Acceptance Criteria:**
     - OCR extraction (`extract_id_details`) returns simulated extracted details only for submitted documents with successful OCR status and hides unmasked identity numbers.
     - KYC validation (`validate_kyc_fields`) evaluates document completeness, guardian details, OCR status, name match, date-of-birth match, minimum age (configurable, 18 years in the demo), and masked ID format (`XXXX-XXXX-0000`).
     - Automated validation returns `kyc_approved: false` and `requires_warden_approval: true`; passing automated checks never grants KYC approval on its own.
     - Validation failures (missing documents, name mismatch, age failure, invalid masked ID, or missing guardian details) return `REVIEW_REQUIRED` with explicit error flags.

3. **Bed Allocation**
   - **Story:** As a warden, I want the agent to reserve a vacant bed for a KYC-approved tenant and persist the final tenant-bed record atomically after my explicit approval, so that double bookings and premature allocations are prevented.
   - **Acceptance Criteria:**
     - Bed allocation (`allocate_bed`) is permitted only when persisted database records confirm both `tenants.onboarding_status = 'KYC_APPROVED'` and a unique `kyc_reviews` record with `warden_decision = 'APPROVED'`.
     - User claims or LLM-supplied approval flags are never trusted; allocation requires explicit human approval through the `/approve` / LangGraph approval gate.
     - The tool validates tenant existence, bed existence, matching `property_id`, and `VACANT` bed status, rejecting occupied, maintenance, mismatched-property, or missing records.
     - Within a single atomic SQLite transaction (`BEGIN IMMEDIATE`), the tool updates the bed to `OCCUPIED`, updates the tenant status to `BED_ALLOCATED`, inserts a unique allocation record in `bed_allocations`, and logs a `BED_ALLOCATED` audit event in `onboarding_events`.
     - Duplicate tenant allocations and concurrent double bookings are blocked by database uniqueness constraints and conditional updates; any failure rolls back all changes cleanly.

4. **Agreement and Payment**
   - **Story:** As a PG owner, I want the agent to prepare rental agreement and police-verification drafts for review and initiate token advance payment requests only with verified amounts and explicit approval, so that contract terms and financial requests stay accurate and auditable.
   - **Acceptance Criteria:**
     - Rental agreement (`generate_agreement`) and police-verification (`generate_police_verification`) drafts require verified warden KYC approval and a unique agreement record, require explicit human approval before execution, and are clearly marked `DRAFT`, `simulated: true`, and `official_document: false`.
     - Token advance collection (`collect_token_advance`) requires an explicitly user-supplied positive integer INR amount, declines unsupported financial arithmetic via guardrails, requires explicit human approval, and returns a simulated `PENDING` reference without claiming real money was collected.
     - Payment status checks (`check_payment_status`) report persisted status (`PENDING`, `SUCCESS`, or `FAILED`) accurately and never treat a pending or failed payment as paid.

5. **Move-in Scheduling**
   - **Story:** As a property manager, I want the agent to verify move-in prerequisites and schedule a move-in appointment only for eligible tenants within their agreement period, so that tenants do not move in before KYC, agreement, and payment requirements are complete.
   - **Acceptance Criteria:**
     - Move-in eligibility (`check_move_in_eligibility`) verifies persisted warden KYC approval, approved and active agreement status, and confirmed `TOKEN_ADVANCE` payment (`payment_status = 'SUCCESS'`), returning the exact list of missing requirements when ineligible.
     - Move-in scheduling (`schedule_move_in`) rejects invalid date formats (requiring `YYYY-MM-DD`), past dates, ineligible tenants, and dates outside the active agreement period.
     - Move-in scheduling requires explicit human approval before execution and labels the output as a simulated calendar appointment (`calendar_status: "SIMULATED"`).

## 6. Success Metrics

| Metric | Target |
|---|---|
| Premature bed allocations (without persisted KYC approval) | 0 |
| Double-booked beds or duplicate active tenant allocations | 0 |
| Approval-required actions executed without explicit human approval | 0 |
| Document follow-up attempts before manual escalation | At most 3 |
| Unmasked identity numbers exposed in tool outputs or traces | 0 |
| Scripted offline conversation evaluation pass rate | 100% |

## 7. Scope and Constraints

- **Synthetic Data Only:** All development, testing, evaluations, and demonstrations use fictional tenant, property, bed, document, agreement, and payment records.
- **Simulated External Integrations:** WhatsApp messaging, OCR extraction, Razorpay payments, PDF generation, and calendar booking are simulated locally; no real messages, funds, official PDFs, or external bookings are produced.
- **Human-in-the-Loop Governance:** KYC approval, bed allocation, document dispatch, agreement/police-verification drafting, payment initiation, and move-in scheduling all enforce explicit human approval.
- **Privacy and Metadata-Only Tracing:** Identity numbers are masked (`XXXX-XXXX-0000`), credentials are excluded from source control, and optional Langfuse tracing exports only allowlisted operational metadata.
