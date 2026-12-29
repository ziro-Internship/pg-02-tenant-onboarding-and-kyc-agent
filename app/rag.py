"""Local document retrieval for the PG onboarding agent."""

import math
import re
from collections import Counter
from pathlib import Path


KNOWLEDGE_BASE_DIR = (
    Path(__file__).resolve().parents[1]
    / "knowledge_base"
)

STOP_WORDS = {
    "a", "an", "the", "is", "are", "was", "were",
    "what", "which", "who", "when", "where", "why",
    "how", "can", "could", "should", "would",
    "do", "does", "did", "i", "me", "my", "you",
    "your", "it", "its", "of", "for", "to", "in",
    "on", "at", "and", "or", "with", "be", "as",
    "from", "about", "please", "tell", "explain",
    "this", "that", "have", "has", "need",
    "search", "policy", "policies",
}

TOKEN_ALIASES = {
    "documents": "document",
    "requirements": "requirement",
    "payments": "payment",
    "appointments": "appointment",
    "approvals": "approval",
    "agreements": "agreement",
    "photos": "photograph",
    "photo": "photograph",
    "aadhaar": "aadhaar",
    "aadhar": "aadhaar",
    "scheduling": "schedule",
}


def tokenize(text: str) -> list[str]:
    """Normalize text into searchable terms."""

    text = text.lower().replace("move-in", "movein")
    text = text.replace("move in", "movein")

    tokens = re.findall(r"[a-z0-9]+", text)

    return [
        TOKEN_ALIASES.get(token, token)
        for token in tokens
        if token not in STOP_WORDS
    ]


def load_documents(
    directory: Path | None = None,
) -> list[dict]:
    """Load Markdown documents from the knowledge base."""

    directory = (
        Path(directory)
        if directory is not None
        else KNOWLEDGE_BASE_DIR
    )

    if not directory.is_dir():
        return []

    documents = []

    for path in sorted(directory.glob("*.md")):
        # Do not follow symbolic links outside the corpus.
        if path.is_symlink() or not path.is_file():
            continue

        content = path.read_text(
            encoding="utf-8-sig"
        ).strip()

        if not content:
            continue

        title = path.stem.replace("_", " ").title()

        for line in content.splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
                break

        documents.append({
            "source": path.name,
            "title": title,
            "content": content,
        })

    return documents


def search_knowledge_base(
    query: str,
    top_k: int = 3,
    directory: Path | None = None,
) -> list[dict]:
    """Rank documents using weighted lexical relevance."""

    if not isinstance(query, str):
        return []

    query_terms = set(tokenize(query))

    if not query_terms or top_k <= 0:
        return []

    if directory is not None:
        resolved_directory = Path(directory)
    else:
        from app.config import get_client_config

        resolved_directory = get_client_config().knowledge_base_path()

    documents = load_documents(resolved_directory)

    if not documents:
        return []

    document_tokens = [
        tokenize(document["content"])
        for document in documents
    ]

    document_frequency = Counter()

    for tokens in document_tokens:
        document_frequency.update(set(tokens))

    results = []

    for document, tokens in zip(
        documents, document_tokens
    ):
        counts = Counter(tokens)
        title_terms = set(
            tokenize(document["title"])
        )

        matched = query_terms.intersection(counts)

        if not matched:
            continue

        score = 0.0

        for term in matched:
            idf = math.log(
                (len(documents) + 1)
                / (document_frequency[term] + 1)
            ) + 1

            score += (
                1 + math.log(counts[term])
            ) * idf

            if term in title_terms:
                score += 2 * idf

        coverage = len(matched) / len(query_terms)

        score *= coverage

        results.append({
            "source": document["source"],
            "title": document["title"],
            "content": document["content"],
            "score": round(score, 4),
            "matched_terms": sorted(matched),
        })

    results.sort(
        key=lambda item: (
            -item["score"],
            item["source"],
        )
    )

    return results[:top_k]