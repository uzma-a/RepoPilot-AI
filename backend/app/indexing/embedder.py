from functools import lru_cache
from app.core.config import get_settings

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache
def model():
    import torch  # heavy and only installed in the Docker image
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(get_settings().embed_threads)  # keeps a laptop responsive
    name = get_settings().embedding_model
    try:  # a downloaded model must not depend on the network
        return SentenceTransformer(name, device="cpu", local_files_only=True)
    except OSError:
        return SentenceTransformer(name, device="cpu")


def embed(texts: list[str]) -> list[list[float]]:
    return model().encode(texts, batch_size=16, normalize_embeddings=True).tolist()
