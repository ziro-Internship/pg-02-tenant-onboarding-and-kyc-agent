# Synthetic Dataset Data Card

## 1. Dataset Overview

**Project:** PG-02 – Tenant Onboarding & KYC Agent  
**Dataset Type:** Synthetic (Artificially Generated)  
**Format:** CSV  
**Generation Script:** `scripts/generate_data.py`  
**Random Seed:** 42

This dataset simulates the tenant onboarding and KYC verification process for PG and hostel management.

It is designed to support development and testing of tenant registration, document collection, KYC validation, warden approval, bed allocation, rental agreements, and payment tracking.

## 2. Dataset Statistics

| Dataset | Records |
|---|---:|
| Properties | 3 |
| Beds | 30 |
| Tenants | 50 |
| Guardians | 50 |
| Documents | 150 |
| KYC Reviews | 50 |
| Agreements | 20 |
| Payments | 40 |
| Onboarding Events | 320 |
| **Total** | **713** |

## 3. Data Generation Method

The dataset was generated using:

- Python for data generation and processing.
- Faker (`en_IN` locale) for fictional names, addresses, contact details, and dates.
- Python `random` module for controlled scenarios, rent values, and payment outcomes.
- CSV files for storing structured records.
- Pandas for dataset validation.

A fixed random seed of 42 was used to support reproducibility.

**LLM usage:** No LLM was used in the current data-generation script. Structured synthetic records were generated using Faker and Python randomization.

## 4. Tenant Scenarios

The dataset contains six onboarding scenarios:

| Scenario | Records |
|---|---:|
| KYC Approved | 20 |
| Documents Pending | 10 |
| Name Mismatch | 5 |
| Age Validation Failed | 5 |
| KYC Rejected | 5 |
| KYC Pending | 5 |
| **Total** | **50** |

These scenarios support testing of successful onboarding, incomplete documents, identity mismatches, age validation failures, and manual approval workflows.

The minimum age of 18 is a configurable project validation assumption, not a statement of universal legal requirements.

## 5. Document Simulation

Each tenant has three expected document records:

- Aadhaar
- Photograph
- College ID

Tenants in the document-pending scenario have a pending College ID record.

The dataset contains 150 document records, of which 140 are submitted and 10 are pending.

Document paths are placeholders. Actual identity documents and photographs are not included.

## 6. KYC Review Simulation

KYC reviews include:

- Document completeness validation.
- Name matching.
- Age validation.
- Warden approval or rejection.
- Retry count and validation notes.

The current dataset contains:

- 20 approved decisions.
- 5 rejected decisions.
- 25 pending decisions.

## 7. Agreements and Bed Allocation

- 30 beds are distributed across 3 fictional properties.
- 20 approved tenants receive agreements.
- 20 beds are marked occupied.
- 10 beds remain vacant.

Each agreement is linked to one tenant and one bed.

Agreement and police-verification file paths are placeholders; actual PDF documents have not been generated.

## 8. Payment Simulation

A total of 40 payment records were generated:

- 20 token advance payments.
- 20 monthly rent payments.

Payment statuses include:

- Successful
- Pending
- Failed

The payment gateway is labelled Razorpay for simulation purposes. No real payment transactions or gateway integration were performed.

## 9. Onboarding Events

A total of 320 onboarding events simulate:

- Tenant registration.
- Document submission.
- KYC review.
- Bed allocation.
- Agreement generation.
- Payment status updates.

These events support testing of onboarding history and activity tracking.

## 10. Privacy and Safety

- All records are synthetically generated.
- No real tenant or guardian information was intentionally used.
- No actual Aadhaar numbers or identity documents are included.
- Masked identity numbers are fictional placeholders.
- Payment references are synthetic.
- File paths do not point to real identity documents.

This dataset is intended only for development, demonstration, and testing.

## 11. Limitations

- Synthetic data does not represent actual PG occupancy or customer behaviour.
- OCR extraction results are simulated rather than produced by a real OCR system.
- KYC validation outcomes are predefined scenarios.
- Payment outcomes are simulated; no payment gateway is connected.
- Agreement and police-verification PDFs are not actually generated.
- The dataset does not contain real photographs or identity documents.
- Generated timestamps are synthetic and may not represent a realistic chronological sequence.

## 12. Validation

The dataset was checked using `scripts/validate_data.py`.

All 15 integrity checks passed, including:

- Valid foreign-key references.
- Unique tenant, bed, and agreement IDs.
- No duplicate bed allocations.
- Approved tenants having agreements.
- Occupied beds matching generated agreements.

**Validation Status:** Passed

---

**Dataset prepared for:** PG-02 – Tenant Onboarding & KYC Agent  
**Purpose:** Synthetic development and testing data