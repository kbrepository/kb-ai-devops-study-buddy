"""Read the historical v0.6 rank lists without calling Bedrock or FAISS."""

import hashlib
import json
from pathlib import Path


def fingerprint(records):
    # Ignore file formatting differences such as CRLF vs LF.
    return hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()


def load_replay(dataset, metadata):
    path = Path(__file__).with_name("faiss_v0_6.json")
    saved = json.loads(path.read_text(encoding="utf-8"))
    if (
        fingerprint(dataset) != saved["dataset_sha256"]
        or fingerprint(metadata) != saved["metadata_sha256"]
    ):
        raise ValueError("Replay requires the original v0.6 dataset and metadata.")

    chunks = {(row["source"], row["chunk_id"]): row for row in metadata}
    rankings = {}
    for query_id, rows in saved["rankings"].items():
        rankings[query_id] = [
            {**chunks[source, chunk_id], "score": score} for source, chunk_id, score in rows
        ]
    return rankings
