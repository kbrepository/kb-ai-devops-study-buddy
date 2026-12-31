"""Prepare versioned Markdown candidates offline; optionally embed with Bedrock."""

import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path

from agent import corpus
from agent.markdown_chunker import CHUNKER_VERSION, TARGET_WORDS, split_markdown

KNOWLEDGE_BASE = Path("knowledge_base")
EKS_SOURCE = "kubernetes/eks-deployment.md"
LABELS = Path("evaluation/corpus_labels_v0_9.json")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def normalize(text):
    return " ".join(text.casefold().split())


def resolve_anchor(records, source, anchor):
    """Resolve a human-authored passage anchor, not a rank or an old chunk ID."""
    matches = [
        row for row in records
        if row["source"] == source and normalize(anchor) in normalize(row["content"])
    ]
    if len(matches) != 1:
        raise ValueError(f"Expected one label match, found {len(matches)}: {source}: {anchor!r}")
    return {"source": source, "chunk_id": matches[0]["chunk_id"]}


def make_datasets(records, expanded):
    anchors = read_json(LABELS)
    datasets = {}
    for name in ("retrieval_dataset.json", "retrieval_holdout.json"):
        rows = read_json(Path("evaluation") / name)
        if {row["id"] for row in rows} != set(anchors[name]):
            raise ValueError(f"Label IDs do not match {name}")
        for row in rows:
            label = resolve_anchor(records, row["expected_source"], anchors[name][row["id"]])
            row["expected_chunk_id"] = label["chunk_id"]
        datasets[name] = rows

    name = "generation_dataset.json"
    rows = read_json(Path("evaluation") / name)
    labeled = {row["id"] for row in rows if row["expected_evidence"]}
    if labeled != set(anchors[name]):
        raise ValueError("Generation label IDs do not match the original dataset.")
    for row in rows:
        if not row["expected_evidence"]:
            continue
        if len(row["expected_evidence"]) != 1:
            raise ValueError(f"Add explicit anchors for every evidence item: {row['id']}")
        source = row["expected_evidence"][0]["source"]
        anchor = anchors[name][row["id"]]
        if expanded and row["id"] == "gen_partial_001":
            source = EKS_SOURCE
            anchor = "A deployment workflow starts with application source and a Dockerfile"
            row.update(
                category="answerable",
                reference_answer=(
                    "AWS manages the EKS control plane. The engineer configures access, compute, networking, "
                    "security, deployment and operations. Build and test a uniquely tagged container image, "
                    "authenticate to Amazon ECR and push the image. Configure kubectl for the authorized EKS "
                    "cluster, then apply Deployment and Service manifests pointing to the image. Check rollout "
                    "status, ready replicas, logs and application health; diagnose or roll back failures."
                ),
                expected_concepts=["control plane", "Dockerfile", "ECR", "kubectl", "Deployment", "Service", "rollout status"],
                known_gaps=[],
            )
        row["expected_evidence"] = [resolve_anchor(records, source, anchor)]
    datasets[name] = rows

    if expanded:
        rows = read_json(Path("evaluation/retrieval_eks_v0_9.json"))
        datasets["retrieval_eks.json"] = []
        for row in rows:
            label = resolve_anchor(records, EKS_SOURCE, row["anchor"])
            datasets["retrieval_eks.json"].append({
                "id": row["id"], "question": row["question"],
                "expected_source": label["source"], "expected_chunk_id": label["chunk_id"],
            })
    return datasets


