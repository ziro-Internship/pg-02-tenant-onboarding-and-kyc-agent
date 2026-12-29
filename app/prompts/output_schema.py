
"""Structured response schema for the PG onboarding agent."""

from enum import Enum

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class AgentIntent(str, Enum):
    """Supported categories of user requests."""

    GENERAL = "general"
    RECORD_LOOKUP = "record_lookup"
    DOCUMENT_REQUEST = "document_request"
    DOCUMENT_EXTRACTION = "document_extraction"
    KYC_VALIDATION = "kyc_validation"
    BED_ALLOCATION = "bed_allocation"
    MESSAGING = "messaging"
    PAYMENT = "payment"
    AGREEMENT = "agreement"
    POLICE_VERIFICATION = "police_verification"
    MOVE_IN = "move_in"


class ResponseStatus(str, Enum):
    """Application-level response states."""

    ANSWERED = "answered"
    COMPLETED = "completed"
    APPROVAL_REQUIRED = "approval_required"
    NEEDS_INFORMATION = "needs_information"
    ERROR = "error"
    CANCELLED = "cancelled"


class AgentResponse(BaseModel):
    """Validated structured response returned by the agent."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    intent: AgentIntent = Field(
        description="Category of the user's request."
    )

    status: ResponseStatus = Field(
        description="Current operation or response status."
    )

    tenant_id: str | None = Field(
        default=None,
        description="Associated tenant ID, when known.",
    )

    tools_used: list[str] = Field(
        default_factory=list,
        description="Names of tools actually executed.",
    )

    requires_approval: bool = Field(
        default=False,
        description="Whether human approval is pending.",
    )

    pending_tool: str | None = Field(
        default=None,
        description="Tool awaiting human approval.",
    )

    message: str = Field(
        min_length=1,
        description="Concise user-facing response.",
    )

    next_action: str | None = Field(
        default=None,
        description="Recommended next action, if applicable.",
    )

    @model_validator(mode="after")
    def validate_approval_state(self):
        """Ensure approval fields are internally consistent."""

        if self.requires_approval:
            if self.status != ResponseStatus.APPROVAL_REQUIRED:
                raise ValueError(
                    "Pending approval requires "
                    "approval_required status."
                )

            if not self.pending_tool:
                raise ValueError(
                    "A pending tool must be specified."
                )

        else:
            if self.status == ResponseStatus.APPROVAL_REQUIRED:
                raise ValueError(
                    "Approval status requires "
                    "requires_approval=True."
                )

            if self.pending_tool is not None:
                raise ValueError(
                    "A pending tool requires human approval."
                )

        return self
