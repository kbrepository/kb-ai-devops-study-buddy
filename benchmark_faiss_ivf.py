import time

import faiss
import numpy as np


DIMENSION = 1024
VECTOR_COUNT = 100_000
QUERY_COUNT = 100
TOP_K = 5

NLIST = 100
NPROBE_VALUES = [1, 5, 10, 25, 50, 100]

HNSW_M = 32
EF_CONSTRUCTION = 200
EF_SEARCH_VALUES = [64, 256, 512]

RANDOM_SEED = 42


def generate_data():
    rng = np.random.default_rng(RANDOM_SEED)

    vectors = rng.random(
        (VECTOR_COUNT, DIMENSION),
        dtype=np.float32,
    )

    queries = rng.random(
        (QUERY_COUNT, DIMENSION),
        dtype=np.float32,
    )

    faiss.normalize_L2(vectors)
    faiss.normalize_L2(queries)

    return vectors, queries


def calculate_recall(exact_indices, result_indices):
    matches = 0

    for exact, result in zip(
        exact_indices,
        result_indices,
    ):
        matches += len(
            set(exact) & set(result)
        )

    return matches / exact_indices.size


def get_index_size(index):
    serialized = faiss.serialize_index(index)

    return serialized.nbytes / (1024 ** 2)


def measure_search(index, queries):
    # Warm-up
    index.search(queries, TOP_K)

    timings = []

    for _ in range(3):
        start = time.perf_counter()

        _, indices = index.search(
            queries,
            TOP_K,
        )

        timings.append(
            time.perf_counter() - start
        )

    return float(np.median(timings)), indices


def benchmark_flat(vectors, queries):
    print("\nBuilding Flat index...")

    start = time.perf_counter()

    index = faiss.IndexFlatIP(DIMENSION)
    index.add(vectors)

    build_time = time.perf_counter() - start

    search_time, indices = measure_search(
        index,
        queries,
    )

    print(f"Build time: {build_time:.4f}s")
    print(f"Search time: {search_time:.6f}s")
    print(f"Index size: {get_index_size(index):.2f} MiB")

    return indices, search_time


def benchmark_hnsw(
    vectors,
    queries,
    exact_indices,
    flat_search_time,
):
    print("\nBuilding HNSW index...")

    index = faiss.IndexHNSWFlat(
        DIMENSION,
        HNSW_M,
        faiss.METRIC_INNER_PRODUCT,
    )

    index.hnsw.efConstruction = EF_CONSTRUCTION

    start = time.perf_counter()
    index.add(vectors)
    build_time = time.perf_counter() - start

    print(f"Build time: {build_time:.4f}s")
    print(f"Index size: {get_index_size(index):.2f} MiB")

    for ef_search in EF_SEARCH_VALUES:
        index.hnsw.efSearch = ef_search

        search_time, indices = measure_search(
            index,
            queries,
        )

        recall = calculate_recall(
            exact_indices,
            indices,
        )

        speedup = flat_search_time / search_time

        print(
            f"efSearch={ef_search:<3} "
            f"| Search={search_time:.6f}s "
            f"| Recall@{TOP_K}={recall:.2%} "
            f"| Speedup={speedup:.2f}x"
        )


def benchmark_ivf(
    vectors,
    queries,
    exact_indices,
    flat_search_time,
):
    print("\nBuilding IVF index...")

    quantizer = faiss.IndexFlatIP(DIMENSION)

    index = faiss.IndexIVFFlat(
        quantizer,
        DIMENSION,
        NLIST,
        faiss.METRIC_INNER_PRODUCT,
    )

    # Train the index
    print("Training IVF index...")

    start = time.perf_counter()
    index.train(vectors)
    training_time = time.perf_counter() - start

    print(f"Training time: {training_time:.4f}s")
    print(f"Index trained: {index.is_trained}")

    # Add vectors to trained clusters
    start = time.perf_counter()
    index.add(vectors)
    add_time = time.perf_counter() - start

    print(f"Vector insertion time: {add_time:.4f}s")
    print(f"Total build time: {training_time + add_time:.4f}s")
    print(f"Index size: {get_index_size(index):.2f} MiB")
    print(f"Total vectors: {index.ntotal}")
    print(f"Number of clusters: {index.nlist}")

    print("\nIVF nprobe tuning")
    print("-" * 70)

    for nprobe in NPROBE_VALUES:
        index.nprobe = nprobe

        search_time, indices = measure_search(
            index,
            queries,
        )

        recall = calculate_recall(
            exact_indices,
            indices,
        )

        speedup = flat_search_time / search_time

        print(
            f"nprobe={nprobe:<3} "
            f"| Search={search_time:.6f}s "
            f"| Recall@{TOP_K}={recall:.2%} "
            f"| Speedup={speedup:.2f}x"
        )


def main():
    print("=" * 70)
    print("FAISS Flat vs HNSW vs IVF Benchmark")
    print("=" * 70)

    print(f"Vectors: {VECTOR_COUNT:,}")
    print(f"Dimensions: {DIMENSION}")
    print(f"Queries: {QUERY_COUNT}")
    print(f"Top K: {TOP_K}")
    print(f"FAISS threads: {faiss.omp_get_max_threads()}")

    vectors, queries = generate_data()

    exact_indices, flat_search_time = benchmark_flat(
        vectors,
        queries,
    )

    benchmark_hnsw(
        vectors,
        queries,
        exact_indices,
        flat_search_time,
    )

    benchmark_ivf(
        vectors,
        queries,
        exact_indices,
        flat_search_time,
    )


if __name__ == "__main__":
    main()