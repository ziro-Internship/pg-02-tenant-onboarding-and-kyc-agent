"""Day 10: Knowledge base retrieval tests."""

import json

from app.rag import (
    load_documents,
    search_knowledge_base,
)

from app.tools import TOOLS, NEEDS_APPROVAL
from app.tools.retrieval_tools import search_documents


def test_knowledge_base_loads():
    documents = load_documents()

    assert len(documents) >= 4

    assert all(
        document["source"].endswith(".md")
        for document in documents
    )


def test_kyc_document_retrieval():
    results = search_knowledge_base(
        "KYC Aadhaar photograph college ID"
    )

    assert results
    assert results[0]["source"] == "kyc_policy.md"


def test_payment_document_retrieval():
    results = search_knowledge_base(
        "payment token advance"
    )

    assert results
    assert results[0]["source"] == "payment_policy.md"


def test_move_in_document_retrieval():
    results = search_knowledge_base(
        "move-in scheduling appointment eligibility"
    )

    assert results
    assert results[0]["source"] == "move_in_policy.md"


def test_unrelated_query():
    results = search_knowledge_base(
        "quantum astronomy galaxies"
    )

    assert results == []


def test_empty_query():
    assert search_knowledge_base("") == []


def test_result_limit():
    results = search_knowledge_base(
        "approval",
        top_k=1,
    )

    assert len(results) == 1


def test_missing_knowledge_base(tmp_path):
    results = search_knowledge_base(
        "KYC",
        directory=tmp_path / "missing",
    )

    assert results == []


def test_document_search_tool():
    result = json.loads(
        search_documents.invoke({
            "query": "KYC Aadhaar documents"
        })
    )

    assert result["found"] is True
    assert result["count"] > 0
    assert result["documents"][0]["source"] == (
        "kyc_policy.md"
    )


def test_document_search_no_results():
    result = json.loads(
        search_documents.invoke({
            "query": "quantum astronomy galaxies"
        })
    )

    assert result["found"] is False
    assert result["documents"] == []


def test_empty_tool_query():
    result = json.loads(
        search_documents.invoke({"query": ""})
    )

    assert "error" in result


def test_retrieval_tool_registration():
    names = {tool.name for tool in TOOLS}

    assert "search_documents" in names
    assert "search_documents" not in NEEDS_APPROVAL