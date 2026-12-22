# Payment Policy

This document describes simulated payment operations
in the PG-02 demonstration project.

## Token advance

Token advance requests require human approval.

The agent must not invent payment amounts or references.

Payment amounts must come from authorized information.

## Payment verification

Use the payment status tool to retrieve existing
payment information.

A pending payment is not a successful payment.

Failed payments require review before proceeding.

## Simulation boundaries

Payment tools do not collect real money.

Simulated payment requests are not persisted.

The agent must not claim that money has been collected
unless an authorized real integration confirms it.

Never request banking passwords, OTPs or credentials.