# DATA_SCHEMA.md
# PG Tenant Onboarding & KYC Agent – Data Schema

## 1. Overview

This document defines the synthetic data model for the PG Tenant Onboarding & KYC Agent.

The schema covers:
- PG properties and bed availability.
- Tenant information and guardian details.
- Document collection and OCR extraction.
- KYC validation and warden approval.
- Bed allocation.
- Rental agreements and police-verification documents.
- Payment tracking.
- Onboarding activity history.

All sample records in this document are fictional and intended only for development and testing.

## 2. Database Design

The proposed database uses PostgreSQL.

### 2.1 Tables

| Table | Purpose |
|---|---|
| properties | Stores PG property information. |
| beds | Maintains room and bed availability. |
| tenants | Stores tenant onboarding and personal details. |
| guardians | Stores tenant guardian or emergency contact details. |
| documents | Tracks uploaded documents and extracted information. |
| kyc_reviews | Stores KYC validation results and warden decisions. |
| agreements | Tracks rental agreements and police-verification documents. |
| payments | Tracks token advance and initial rent payments. |
| onboarding_events | Maintains a history of important onboarding activities. |
| bed_allocations | Tracks atomic tenant-bed reservations with uniqueness constraints (created non-destructively in SQLite without altering CSV fixtures). |

## 3. Table Definitions

### 3.1 properties

Stores information about PG properties.

| Field | Data Type | Constraints | Description |
|---|---|---|---|
| property_id | UUID | PRIMARY KEY | Unique property identifier. |
| property_name | VARCHAR(150) | NOT NULL | Name of the PG. |
| address | TEXT | NOT NULL | Property address. |
| city | VARCHAR(100) | NOT NULL | City where the PG is located. |
| owner_name | VARCHAR(150) | NOT NULL | PG owner's name. |
| contact_number | VARCHAR(15) | NOT NULL | Owner's contact number. |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Record creation time. |

**Sample row**

| property_id | property_name | city | owner_name |
|---|---|---|---|
| PG001 | Sunrise Residency | Hyderabad | Ramesh Kumar |

### 3.2 beds

Stores room and bed availability for each property.

| Field | Data Type | Constraints | Description |
|---|---|---|---|
| bed_id | UUID | PRIMARY KEY | Unique bed identifier. |
| property_id | UUID | FOREIGN KEY | References properties. |
| room_number | VARCHAR(20) | NOT NULL | Room number. |
| bed_number | VARCHAR(20) | NOT NULL | Bed identifier within the room. |
| monthly_rent | NUMERIC(10,2) | NOT NULL | Monthly rent. |
| status | VARCHAR(20) | NOT NULL | VACANT, OCCUPIED, or MAINTENANCE. |

**Sample row**

| bed_id | property_id | room_number | bed_number | monthly_rent | status |
|---|---|---|---|---:|---|
| BED001 | PG001 | 101 | A | 8500.00 | VACANT |

### 3.3 tenants

Stores tenant information during the onboarding process.

| Field | Data Type | Constraints | Description |
|---|---|---|---|
| tenant_id | UUID | PRIMARY KEY | Unique tenant identifier. |
| full_name | VARCHAR(150) | NOT NULL | Tenant's full name. |
| date_of_birth | DATE | NOT NULL | Tenant's date of birth. |
| gender | VARCHAR(20) | Optional | Gender, if collected. |
| phone_number | VARCHAR(15) | NOT NULL | Tenant's contact number. |
| email | VARCHAR(150) | Optional | Tenant's email address. |
| occupation | VARCHAR(50) | Optional | Student or working professional. |
| institution_or_company | VARCHAR(150) | Optional | College or employer name. |
| property_id | UUID | FOREIGN KEY | References properties. |
| onboarding_status | VARCHAR(30) | NOT NULL | Current onboarding stage. |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Record creation time. |

**Sample row**

| tenant_id | full_name | date_of_birth | phone_number | occupation | property_id | onboarding_status |
|---|---|---|---|---|---|---|
| TEN001 | Arjun Reddy | 2003-05-14 | 9000000001 | Student | PG001 | KYC_PENDING |

Possible onboarding statuses:

- DOCUMENTS_PENDING
- KYC_PENDING
- KYC_REJECTED
- KYC_APPROVED
- BED_ALLOCATED
- AGREEMENT_PENDING
- PAYMENT_PENDING
- COMPLETED

