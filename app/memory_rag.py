"""Conversation recall and offline RAG response helpers."""

import json
import re

from langchain_core.messages import HumanMessage


def recall_tenant_id(messages) -> str | None:
    """Recall an explicitly supplied tenant ID."""

    for message in reversed(messages):
        if not isinstance(message, HumanMessage):
            continue

        if not isinstance(message.content, str):
            continue

        match = re.fullmatch(
            r"my tenant id is\s+(TEN\d+)[.!]?",
            message.content.strip(),
            re.I,
        )

        if match:
            return match.group(1).upper()

    return None


def is_memory_question(text: str) -> bool:
    """Identify supported tenant ID recall questions."""

    return bool(re.fullmatch(
        r"(?:what is|what's|do you remember|recall)"
        r"\s+my tenant id[.?!]?",
        text.strip(),
        re.I,
    ))


def is_policy_question(text: str) -> bool:
    """Recognize read-only policy questions."""

    text = text.strip().lower()

    if text.startswith("search documents "):
        return True

    question_prefix = re.match(
        r"^(?:what|which|how|why|when|can|do|does|"
        r"is|are|tell me|explain)\b",
        text,
    )

    policy_topic = re.search(
        r"\b(?:kyc|documents?|onboarding|"
        r"payments?|token advance|move[- ]in|"
        r"agreements?|warden|approval|"
        r"police verification|aadhaar)\b",
        text,
    )

    # Record-specific requests need database tools,
    # not general policy documents.
    record_identifier = re.search(
        r"\b(?:TEN|PAY|DOC|BED|PG)\d+\b",
        text,
        re.I,
    )

    return bool(
        question_prefix
        and policy_topic
        and not record_identifier
    )


def format_retrieval_response(content: str) -> str:
    """Produce a grounded offline response with sources."""

    try:
        result = json.loads(content)

    except (TypeError, json.JSONDecodeError):
        return "The document search returned invalid data."

    if result.get("error"):
        return result["error"]

    documents = result.get("documents", [])

    if not documents:
        return (
            "No relevant policy documents were found. "
            "Please provide a more specific policy question."
        )

    # Extractive offline response from the highest-ranked
    # document rather than inventing a generated answer.
    document = documents[0]

    return (
        "According to the project knowledge base:\n\n"
        f"{document['content']}\n\n"
        f"Source: {document['source']}"
    )