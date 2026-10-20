from threading import Lock

from sentence_transformers import SentenceTransformer


MODEL_NAME = "all-MiniLM-L6-v2"
_model = None
_model_lock = Lock()


def _load_model() -> SentenceTransformer:
    """Load the configured encoder once, on first embedding request.

    The lock also prevents duplicate initialization if concurrent requests
    arrive before the first model load completes. Importing the API does not
    download the model. Loading failures identify the model and preserve the
    original exception as their cause.
    """
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                try:
                    _model = SentenceTransformer(MODEL_NAME)
                except Exception as exc:
                    raise RuntimeError(
                        f"Could not load Sentence-BERT model '{MODEL_NAME}'. "
                        "Check the model cache and Hugging Face connectivity, then retry."
                    ) from exc
    return _model


def generate_embedding(text: str) -> list[float]:
    """Generate a normalized semantic embedding for the supplied text."""
    embedding = _load_model().encode(
        text,
        normalize_embeddings=True,
    )
    return embedding.tolist()
