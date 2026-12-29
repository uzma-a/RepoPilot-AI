import re
from functools import lru_cache
from qdrant_client import QdrantClient, models
from app.core.config import get_settings


@lru_cache
def get_client() -> QdrantClient:
    return QdrantClient(url=get_settings().qdrant_url, timeout=30)


def collection() -> str:
    return "chunks_" + re.sub(r"\W+", "_", get_settings().embedding_model)


def match(**values) -> models.Filter:
    return models.Filter(must=[models.FieldCondition(key=k, match=models.MatchValue(value=v))
                               for k, v in values.items()])


def reusable(ids: list[int]) -> dict[int, list[float]]:
    client = get_client()
    if not ids or not client.collection_exists(collection()):
        return {}
    return {p.id: p.vector for p in client.retrieve(collection(), ids, with_vectors=True)}


def replace(snapshot_id: int, points: list[tuple[int, str, list[float]]]) -> None:
    client, name = get_client(), collection()
    if not points:
        return
    if not client.collection_exists(name):
        client.create_collection(name, vectors_config=models.VectorParams(
            size=len(points[0][2]), distance=models.Distance.COSINE))
    client.delete(name, points_selector=models.FilterSelector(filter=match(snapshot_id=snapshot_id)))
    for i in range(0, len(points), 128):
        client.upsert(name, [models.PointStruct(id=pid, vector=vec, payload={
            "snapshot_id": snapshot_id, "scheme": scheme}) for pid, scheme, vec in points[i:i + 128]])


def search(vector: list[float], snapshot_id: int, scheme: str, limit: int) -> list[tuple[int, float]]:
    hits = get_client().query_points(collection(), query=vector, limit=limit,
                                     query_filter=match(snapshot_id=snapshot_id, scheme=scheme))
    return [(p.id, p.score) for p in hits.points]
