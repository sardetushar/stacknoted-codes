"""Scoped episodic search with synthetic embeddings; no network calls."""
from langgraph.store.memory import InMemoryStore

from memory_lab import Scope


def fixture_embeddings(texts):
    # Three hand-coded dimensions for certificate, database and other.
    # These are labels for a retrieval plumbing test, not learned embeddings.
    result = []
    for text in texts:
        words = text.lower()
        certificate = "certificate" in words or "tls" in words
        database = "database" in words
        result.append([float(certificate), float(database),
                       float(not (certificate or database))])
    return result


def recall_episodes(store, scope, query):
    namespace = (scope.tenant, scope.user, "episodes")
    matches = store.search(
        namespace, query=query, limit=3,
        filter={"reviewed": True, "expires_at": {"$gt": scope.now}},
    )
    return [
        item for item in matches
        if item.namespace == namespace and item.score is not None and item.score >= 0.8
    ]


def fixture_store():
    store = InMemoryStore(index={
        "embed": fixture_embeddings, "dims": 3, "fields": ["summary"],
    })
    for tenant, key, summary, expires, reviewed in (
        ("acme", "INC-7", "Certificate renewal fixed the TLS warning.", 200, True),
        ("acme", "INC-8", "Database connection pool was saturated.", 200, True),
        ("acme", "INC-9", "Expired certificate episode.", 100, True),
        ("acme", "INC-10", "Unreviewed certificate episode.", 200, False),
        ("beta", "INC-11", "Another tenant's certificate episode.", 200, True),
    ):
        store.put((tenant, "sam", "episodes"), key, {
            "summary": summary, "expires_at": expires, "reviewed": reviewed,
            "source": key,
        })
    return store


if __name__ == "__main__":
    store = fixture_store()
    scope = Scope("acme", "sam", 100)
    for query in ("TLS certificate issue", "database pool", "laptop battery"):
        print(query, "=>", [item.key for item in recall_episodes(store, scope, query)])