### 3.4 guardians

Stores guardian or emergency contact information.

| Field | Data Type | Constraints | Description |
|---|---|---|---|
| guardian_id | UUID | PRIMARY KEY | Unique guardian identifier. |
| tenant_id | UUID | FOREIGN KEY | References tenants. |
| guardian_name | VARCHAR(150) | NOT NULL | Guardian's name. |
| relationship | VARCHAR(50) | NOT NULL | Relationship with tenant. |
| phone_number | VARCHAR(15) | NOT NULL | Guardian's contact number. |
| address | TEXT | Optional | Guardian's address. |

**Sample row**

| guardian_id | tenant_id | guardian_name | relationship | phone_number |
|---|---|---|---|---|
| GUA001 | TEN001 | Suresh Reddy | Father | 9000000002 |

### 3.5 documents

Tracks documents submitted by tenants and information extracted using OCR.

| Field | Data Type | Constraints | Description |
|---|---|---|---|
| document_id | UUID | PRIMARY KEY | Unique document identifier. |
| tenant_id | UUID | FOREIGN KEY | References tenants. |
| document_type | VARCHAR(50) | NOT NULL | AADHAAR, PHOTO, COLLEGE_ID, OFFICE_ID, or OTHER. |
| file_path | TEXT | Optional | Secure storage reference. |
| submission_status | VARCHAR(20) | NOT NULL | PENDING, SUBMITTED, or REJECTED. |
| extracted_name | VARCHAR(150) | Optional | Name extracted using OCR. |
| extracted_date_of_birth | DATE | Optional | Date of birth extracted using OCR. |
| masked_id_number | VARCHAR(30) | Optional | Masked identity number, if applicable. |
| ocr_status | VARCHAR(20) | NOT NULL | NOT_STARTED, SUCCESS, or FAILED. |
| submitted_at | TIMESTAMP | Optional | Document submission time. |

**Sample row**

| document_id | tenant_id | document_type | submission_status | extracted_name | ocr_status |
|---|---|---|---|---|---|
| DOC001 | TEN001 | AADHAAR | SUBMITTED | Arjun Reddy | SUCCESS |

**Important:** Actual identity document numbers should not be stored in plain text. Store only necessary information, use masking, and restrict access to document files.

### 3.6 kyc_reviews

Stores automated validation results and human approval decisions.

| Field | Data Type | Constraints | Description |
|---|---|---|---|
| review_id | UUID | PRIMARY KEY | Unique review identifier. |
| tenant_id | UUID | FOREIGN KEY | References tenants. |
| completeness_status | VARCHAR(20) | NOT NULL | COMPLETE or INCOMPLETE. |
| name_match_status | VARCHAR(20) | NOT NULL | MATCH, MISMATCH, or REVIEW_REQUIRED. |
| age_validation_status | VARCHAR(20) | NOT NULL | PASS, FAIL, or REVIEW_REQUIRED. |
| validation_notes | TEXT | Optional | Validation observations. |
| retry_count | INTEGER | DEFAULT 0 | Number of document correction attempts. |
| warden_decision | VARCHAR(20) | NOT NULL | PENDING, APPROVED, or REJECTED. |
| reviewed_by | VARCHAR(150) | Optional | Warden's name or user identifier. |
| reviewed_at | TIMESTAMP | Optional | Review completion time. |

**Sample row**

| review_id | tenant_id | completeness_status | name_match_status | age_validation_status | retry_count | warden_decision |
|---|---|---|---|---|---:|---|
| KYC001 | TEN001 | COMPLETE | MATCH | PASS | 0 | PENDING |

The agent performs preliminary checks, but the warden makes the final approval decision.

### 3.7 agreements

Stores rental agreement and police-verification document information.

| Field | Data Type | Constraints | Description |
|---|---|---|---|
| agreement_id | UUID | PRIMARY KEY | Unique agreement identifier. |
| tenant_id | UUID | FOREIGN KEY | References tenants. |
| bed_id | UUID | FOREIGN KEY | References allocated bed. |
| start_date | DATE | NOT NULL | Agreement start date. |
| end_date | DATE | NOT NULL | Agreement end date. |
| monthly_rent | NUMERIC(10,2) | NOT NULL | Agreed monthly rent. |
| agreement_file_path | TEXT | Optional | Generated agreement file reference. |
| police_verification_file_path | TEXT | Optional | Generated police-verification document reference. |
| owner_approval_status | VARCHAR(20) | NOT NULL | PENDING, APPROVED, or REJECTED. |
| agreement_status | VARCHAR(20) | NOT NULL | DRAFT, GENERATED, or COMPLETED. |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Creation time. |

