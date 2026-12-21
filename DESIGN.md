# PG-02: Tenant Onboarding & KYC Agent

## 1. Overview

The Tenant Onboarding & KYC Agent automates the onboarding process for PG and hostel tenants.

The agent assists PG owners, property managers, and wardens by collecting tenant documents, extracting information using OCR, validating KYC details, managing approval workflows, allocating beds, generating agreements, and tracking token advance payments.

The workflow is designed using **LangGraph**, where each stage is represented by a node and conditional edges determine the next action.

## 2. Agent Architecture

The workflow follows these major stages:

1. Tenant registration
2. Document collection
3. Document information extraction
4. KYC validation
5. Human approval by warden
6. Bed allocation
7. Agreement generation and owner approval
8. Token advance collection
9. Onboarding completion

## 3. LangGraph Workflow Diagram

```mermaid
flowchart TD
    A([Start]) --> B[Tenant Registration]
    B --> C[Request Documents]
    C --> D[Extract ID Details using OCR]
    D --> E[Validate KYC Fields]

    E --> F{KYC Validation Result}

    F -->|Incomplete Documents| G[Request Missing Documents]
    G --> C

    F -->|Name Mismatch or Invalid Details| H[Flag for Manual Review]
    H --> I{Warden Decision}
    I -->|Request Correction| G
    I -->|Reject| X([Onboarding Rejected])
    I -->|Approve Exception| J[Continue with Recorded Approval]

    F -->|Validation Passed| K[Warden KYC Approval]

    K --> L{Warden Decision}
    L -->|Reject| X
    L -->|Request Changes| G
    L -->|Approve| M[Allocate Bed]

    J --> M

    M --> N[Generate Agreement]
    N --> O[PG Owner Approval]

    O --> P{Owner Decision}
    P -->|Reject or Revise| N
    P -->|Approve| Q[Collect Token Advance]

    Q --> R{Payment Status}
    R -->|Successful| S[Confirm Onboarding]
    R -->|Pending or Failed| T[Payment Follow-up]
    T --> Q

    S --> U([End])
```

## 4. Agent State

The LangGraph state maintains information shared between workflow nodes.

| State Field | Description |
|---|---|
| tenant_id | Unique tenant identifier |
| tenant_details | Tenant registration information |
| guardian_details | Guardian information |
| property_id | Selected PG property |
| submitted_documents | List of submitted documents |
| extracted_details | Information extracted through OCR |
| missing_documents | Documents that are still required |
| validation_results | KYC validation results |
| validation_errors | Mismatches and validation issues |
| retry_count | Number of document correction attempts |
| warden_decision | Warden's approval or rejection |
| allocated_bed_id | Assigned bed identifier |
| agreement_details | Generated agreement information |
| owner_approval_status | PG owner's agreement approval |
| payment_status | Token advance payment status |
| messages | Workflow messages and notifications |
| onboarding_status | Current onboarding stage |

The state is updated as the workflow progresses, allowing nodes to access previously collected information.

## 5. Agent Tools

The agent uses tools to interact with external services and the application's database.

| Tool | Responsibility |
|---|---|
| request_documents | Send document requests and reminders through WhatsApp |
| extract_id_details | Extract relevant information from submitted identity documents using OCR |
| validate_kyc_fields | Check document completeness, name consistency, and configured age requirements |
| allocate_bed | Assign an available bed and update its database status |
| generate_agreement | Generate rental agreement and police-verification documents |
| collect_token_advance | Initiate token advance collection through Razorpay |
| notify_user | Send onboarding updates and approval notifications |

Tools perform specific actions. LangGraph nodes control when those tools are called and how their results affect the workflow.

## 6. Conditional Routing

The workflow uses conditional edges to determine the next node.

### KYC Validation Routing

- **All checks passed:** Send the case for warden approval.
- **Documents incomplete:** Request the missing documents.
- **Name mismatch:** Flag the case for manual review.
- **Age validation failure:** Flag the case for manual review.

### Warden Approval Routing

- **Approved:** Continue to bed allocation.
- **Rejected:** Stop the onboarding workflow.
- **Correction requested:** Return to document collection or validation.

A bed must not be allocated before the required warden approval.

### Owner Approval Routing

- **Approved:** Continue to token advance collection.
- **Rejected or revision requested:** Return the agreement for correction.

### Payment Routing

- **Successful:** Confirm onboarding.
- **Pending:** Initiate payment follow-up.
- **Failed:** Notify the tenant and allow another payment attempt according to the configured policy.

## 7. Human-in-the-Loop Approval

Human approval is an essential part of this agent because KYC decisions and property agreements should not be finalized entirely through automation.

### Warden Approval

The warden reviews the KYC validation results and supporting documents.

The warden can:
- Approve the KYC.
- Reject the application.
- Request corrections or additional documents.

Bed allocation is permitted only after the required approval.

### PG Owner Approval

The PG owner reviews the generated rental agreement before it is finalized.

The owner can:
- Approve the agreement.
- Request modifications.
- Reject the agreement.

LangGraph should pause at these approval points and resume only after receiving the human decision.

## 8. Error Handling and Safety

- Missing documents should trigger a document request rather than automatic rejection.
- Low-confidence OCR results should be flagged for manual review.
- KYC mismatches should not be silently ignored.
- Sensitive identity information should be masked wherever possible.
- Bed allocation must check availability and prevent duplicate assignments.
- Payment confirmation must rely on verified payment gateway responses.
- Failed tool executions should be logged and handled without corrupting workflow state.
- Repeated document requests should be controlled using a retry limit.

## 9. Expected Outcome

The proposed LangGraph architecture provides a structured onboarding workflow with automated document processing, KYC validation, human approval, bed allocation, agreement generation, and payment tracking.

The system aims to reduce manual coordination, improve onboarding consistency, and help PG owners manage tenant onboarding more efficiently.

**Implementation status:** This document describes the proposed architecture. The LangGraph workflow and its integrations will be implemented in subsequent development stages.