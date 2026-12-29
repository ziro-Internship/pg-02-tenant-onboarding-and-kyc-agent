"""Validated client configuration loader for PG-02 Day 17 adoption."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    field_validator,
    model_validator,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CLIENT_CONFIG_PATH = PROJECT_ROOT / "config" / "client.yaml"
DEFAULT_DB_PATHS = frozenset(
    {
        (PROJECT_ROOT / "data" / "pg_onboarding.db").resolve(),
        Path("/app/storage/pg_onboarding.db").resolve(),
    }
)
CLIENT_CONFIG_ENV = "PG02_CLIENT_CONFIG"

# Safeguards that must NEVER be disabled through client configuration.
MANDATORY_APPROVAL_TOOLS = frozenset(
    {
        "send_message",
        "request_documents",
        "send_onboarding_update",
        "allocate_bed",
        "collect_token_advance",
        "schedule_move_in",
        "generate_agreement",
        "generate_police_verification",
    }
)

SUPPORTED_DOCUMENT_TYPES = frozenset(
    {"AADHAAR", "PHOTO", "COLLEGE_ID", "OFFICE_ID"}
)
MANDATORY_DOCUMENT_TYPES = frozenset({"AADHAAR", "PHOTO"})
GLOBAL_MIN_AGE = 18
GLOBAL_MAX_PAYMENT_AMOUNT = 1_000_000

_FORBIDDEN_SECRET_KEY_PARTS = (
    "api_key",
    "apikey",
    "password",
    "passwd",
    "secret",
    "token_secret",
    "access_token",
    "refresh_token",
    "private_key",
    "credential",
)


class ClientConfigError(ValueError):
    """Raised when a client configuration file is missing, unsafe, or invalid."""


def _reject_secret_keys(data: Any, prefix: str = "") -> None:
    """Block credentials or secret fields from being stored in client YAML."""
    if isinstance(data, dict):
        for key, value in data.items():
            key_str = str(key).lower()
            path = f"{prefix}.{key}" if prefix else str(key)
            if any(part in key_str for part in _FORBIDDEN_SECRET_KEY_PARTS):
                raise ClientConfigError(
                    f"Secret-like key '{path}' is not allowed in client YAML. "
                    "Store credentials in environment variables instead."
                )
            _reject_secret_keys(value, path)
    elif isinstance(data, list):
        for index, item in enumerate(data):
            _reject_secret_keys(item, f"{prefix}[{index}]")


class ClientIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    client_id: str = Field(default="pg02-sunrise", min_length=2, max_length=50)
    display_name: str = Field(default="Sunrise PG Homes", min_length=2, max_length=100)
    brand_badge: str = Field(default="PG", min_length=1, max_length=6)
    city: str = Field(default="Hyderabad", min_length=2, max_length=60)
    timezone: str = Field(default="Asia/Kolkata", min_length=3, max_length=64)

    @field_validator("client_id")
    @classmethod
    def check_client_id(cls, value: str) -> str:
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,49}", value):
            raise ValueError(
                "client_id must be lowercase alphanumeric with '-' or '_' only."
            )
        return value

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str) -> str:
        if value != "UTC" and not re.fullmatch(
            r"[A-Za-z_]+(?:/[A-Za-z0-9_+-]+)+", value
        ):
            raise ValueError("timezone must be 'UTC' or an IANA zone like Asia/Kolkata.")
        return value


class SupportConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    contact_hours: str = Field(default="09:00-21:00")
    email: str = Field(default="onboarding@sunrise-pg.example.test", min_length=5, max_length=120)

    @field_validator("contact_hours")
    @classmethod
    def check_contact_hours(cls, value: str) -> str:
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d", value):
            raise ValueError("contact_hours must use HH:MM-HH:MM 24-hour format.")
        return value

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("support.email must be a valid email address format.")
        return value


class PropertiesConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    allowed_cities: list[str] = Field(
        default_factory=lambda: ["Hyderabad"],
        min_length=1,
    )

    @field_validator("allowed_cities")
    @classmethod
    def check_cities(cls, value: list[str]) -> list[str]:
        cleaned = [city.strip() for city in value if isinstance(city, str) and city.strip()]
        if not cleaned or len(cleaned) != len(value):
            raise ValueError("allowed_cities must contain non-empty city names.")
        return cleaned


class KYCConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    minimum_age: StrictInt = Field(default=18, ge=GLOBAL_MIN_AGE, le=100)
    required_documents: list[str] = Field(
        default_factory=lambda: ["AADHAAR", "PHOTO", "COLLEGE_ID"],
        min_length=2,
    )
    max_retries: StrictInt = Field(default=3, ge=1, le=5)

    @field_validator("required_documents")
    @classmethod
    def check_required_documents(cls, value: list[str]) -> list[str]:
        normalized = [item.strip().upper() for item in value]
        if len(set(normalized)) != len(normalized):
            raise ValueError("required_documents must not contain duplicates.")
        unsupported = sorted(set(normalized) - SUPPORTED_DOCUMENT_TYPES)
        if unsupported:
            raise ValueError(
                f"Unsupported document types in required_documents: {unsupported}."
            )
        missing_core = sorted(MANDATORY_DOCUMENT_TYPES - set(normalized))
        if missing_core:
            raise ValueError(
                f"Mandatory identity documents cannot be removed: {missing_core}."
            )
        return normalized


class AgreementConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    currency: str = Field(default="INR")
    require_owner_review: StrictBool = Field(default=True)

    @field_validator("currency")
    @classmethod
    def check_currency(cls, value: str) -> str:
        if value != "INR":
            raise ValueError("Only 'INR' currency is supported for agreements.")
        return value

    @field_validator("require_owner_review")
    @classmethod
    def check_owner_review(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("require_owner_review cannot be disabled.")
        return value


class PaymentsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    currency: str = Field(default="INR")
    min_token_advance: StrictInt = Field(default=1, ge=1, le=GLOBAL_MAX_PAYMENT_AMOUNT)
    max_token_advance: StrictInt = Field(
        default=GLOBAL_MAX_PAYMENT_AMOUNT,
        ge=1,
        le=GLOBAL_MAX_PAYMENT_AMOUNT,
    )

    @field_validator("currency")
    @classmethod
    def check_currency(cls, value: str) -> str:
        if value != "INR":
            raise ValueError("Only 'INR' currency is supported for payments.")
        return value

    @model_validator(mode="after")
    def check_range(self) -> "PaymentsConfig":
        if self.min_token_advance > self.max_token_advance:
            raise ValueError(
                "min_token_advance cannot exceed max_token_advance."
            )
        return self


class SchedulingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_advance_days: StrictInt = Field(default=730, ge=1, le=730)


class KnowledgeBaseConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    directory: str = Field(default="knowledge_base", min_length=1, max_length=200)
    top_k: StrictInt = Field(default=3, ge=1, le=10)

    @field_validator("directory")
    @classmethod
    def check_directory(cls, value: str) -> str:
        candidate = Path(value)
        if candidate.is_absolute():
            raise ValueError("knowledge_base.directory must be a relative path.")
        if ".." in candidate.parts:
            raise ValueError("knowledge_base.directory must not traverse upwards ('..').")
        return value


class SecurityConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    needs_approval: list[str] = Field(
        default_factory=lambda: sorted(MANDATORY_APPROVAL_TOOLS)
    )

    @field_validator("needs_approval")
    @classmethod
    def check_needs_approval(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value]
        if len(set(cleaned)) != len(cleaned):
            raise ValueError("security.needs_approval must not contain duplicates.")
        missing = sorted(MANDATORY_APPROVAL_TOOLS - set(cleaned))
        if missing:
            raise ValueError(
                "Mandatory human-approval tools cannot be disabled: "
                + ", ".join(missing)
            )
        return cleaned


class ClientConfig(BaseModel):
    """Top-level validated client configuration."""

    model_config = ConfigDict(extra="forbid")

    client: ClientIdentity = Field(default_factory=ClientIdentity)
    support: SupportConfig = Field(default_factory=SupportConfig)
    properties: PropertiesConfig = Field(default_factory=PropertiesConfig)
    kyc: KYCConfig = Field(default_factory=KYCConfig)
    agreement: AgreementConfig = Field(default_factory=AgreementConfig)
    payments: PaymentsConfig = Field(default_factory=PaymentsConfig)
    scheduling: SchedulingConfig = Field(default_factory=SchedulingConfig)
    knowledge_base: KnowledgeBaseConfig = Field(default_factory=KnowledgeBaseConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)

    def knowledge_base_path(self) -> Path:
        """Resolve the knowledge base directory safely inside PROJECT_ROOT."""
        resolved = (PROJECT_ROOT / self.knowledge_base.directory).resolve()
        root_resolved = PROJECT_ROOT.resolve()
        if not resolved.is_relative_to(root_resolved):
            raise ClientConfigError(
                "knowledge_base.directory escapes the repository root."
            )
        return resolved

    def public_summary(self) -> dict[str, Any]:
        """Return safe, non-secret client settings for the UI and diagnostics."""
        return {
            "client_id": self.client.client_id,
            "display_name": self.client.display_name,
            "brand_badge": self.client.brand_badge,
            "city": self.client.city,
            "timezone": self.client.timezone,
            "contact_hours": self.support.contact_hours,
            "support_email": self.support.email,
            "allowed_cities": list(self.properties.allowed_cities),
            "kyc": {
                "minimum_age": self.kyc.minimum_age,
                "required_documents": list(self.kyc.required_documents),
                "max_retries": self.kyc.max_retries,
            },
            "agreement": {
                "currency": self.agreement.currency,
                "require_owner_review": self.agreement.require_owner_review,
            },
            "payments": {
                "currency": self.payments.currency,
                "min_token_advance": self.payments.min_token_advance,
                "max_token_advance": self.payments.max_token_advance,
            },
            "scheduling": {
                "max_advance_days": self.scheduling.max_advance_days,
            },
            "knowledge_base": {
                "directory": self.knowledge_base.directory,
                "top_k": self.knowledge_base.top_k,
            },
        }


_cache: tuple[str, int, int, ClientConfig] | None = None


def clear_config_cache() -> None:
    """Clear the cached client configuration."""
    global _cache
    _cache = None


def resolve_config_path(config_path: str | Path | None = None) -> tuple[Path, bool]:
    """Return (resolved_path, explicitly_selected)."""
    if config_path is not None:
        raw = str(config_path).strip()
        if not raw:
            raise ClientConfigError("Client configuration path cannot be empty.")
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = PROJECT_ROOT / candidate
        return candidate.resolve(), True

    env_value = os.getenv(CLIENT_CONFIG_ENV)
    if env_value is not None and env_value.strip() != "":
        candidate = Path(env_value.strip())
        if not candidate.is_absolute():
            candidate = PROJECT_ROOT / candidate
        return candidate.resolve(), True

    return DEFAULT_CLIENT_CONFIG_PATH.resolve(), False


def load_client_config(
    config_path: str | Path | None = None,
    *,
    verify_kb_exists: bool = True,
) -> ClientConfig:
    """Load and validate a client YAML file with no silent fallback on errors."""
    resolved, explicit = resolve_config_path(config_path)

    if not resolved.exists():
        if not explicit and resolved == DEFAULT_CLIENT_CONFIG_PATH.resolve():
            return ClientConfig()
        raise ClientConfigError(
            f"Client configuration file not found: {resolved}"
        )

    if not resolved.is_file():
        raise ClientConfigError(
            f"Client configuration path is not a file: {resolved}"
        )

    try:
        raw_text = resolved.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ClientConfigError(
            f"Unable to read client configuration '{resolved}': {exc}"
        ) from exc

    try:
        raw_data = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise ClientConfigError(
            f"Malformed YAML in client configuration '{resolved}': {exc}"
        ) from exc

    if not isinstance(raw_data, dict) or not raw_data:
        raise ClientConfigError(
            f"Client configuration '{resolved}' must be a non-empty YAML mapping."
        )

    _reject_secret_keys(raw_data)

    try:
        config = ClientConfig.model_validate(raw_data)
    except Exception as exc:
        raise ClientConfigError(
            f"Invalid client configuration '{resolved}': {exc}"
        ) from exc

    if verify_kb_exists:
        kb_path = config.knowledge_base_path()
        if not kb_path.is_dir():
            raise ClientConfigError(
                f"Configured knowledge_base.directory does not exist: {kb_path}"
            )
        if not any(kb_path.glob("*.md")):
            raise ClientConfigError(
                f"Configured knowledge_base.directory contains no Markdown files: {kb_path}"
            )

    return config


def get_client_config() -> ClientConfig:
    """Return the active client configuration, reloading if path or file changes."""
    global _cache
    resolved, explicit = resolve_config_path()

    if not resolved.exists():
        if not explicit and resolved == DEFAULT_CLIENT_CONFIG_PATH.resolve():
            return ClientConfig()
        raise ClientConfigError(
            f"Client configuration file not found: {resolved}"
        )

    stat = resolved.stat()
    cache_key = str(resolved)
    if (
        _cache is not None
        and _cache[0] == cache_key
        and _cache[1] == stat.st_mtime_ns
        and _cache[2] == stat.st_size
    ):
        return _cache[3]

    config = load_client_config(resolved, verify_kb_exists=True)
    _cache = (cache_key, stat.st_mtime_ns, stat.st_size, config)
    return config


def validate_client_database_isolation(
    db_path: str | Path | None = None,
    config_path: str | Path | None = None,
) -> None:
    """Prevent a non-default client from silently using the default database."""
    resolved_config, explicit = resolve_config_path(config_path)
    is_non_default = (
        explicit and resolved_config != DEFAULT_CLIENT_CONFIG_PATH.resolve()
    )
    if not is_non_default:
        return

    env_db = os.getenv("PG02_DB_PATH")
    if db_path is not None:
        resolved_db = Path(db_path).resolve()
    elif env_db and env_db.strip():
        resolved_db = Path(env_db.strip()).resolve()
    else:
        raise ClientConfigError(
            "Non-default client configuration requires an explicit PG02_DB_PATH "
            "to prevent accessing the default client's database."
        )

    if resolved_db in DEFAULT_DB_PATHS:
        raise ClientConfigError(
            f"Non-default client configuration '{resolved_config.name}' cannot "
            f"share the default database path '{resolved_db}'. Set PG02_DB_PATH "
            "to a dedicated client database file."
        )


def format_client_prompt_context(config: ClientConfig | None = None) -> str:
    """Build concise prompt context reflecting the active client configuration."""
    cfg = config or get_client_config()
    docs = ", ".join(cfg.kyc.required_documents)
    cities = ", ".join(cfg.properties.allowed_cities)
    return (
        "\n## Active Client Configuration\n\n"
        f"- Client: {cfg.client.display_name} (`{cfg.client.client_id}`)\n"
        f"- Primary city: {cfg.client.city} (allowed: {cities})\n"
        f"- Timezone: {cfg.client.timezone}\n"
        f"- Support hours: {cfg.support.contact_hours}\n"
        f"- Support email: {cfg.support.email}\n"
        f"- Minimum age (demo policy): {cfg.kyc.minimum_age}\n"
        f"- Required KYC documents: {docs}\n"
        f"- Document follow-up max retries: {cfg.kyc.max_retries}\n"
        f"- Agreement currency: {cfg.agreement.currency} (owner review required)\n"
        f"- Token advance bounds: {cfg.payments.min_token_advance} to "
        f"{cfg.payments.max_token_advance} {cfg.payments.currency}\n"
        f"- Move-in max advance window: {cfg.scheduling.max_advance_days} days\n"
        f"- Knowledge base directory: `{cfg.knowledge_base.directory}` "
        f"(top_k={cfg.knowledge_base.top_k})\n"
    )
