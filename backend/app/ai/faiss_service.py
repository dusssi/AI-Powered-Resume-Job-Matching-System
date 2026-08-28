import numpy as np
import faiss


def create_faiss_index(embeddings: list[list[float]]) -> faiss.Index:
    """
    Create a FAISS index from normalized embeddings.

    Because our Sentence-BERT embeddings are normalized,
    inner product is equivalent to cosine similarity.
    """

    if not embeddings:
        raise ValueError("No embeddings provided.")

    vectors = np.asarray(
        embeddings,
        dtype="float32",
    )

    dimension = vectors.shape[1]

    index = faiss.IndexFlatIP(dimension)
    index.add(vectors)

    return index


def search_faiss(
    index: faiss.Index,
    query_embedding: list[float],
    top_k: int = 5,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Search the FAISS index using a query embedding.

    Returns:
        scores: similarity scores
        indices: positions of matching vectors
    """

    query_vector = np.asarray(
        [query_embedding],
        dtype="float32",
    )

    top_k = min(top_k, index.ntotal)

    scores, indices = index.search(
        query_vector,
        top_k,
    )

    return scores[0], indices[0]