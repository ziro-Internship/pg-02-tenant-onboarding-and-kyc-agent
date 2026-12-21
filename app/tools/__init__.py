
"""Tools available to the PG Tenant Onboarding Agent."""

# Original demo tools.
from app.tools.example_tool import (
    lookup_record,
    send_message,
)

# Day 6: Database tools.
from app.tools.pg_tools import (
    lookup_tenant,
    lookup_property,
    lookup_bed,
    search_records,
)

# Day 7: Messaging tools.
from app.tools.messaging_tools import (
    request_documents,
    send_onboarding_update,
)

# Day 7: Payment tools.
from app.tools.payment_tools import (
    collect_token_advance,
    check_payment_status,
)

# Day 7: Calendar tools.
from app.tools.calendar_tools import (
    check_move_in_eligibility,
    schedule_move_in,
)

# Day 7: Document tools.
from app.tools.document_tools import (
    extract_id_details,
    validate_kyc_fields,
    generate_agreement,
    generate_police_verification,
)


TOOLS = [
    # Original demo tools.
    lookup_record,
    send_message,

    # Database tools.
    lookup_tenant,
    lookup_property,
    lookup_bed,
    search_records,

    # Messaging tools.
    request_documents,
    send_onboarding_update,

    # Payment tools.
    collect_token_advance,
    check_payment_status,

    # Calendar tools.
    check_move_in_eligibility,
    schedule_move_in,

    # Document tools.
    extract_id_details,
    validate_kyc_fields,
    generate_agreement,
    generate_police_verification,
]


# Tools requiring human approval before execution.
NEEDS_APPROVAL = {
    "send_message",
    "request_documents",
    "send_onboarding_update",
    "collect_token_advance",
    "schedule_move_in",
    "generate_agreement",
    "generate_police_verification",
}
