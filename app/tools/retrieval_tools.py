"""Read-only knowledge base retrieval tools."""

import json

from langchain_core.tools import tool

from app.rag import search_knowledge_base


@tool
def search_documents(query: str) -> str:
    """Search project policy documents for KYC, onboarding,
    payments, agreements and move-in guidance.

    Use for general policy questions, not tenant-specific
    records or approval decisions.
    """

    query = query.strip()

    if not query:
        return json.dumps({
            "error": "Search query cannot be empty"
        })

    try:
        documents = search_knowledge_base(
            query=query,
            top_k=3,
        )

    except OSError:
        return json.dumps({
            "error": "Knowledge base could not be read"
        })

    return json.dumps({
        "query": query,
        "found": bool(documents),
        "count": len(documents),
        "documents": documents,
        "message": (
            "Relevant policy documents retrieved."
            if documents
            else "No relevant policy documents found."
        ),
    }, ensure_ascii=False)