**Sample row**

| agreement_id | tenant_id | bed_id | start_date | end_date | monthly_rent | owner_approval_status | agreement_status |
|---|---|---|---|---|---:|---|---|
| AGR001 | TEN001 | BED001 | 2027-01-01 | 2027-12-31 | 8500.00 | PENDING | DRAFT |

### 3.8 payments

Tracks payment requests and payment status.

| Field | Data Type | Constraints | Description |
|---|---|---|---|
| payment_id | UUID | PRIMARY KEY | Unique payment identifier. |
| tenant_id | UUID | FOREIGN KEY | References tenants. |
| agreement_id | UUID | FOREIGN KEY | References agreements. |
| payment_type | VARCHAR(30) | NOT NULL | TOKEN_ADVANCE or FIRST_MONTH_RENT. |
| amount | NUMERIC(10,2) | NOT NULL | Payment amount. |
| payment_status | VARCHAR(20) | NOT NULL | PENDING, SUCCESS, or FAILED. |
| payment_gateway | VARCHAR(30) | DEFAULT 'RAZORPAY' | Payment provider. |
| gateway_reference | VARCHAR(100) | Optional | Payment gateway reference ID. |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Payment request creation time. |
| paid_at | TIMESTAMP | Optional | Successful payment time. |

**Sample row**

| payment_id | tenant_id | agreement_id | payment_type | amount | payment_status |
|---|---|---|---|---:|---|
| PAY001 | TEN001 | AGR001 | TOKEN_ADVANCE | 2000.00 | PENDING |

During development, Razorpay Test Mode should be used. A payment must be marked successful only after the payment gateway confirms it.

### 3.9 onboarding_events

Maintains a history of important actions performed during onboarding.

| Field | Data Type | Constraints | Description |
|---|---|---|---|
| event_id | UUID | PRIMARY KEY | Unique event identifier. |
| tenant_id | UUID | FOREIGN KEY | References tenants. |
| event_type | VARCHAR(50) | NOT NULL | Type of onboarding event. |
| event_description | TEXT | Optional | Description of the action. |
| performed_by | VARCHAR(100) | Optional | Agent or staff member responsible. |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Event timestamp. |

**Sample row**

| event_id | tenant_id | event_type | event_description | performed_by |
|---|---|---|---|---|
| EVT001 | TEN001 | DOCUMENT_REQUESTED | Initial KYC document request sent. | Agent |

### 3.10 bed_allocations (SQLite operational table)

Persists atomic tenant-bed reservations created by `allocate_bed` without modifying the nine CSV-backed fixture tables. Created lazily with `CREATE TABLE IF NOT EXISTS`.

| Field | Data Type | Constraints | Description |
|---|---|---|---|
| allocation_id | TEXT | PRIMARY KEY | Unique allocation identifier (`ALLOC_<12 hex>`). |
| tenant_id | TEXT | NOT NULL UNIQUE | Tenant assigned to the bed (prevents duplicate active allocation). |
| bed_id | TEXT | NOT NULL UNIQUE | Reserved bed (prevents double booking). |
| property_id | TEXT | NOT NULL | Property shared by the tenant and bed. |
| monthly_rent | TEXT | Optional | Bed monthly rent at allocation time. |
| allocated_at | TEXT | NOT NULL | UTC ISO-8601 timestamp of allocation. |
| status | TEXT | NOT NULL | Allocation state (`ALLOCATED`). |

## 4. Entity Relationships

The following relationships define how the tables connect.

| Parent Table | Child Table | Relationship |
|---|---|---|
| properties | beds | One-to-many |
| properties | tenants | One-to-many |
| tenants | guardians | One-to-many |
| tenants | documents | One-to-many |
| tenants | kyc_reviews | One-to-many |
| tenants | agreements | One-to-many |
| beds | agreements | One-to-many over time |
| tenants | payments | One-to-many |
| agreements | payments | One-to-many |
| tenants | onboarding_events | One-to-many |

