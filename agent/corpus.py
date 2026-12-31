"""Version-aware loading of immutable local retrieval artifacts."""

import hashlib
import json
import os
from pathlib import Path

BASELINE = "v0.8"
VARIANTS = ("v0.9-markdown", "v0.9-expanded")
CORPUS_DIR = Path("data/corpora")
EMBEDDING_MODEL = "amazon.titan-embed-text-v2:0"
DIMENSION = 1024
METADATA = "faiss_metadata.json"
INDEX = "faiss_index.bin"
DATASETS = ("retrieval_dataset.json", "retrieval_holdout.json", "generation_dataset.json", "retrieval_eks.json")


def active_corpus():
    version = os.environ.get("RAG_CORPUS", BASELINE)
    if version not in (BASELINE, *VARIANTS):
        raise ValueError(f"Unknown RAG_CORPUS={version!r}. Choose {BASELINE} or {', '.join(VARIANTS)}.")
    return version


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_manifest(version):
    if version not in VARIANTS:
        raise ValueError(f"Not a candidate corpus: {version}")
    root = CORPUS_DIR / version
    path = root / "manifest.json"
    if not path.exists():
        raise FileNotFoundError(f"{version} is not prepared. Run python build_corpus.py --variant {version}.")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or manifest.get("corpus") != version:
        raise ValueError(f"Invalid manifest: {path}")
    return manifest


def verified_artifact(name, version=None):
    version = version or active_corpus()
    manifest = load_manifest(version)
    path = CORPUS_DIR / version / name
    digest = manifest["artifacts"].get(name)
    if digest is None or not path.is_file():
        raise FileNotFoundError(f"{name} is not built for {version}. Prepare the corpus; use --embed for FAISS.")
    if sha256(path) != digest:
        raise ValueError(f"{version}: {name} does not match its manifest. Refusing to mix artifacts.")
    return path


def resolve_dataset(name, explicit=None):
    """Use only manifest-verified candidate labels; never reuse legacy IDs."""
    version = active_corpus()
    if version == BASELINE:
        return Path(explicit) if explicit is not None else Path("evaluation") / name
    # Existing CLI filenames act as logical dataset names in candidate mode.
    # Reject arbitrary same-basename paths rather than silently mixing labels.
    if explicit is not None:
        explicit = Path(explicit)
        name = explicit.name
        allowed = [Path("evaluation") / name, CORPUS_DIR / version / name]
        if explicit.resolve() not in [p.resolve() for p in allowed]:
            raise ValueError("Candidate runs require their versioned dataset; use evaluation/<dataset-name>.json.")
    if name not in DATASETS:
        raise ValueError(f"Unknown candidate dataset: {name}")
    return verified_artifact(name, version)


def corpus_info():
    version = active_corpus()
    if version == BASELINE:
        return {"corpus": version, "metadata_sha256": sha256(Path("data") / METADATA),
                "embedding_model": EMBEDDING_MODEL}
    manifest = load_manifest(version)
    return {"corpus": version, "metadata_sha256": manifest["artifacts"][METADATA],
            "embedding_model": manifest["embedding_model"],
            "chunker": manifest["chunker"]}
