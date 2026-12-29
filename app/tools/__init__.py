"""Tools available to the PG Tenant Onboarding Agent."""

from app.tools.example_tool import (
    lookup_record,
    send_message,
)

from app.tools.pg_tools import (
    lookup_tenant,
    lookup_property,
    lookup_bed,
    search_records,
    allocate_bed,
)

from app.tools.messaging_tools import (
    request_documents,
    send_onboarding_update,
)

from app.tools.payment_tools import (
    collect_token_advance,
    check_payment_status,
)

from app.tools.calendar_tools import (
    check_move_in_eligibility,
    schedule_move_in,
)

from app.tools.document_tools import (
    extract_id_details,
    validate_kyc_fields,
    generate_agreement,
    generate_police_verification,
)

from app.tools.retrieval_tools import (
    search_documents,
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
    allocate_bed,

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

    # Day 10: Knowledge base retrieval.
    search_documents,
]


# Tools requiring human approval before execution.
NEEDS_APPROVAL = {
    "send_message",
    "request_documents",
    "send_onboarding_update",
    "allocate_bed",
    "collect_token_advance",
    "schedule_move_in",
    "generate_agreement",
    "generate_police_verification",
}