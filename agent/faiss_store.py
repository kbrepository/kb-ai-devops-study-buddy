import json
from pathlib import Path

from agent.vector_store import load_vectors
from agent import corpus

FAISS_INDEX_FILE = Path("data/faiss_index.bin")
FAISS_METADATA_FILE = Path("data/faiss_metadata.json")


def build_faiss_index():
    import faiss
    import numpy as np

    # Loads chunks, each contains chunks, embeddings, and metadata.
    vectors = load_vectors()

    if not vectors:
        raise ValueError("No vectors found. Run build_vectors.py first.")

    # NumPy matrix is a specialized, high-performance structure designed strictly for numerical computations.
    embeddings = np.array(
        [item["embedding"] for item in vectors],
        dtype="float32"
    )
    # np.shape() returns a tuple representing the dimensions of an array.
    dimension = embeddings.shape[1]

    # IndexFlatIP - a fundamental, brute-force search index in the FAISS (Facebook AI Similarity Search) library.
    # Here we are it creates Empty Search Index.
    index = faiss.IndexFlatIP(dimension)

    faiss.normalize_L2(embeddings)
    index.add(embeddings)

    faiss.write_index(index, str(FAISS_INDEX_FILE))

    metadata = [
        {
            "source": item["source"],
            "chunk_id": item["chunk_id"],
            "content": item["content"],
        }
        for item in vectors
    ]

    with open(FAISS_METADATA_FILE, "w") as file:
        json.dump(metadata, file, indent=4)

    return len(metadata)


def load_faiss_index():
    import faiss

    version = corpus.active_corpus()
    if version != corpus.BASELINE:
        path = corpus.verified_artifact(corpus.INDEX, version)
        manifest = corpus.load_manifest(version)
        corpus.verified_artifact(corpus.METADATA, version)
        index = faiss.read_index(str(path))
        if (index.ntotal != manifest["chunks"] or index.d != manifest["dimension"]
                or index.metric_type != faiss.METRIC_INNER_PRODUCT):
            raise ValueError("Candidate FAISS index does not match its manifest.")
        return index

    if not FAISS_INDEX_FILE.exists():
        raise FileNotFoundError("FAISS index not found. Build it first.")

    return faiss.read_index(str(FAISS_INDEX_FILE))


def load_faiss_metadata():
    version = corpus.active_corpus()
    if version != corpus.BASELINE:
        path = corpus.verified_artifact(corpus.METADATA, version)
        records = json.loads(path.read_text(encoding="utf-8"))
        if len(records) != corpus.load_manifest(version)["chunks"]:
            raise ValueError("Candidate metadata count does not match manifest.")
        return records
    with open(FAISS_METADATA_FILE, "r", encoding="utf-8") as file:
        return json.load(file)
