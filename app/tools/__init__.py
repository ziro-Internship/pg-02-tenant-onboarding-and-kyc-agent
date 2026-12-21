'''
"""Your agent's tools (Days 6-7). Add each new tool to TOOLS."""
from app.tools.example_tool import lookup_record, send_message

TOOLS = [lookup_record, send_message]

# Tools that change something in the real world need a human "yes" first (Day 11).
NEEDS_APPROVAL = {"send_message"}
'''



"""Tools available to the PG Tenant Onboarding Agent."""

from app.tools.example_tool import lookup_record, send_message

from app.tools.pg_tools import (
    lookup_tenant,
    lookup_property,
    lookup_bed,
    search_records,
)

TOOLS = [
    # Existing demo tools — preserve backward compatibility.
    lookup_record,
    send_message,

    # New PG database tools.
    lookup_tenant,
    lookup_property,
    lookup_bed,
    search_records,
]

# Tools that change something in the real world require human approval.
NEEDS_APPROVAL = {"send_message"}
