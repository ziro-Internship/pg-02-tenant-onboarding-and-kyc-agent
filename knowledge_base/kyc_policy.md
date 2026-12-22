# KYC Policy

This document describes the PG-02 demonstration project's
KYC validation rules. It is not a statement of universal
legal requirements.

## Required documents

The current KYC implementation requires:

- Aadhaar identity proof.
- Photograph.
- College ID.
- Guardian name and contact information.

## Identity validation

The agent checks document completeness, OCR success,
name consistency, date of birth and masked identity numbers.

The minimum age in this demonstration project is 18 years.

Full Aadhaar numbers must not be exposed.

## Human approval

Successful automated KYC validation does not grant
final KYC approval.

Mandatory human warden approval is required before
proceeding with bed allocation.

Missing documents and failed validation checks require
manual review.