### Relationship Diagram

```mermaid
erDiagram
    PROPERTIES ||--o{ BEDS : contains
    PROPERTIES ||--o{ TENANTS : manages
    TENANTS ||--o{ GUARDIANS : has
    TENANTS ||--o{ DOCUMENTS : submits
    TENANTS ||--o{ KYC_REVIEWS : undergoes
    TENANTS ||--o{ AGREEMENTS : signs
    BEDS ||--o{ AGREEMENTS : assigned_through
    TENANTS ||--o{ PAYMENTS : makes
    AGREEMENTS ||--o{ PAYMENTS : associated_with
    TENANTS ||--o{ ONBOARDING_EVENTS : generates
```

## 5. Important Validation Rules

The agent must follow these rules to maintain data consistency.

| Rule | Validation |
|---|---|
| Tenant identification | Every tenant must have a unique tenant ID. |
| Required documents | All mandatory documents must be submitted before KYC review can be completed. |
| Name validation | Compare extracted document names with submitted tenant details and flag mismatches. |
| Age validation | Check the tenant's age against the configured minimum eligibility requirement. |
| Retry limit | Allow a maximum of three document correction attempts. |
| Warden approval | Bed allocation must not happen before explicit KYC approval. |
| Bed availability | Only beds with VACANT status can be allocated. |
| Bed allocation | A bed cannot be assigned to multiple active tenants. |
| Agreement approval | Owner approval is required where agreement terms need approval. |
| Payment tracking | Payment status must reflect verified gateway responses. |
| Data security | Sensitive identity information must be masked and access-controlled. |

## 6. Synthetic Data Guidelines

All development and testing records must use fictional information.

Recommended synthetic data:

| Dataset | Suggested Records |
|---|---:|
| Properties | 3 |
| Beds | 30 |
| Tenants | 50 |
| Guardians | 50 |
| Documents | 100–150 |
| KYC Reviews | 50 |
| Agreements | 30 |
| Payments | 60 |
| Onboarding Events | 150–200 |

The synthetic dataset should include different scenarios:

1. Tenant with all required documents submitted.
2. Tenant with missing identity documents.
3. Tenant with a name mismatch between submitted details and documents.
4. Tenant who exceeds the document correction retry limit.
5. Tenant awaiting warden approval.
6. Tenant whose KYC has been rejected.
7. Tenant with approved KYC and a vacant bed available.
8. Tenant whose requested bed is already occupied.
9. Tenant awaiting agreement approval.
10. Tenant with pending or failed payment.

Do not use real Aadhaar numbers, identity documents, phone numbers, or personal information in the synthetic dataset.

## 7. Workflow and Data Updates

The following sequence describes how records change during onboarding.

| Stage | Tables Updated | Expected Change |
|---|---|---|
| Tenant registration | tenants, guardians | Create tenant and guardian records. |
| Document request | documents, onboarding_events | Create document requirements and log request. |
| Document submission | documents, onboarding_events | Store document references and submission status. |
| OCR extraction | documents | Save extracted information and OCR status. |
| KYC validation | kyc_reviews | Save validation results and retry count. |
| Warden review | kyc_reviews, tenants, onboarding_events | Save approval decision and update onboarding status. |
| Bed allocation | beds, agreements, tenants | Mark bed occupied and update tenant progress. |
| Agreement generation | agreements | Save generated document references and status. |
| Payment request | payments | Create payment request records. |
| Payment confirmation | payments, tenants, onboarding_events | Update payment and onboarding status. |

## 8. Design Considerations

- Use UUID identifiers for database records in the actual implementation. The short IDs in sample rows are illustrative.
- Use foreign keys to maintain relationships between tables.
- Use database transactions when allocating beds and updating their occupancy status.
- Prevent duplicate active bed allocations.
- Store document files in secure storage and keep only their references in the database.
- Restrict access to sensitive tenant information.
- Maintain an event history for important workflow actions.
- Keep human approval decisions separate from automated validation results.

## 9. Conclusion

This schema provides the initial data foundation for the PG Tenant Onboarding & KYC Agent.

It separates tenant information, documents, KYC decisions, bed allocation, agreements, and payments into manageable entities. The design supports synthetic data generation, workflow implementation, testing, and future integration with PostgreSQL and external services.