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

The agent supports the workflow, but important decisions such as KYC approval and agreement-term