def prepare(version):
    if version not in corpus.VARIANTS:
        raise ValueError(f"Invalid candidate: {version}")
    expanded = version == "v0.9-expanded"
    root = corpus.CORPUS_DIR / version
    if root.exists():
        raise FileExistsError(f"{root} already exists. Keep existing artifacts; move the directory aside to rebuild.")

    records, sources = [], {}
    for file in sorted(KNOWLEDGE_BASE.rglob("*.md")):
        source = file.relative_to(KNOWLEDGE_BASE).as_posix()
        if source == EKS_SOURCE and not expanded:
            continue
        sources[source] = corpus.sha256(file)
        for i, chunk in enumerate(split_markdown(file.read_text(encoding="utf-8"))):
            # Sequential IDs are only meaningful inside a particular corpus.
            records.append({"source": source, "chunk_id": i,
                            "heading_path": list(chunk.heading_path), "content": chunk.content})
    if not records or (expanded and EKS_SOURCE not in sources):
        raise ValueError("Expected knowledge-base files are missing.")
    datasets = make_datasets(records, expanded)
    corpus.CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=version + "-", dir=corpus.CORPUS_DIR))
    try:
        write_json(staging / corpus.METADATA, records)
        for name, data in datasets.items():
            write_json(staging / name, data)
        artifacts = {p.name: corpus.sha256(p) for p in sorted(staging.iterdir())}
        manifest = {
            "schema_version": 1, "corpus": version, "chunker": CHUNKER_VERSION,
            "target_words": TARGET_WORDS, "embedding_model": corpus.EMBEDDING_MODEL,
            "dimension": corpus.DIMENSION, "sources": sources,
            "chunks": len(records), "artifacts": artifacts,
            "label_inputs": {str(p): corpus.sha256(p) for p in [
                LABELS, Path("evaluation/retrieval_dataset.json"), Path("evaluation/retrieval_holdout.json"),
                Path("evaluation/generation_dataset.json"),
                *([Path("evaluation/retrieval_eks_v0_9.json")] if expanded else []),
            ]},
        }
        write_json(staging / "manifest.json", manifest)
        # Publish only after all labels and hashes were generated successfully.
        if root.exists():
            raise FileExistsError(root)
        staging.rename(root)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return manifest


def embed(version, embedding_fn=None):
    """Build FlatIP from the immutable metadata; publish the manifest last."""
    import faiss
    import numpy as np

    root = corpus.CORPUS_DIR / version
    manifest = corpus.load_manifest(version)
    metadata = read_json(corpus.verified_artifact(corpus.METADATA, version))
    if corpus.INDEX in manifest["artifacts"]:
        corpus.verified_artifact(corpus.INDEX, version)
        raise FileExistsError(f"Index already built for {version}.")
    if len(metadata) != manifest["chunks"]:
        raise ValueError("Manifest chunk count mismatch.")
    if manifest["embedding_model"] != corpus.EMBEDDING_MODEL or manifest["dimension"] != corpus.DIMENSION:
        raise ValueError("Embedding configuration mismatch.")
    if embedding_fn is None:
        from agent.embeddings import get_embedding
        embedding_fn = get_embedding
    lock = root / ".embedding.lock"
    with lock.open("x") as owner:
        owner.write(str(os.getpid()))
    try:
        vectors = []
        for i, row in enumerate(metadata, 1):
            vector = np.asarray(embedding_fn(row["content"]), dtype="float32")
            if (vector.shape != (corpus.DIMENSION,) or not np.isfinite(vector).all()
                    or not np.isfinite(np.linalg.norm(vector)) or np.linalg.norm(vector) == 0):
                raise ValueError(f"Invalid embedding for {row['source']} chunk {row['chunk_id']}")
            vectors.append(vector)
            if i % 20 == 0 or i == len(metadata):
                print(f"Embedded {i}/{len(metadata)} chunks", flush=True)
        matrix = np.stack(vectors)
        faiss.normalize_L2(matrix)
        index = faiss.IndexFlatIP(corpus.DIMENSION)
        index.add(matrix)
        index_temp = root / ".index.tmp"
        faiss.write_index(index, str(index_temp))
        manifest["artifacts"][corpus.INDEX] = corpus.sha256(index_temp)
        manifest_temp = root / ".manifest.tmp"
        write_json(manifest_temp, manifest)
        os.replace(index_temp, root / corpus.INDEX)
        os.replace(manifest_temp, root / "manifest.json")
    finally:
        for name in (".index.tmp", ".manifest.tmp", ".embedding.lock"):
            (root / name).unlink(missing_ok=True)
    return len(metadata)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=corpus.VARIANTS, required=True)
    parser.add_argument("--embed", action="store_true", help="Make paid Titan embedding calls for an already prepared candidate.")
    args = parser.parse_args()
    try:
        if args.embed:
            manifest = corpus.load_manifest(args.variant)
            print(f"Building {args.variant}: up to {manifest['chunks']} logical embedding requests, plus retries.")
            count = embed(args.variant)
            print(f"FAISS index ready: {count} vectors.")
        else:
            manifest = prepare(args.variant)
            print(f"Prepared {args.variant}: {manifest['chunks']} chunks from {len(manifest['sources'])} files.")
            print("Metadata, manifest and remapped datasets ready. No AWS calls.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
