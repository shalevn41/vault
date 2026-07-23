import uuid

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from app.core.config import settings
from app.services.embeddings import EMBEDDING_DIM

COLLECTION_NAME = "vault_chunks"

# Namespace for deterministic point ids: same (document_id, chunk_index) always
# maps to the same UUID, so re-running ingestion upserts instead of duplicating.
_POINT_ID_NAMESPACE = uuid.UUID("6f6f6f2e-1f8a-4a2f-9b0e-0a1a2a3a4a5a")

_client: QdrantClient | None = None


def get_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(url=settings.qdrant_url)
    return _client


def ensure_collection() -> None:
    client = get_client()
    if client.collection_exists(COLLECTION_NAME):
        return
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=qm.VectorParams(size=EMBEDDING_DIM, distance=qm.Distance.COSINE),
    )


def _point_id(document_id: int, chunk_index: int) -> str:
    return str(uuid.uuid5(_POINT_ID_NAMESPACE, f"{document_id}:{chunk_index}"))


def upsert_chunks(
    *,
    org_id: int,
    document_id: int,
    document_title: str,
    chunks: list[str],
    vectors: list[list[float]],
) -> None:
    if not chunks:
        return
    points = [
        qm.PointStruct(
            id=_point_id(document_id, idx),
            vector=vector,
            payload={
                "org_id": org_id,
                "document_id": document_id,
                "chunk_index": idx,
                "text": chunk,
                "document_title": document_title,
            },
        )
        for idx, (chunk, vector) in enumerate(zip(chunks, vectors))
    ]
    get_client().upsert(collection_name=COLLECTION_NAME, points=points)


def search_chunks(org_id: int, query_vector: list[float], top_k: int = 6) -> list[qm.ScoredPoint]:
    result = get_client().query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        query_filter=qm.Filter(must=[qm.FieldCondition(key="org_id", match=qm.MatchValue(value=org_id))]),
        limit=top_k,
    )
    return result.points


def delete_document_chunks(document_id: int) -> None:
    get_client().delete(
        collection_name=COLLECTION_NAME,
        points_selector=qm.FilterSelector(
            filter=qm.Filter(must=[qm.FieldCondition(key="document_id", match=qm.MatchValue(value=document_id))])
        ),
    )
