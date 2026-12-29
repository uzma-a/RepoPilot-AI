from functools import lru_cache
from app.core.config import get_settings


@lru_cache
def model():
    from sentence_transformers import CrossEncoder  # only in the Docker image

    name = get_settings().rerank_model
    try:
        return CrossEncoder(name, device="cpu", local_files_only=True)
    except OSError:
        return CrossEncoder(name, device="cpu")


def score(query: str, passages: list[str]) -> list[float]:
    return model().predict([(query, p) for p in passages], batch_size=8).tolist()
