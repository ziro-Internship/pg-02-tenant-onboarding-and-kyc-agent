from app.observability import redact_sensitive_data


def test_redact_sensitive_data_masks_kyc_payment_and_secret_values():
    value = {
        "email": "tenant@example.com",
        "phone": "+91 9876543210",
        "aadhaar": "1234 5678 9012",
        "card": "4111 1111 1111 1111",
        "api_key": "must-not-leave-the-service",
    }

    assert redact_sensitive_data(value) == {
        "email": "[REDACTED EMAIL]",
        "phone": "[REDACTED PHONE]",
        "aadhaar": "[REDACTED AADHAAR]",
        "card": "[REDACTED CARD]",
        "api_key": "[REDACTED]",
    }


def test_redact_sensitive_data_preserves_non_sensitive_trace_context():
    assert redact_sensitive_data({"tenant_id": "TEN001"}) == {
        "tenant_id": "TEN001"
    }
