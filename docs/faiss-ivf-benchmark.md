# FAISS Vector Search Benchmark — Flat vs HNSW vs IVF

## 1. Objective

As part of the AI DevOps Study Buddy project, this experiment explores how different vector-search algorithms behave as the knowledge base grows.

Previous milestones introduced:

- Manual cosine similarity search
- FAISS IndexFlatIP
- HNSW-based approximate nearest-neighbor search
- HNSW scaling and efSearch tuning

This milestone introduces the Inverted File Index (IVF) and compares three FAISS index types under the same experimental conditions:

- IndexFlatIP
- IndexHNSWFlat
- IndexIVFFlat

The objective is to understand the architectural trade-offs between:

- Retrieval accuracy
- Search performance
- Index construction time
- Index storage requirements
- Training requirements
- Scalability and operational complexity

The objective is not to identify a universally superior algorithm, but to understand how to select an appropriate vector-search strategy based on application requirements.

---

## 2. Understanding the Search Algorithms

### IndexFlatIP — Exact Search

IndexFlatIP performs exhaustive similarity search by comparing the query vector against every indexed vector.

Characteristics:

- Exact nearest-neighbor retrieval
- No index training required
- Minimal index construction overhead
- Search computation increases with dataset size
- Used as the ground-truth baseline for this experiment

### IndexHNSWFlat — Graph-Based Search

Hierarchical Navigable Small World (HNSW) constructs a hierarchical graph connecting neighboring vectors.

Instead of comparing every vector, HNSW navigates the graph to discover promising nearest-neighbor candidates.

Important parameters:

| Parameter | Description |
|---|---|
| M | Controls graph connectivity |
| efConstruction | Controls candidate exploration during graph construction |
| efSearch | Controls candidate exploration during query execution |

Increasing efSearch generally improves recall at the cost of additional search computation.

### IndexIVFFlat — Cluster-Based Search

The Inverted File Index partitions the vector space into multiple clusters using learned centroids.

During index construction:

1. Train the index using representative vectors.
2. Learn cluster centroids through clustering.
3. Assign each vector to its closest centroid.
4. Store each indexed vector in its corresponding inverted list.

During retrieval:

1. Compare the query vector against cluster centroids.
2. Identify the most promising clusters.
3. Search vectors within the selected clusters.
4. Return the Top-K nearest neighbors.

Important parameters:

| Parameter | Description |
|---|---|
| nlist | Total number of inverted lists or clusters |
| nprobe | Number of inverted lists searched per query |

Unlike HNSW, IVF requires a separate index-training phase before vectors can be inserted.

Each indexed vector entry belongs to one inverted list in standard IndexIVFFlat.

---

## 3. Similarity Metric

All three indexes use inner-product similarity with L2-normalized vectors.

For normalized vectors, inner product is equivalent to cosine similarity.

This maintains consistency with the existing semantic retrieval implementation in the AI DevOps Study Buddy.

The IVF implementation uses an IndexFlatIP coarse quantizer to identify the most relevant cluster centroids.

---

## 4. Benchmark Configuration

| Parameter | Value |
|---|---|
| Dataset size | 100,000 vectors |
| Vector dimensions | 1,024 |
| Vector data type | float32 |
| Number of queries | 100 |
| Top-K | 5 |
| Similarity metric | Inner product with L2 normalization |
| Random seed | 42 |
| FAISS threads | 8 |
| Search warm-up | Enabled |
| Timed search iterations | 3 |
| Reported search time | Median |
| Dataset type | Synthetic random vectors |

The embedding dimension of 1,024 matches the Amazon Titan Text Embeddings V2 configuration used in the project.

All three algorithms use the same dataset and query vectors to ensure a consistent comparison.

The benchmark runs locally and does not invoke Amazon Bedrock or incur embedding-generation costs.

### HNSW Configuration

| Parameter | Value |
|---|---|
| M | 32 |
| efConstruction | 200 |
| efSearch | 64, 256, 512 |

### IVF Configuration

| Parameter | Value |
|---|---|
| nlist | 100 |
| nprobe | 1, 5, 10, 25, 50, 100 |
| Coarse quantizer | IndexFlatIP |
| Index type | IndexIVFFlat |

---

## 5. Evaluation Metrics

### Recall@5

Recall@5 measures how many of the exact Top-5 nearest neighbors are successfully retrieved by an approximate search algorithm.

For each query, the retrieved vector IDs are compared against the exact results returned by IndexFlatIP.

A recall of 100% indicates that all exact Top-5 neighbors were retrieved.

This metric evaluates nearest-neighbor retrieval accuracy, not semantic relevance or generated-answer correctness.

### Search Time

Search time represents the median execution time for a batch of 100 queries after an initial warm-up.

It excludes embedding generation, network communication and LLM inference.

### Speedup

Speedup is calculated as:

Speedup = Flat search time / Approximate search time

A speedup of 5x indicates that the measured batch search completed five times faster than the exact baseline.

### Index Construction Time

Measures the time required to build and populate an index.

For IVF, training and vector insertion are measured separately.

### Index Size

Measures the serialized FAISS index size in MiB.

Serialized index size should not be interpreted as total runtime memory consumption.

---

## 6. Benchmark Results

### Index Construction and Storage

| Index | Build Time | Serialized Index Size |
|---|---:|---:|
| IndexFlatIP | 0.1496 s | 390.63 MiB |
| IndexHNSWFlat | 108.8747 s | 416.58 MiB |
| IndexIVFFlat | 0.6068 s | 391.78 MiB |

### IVF Construction Breakdown

| Operation | Time |
|---|---:|
| Index training | 0.3705 s |
| Vector insertion | 0.2364 s |
| Total build time | 0.6068 s |

Total indexed vectors: 100,000

Total inverted lists: 100

### Exact Search Baseline

| Index | Batch Search Time | Recall@5 |
|---|---:|---:|
| IndexFlatIP | 0.738137 s | 100.00% |

### HNSW Search Results

| efSearch | Batch Search Time | Recall@5 | Speedup |
|---:|---:|---:|---:|
| 64 | 0.051597 s | 38.80% | 14.31x |
| 256 | 0.140174 s | 68.40% | 5.27x |
| 512 | 0.227422 s | 78.20% | 3.25x |

### IVF Search Results

| nprobe | Batch Search Time | Recall@5 | Speedup |
|---:|---:|---:|---:|
| 1 | 0.016946 s | 3.40% | 43.56x |
| 5 | 0.066462 s | 13.60% | 11.11x |
| 10 | 0.134319 s | 24.40% | 5.50x |
| 25 | 0.320201 s | 55.60% | 2.31x |
| 50 | 0.580856 s | 84.20% | 1.27x |
| 100 | 0.727269 s | 100.00% | 1.01x |

---

## 7. Benchmark Execution

The benchmark implementation is available in:

`benchmark_faiss_ivf.py`

Execute the benchmark from the project root:

`python benchmark_faiss_ivf.py`

Benchmark execution screenshot:

![FAISS Flat vs HNSW vs IVF Benchmark](images/FAISSIvfIndexBENCHMARKTest.png)

---

## 8. Key Observations

### 8.1 Faster Retrieval Does Not Necessarily Mean Better Retrieval

IVF with nprobe=1 achieved a speedup of 43.56x compared to exact search.

However, its Recall@5 was only 3.40%.

This demonstrates why evaluating vector-search performance using latency alone can be misleading.

An extremely fast retrieval system may fail to retrieve the nearest neighbors required for downstream processing.

### 8.2 Increasing nprobe Improves Recall

As nprobe increased, IVF searched more inverted lists.

Recall improved from 3.40% at nprobe=1 to 100% at nprobe=100.

However, searching additional clusters increased the computational cost.

This demonstrates the recall-latency trade-off associated with approximate nearest-neighbor search.

### 8.3 Searching All IVF Clusters Removes the Approximation

When nprobe equals nlist, every inverted list is searched.

In this experiment:

- nlist = 100
- nprobe = 100
- Recall@5 = 100%
- Speedup = 1.01x

Because IndexIVFFlat stores uncompressed vectors, searching all inverted lists provides exact nearest-neighbor retrieval when no additional search limits are applied.

However, it removes the primary performance advantage of IVF: pruning the search space.

The measured search performance was almost identical to IndexFlatIP.

### 8.4 HNSW Demonstrated a Better Recall-Latency Balance

Across the tested approximate-search configurations, HNSW generally provided a better recall-latency balance.

For example:

| Configuration | Batch Search Time | Recall@5 |
|---|---:|---:|
| HNSW efSearch=256 | 140.17 ms | 68.40% |
| IVF nprobe=25 | 320.20 ms | 55.60% |

HNSW achieved higher recall while completing the search faster in this comparison.

However, this does not establish HNSW as universally superior. Performance depends on dataset characteristics, index configuration, hardware and workload requirements.

### 8.5 IVF Had Significantly Faster Index Construction

Despite requiring a separate training phase, IVF completed index construction in approximately 0.61 seconds.

HNSW required approximately 108.87 seconds.

In this experiment, IVF index construction was approximately 179 times faster than HNSW.

This is an important consideration for systems where indexes are frequently rebuilt or where knowledge-base contents change regularly.

### 8.6 IVF Introduced Lower Storage Overhead

Compared to IndexFlatIP:

- IndexIVFFlat introduced approximately 0.29% additional serialized storage.
- IndexHNSWFlat introduced approximately 6.64% additional serialized storage.

IVF stores cluster centroids, vector IDs and inverted-list structures.

HNSW stores additional graph connectivity information.

Neither IndexIVFFlat nor IndexHNSWFlat compresses the original vectors.

---

## 9. Architectural Comparison

| Characteristic | Flat | HNSW | IVF Flat |
|---|---|---|---|
| Search strategy | Exhaustive | Graph-based | Cluster-based |
| Separate training required | No | No | Yes |
| Retrieval type | Exact | Approximate | Approximate or exact |
| Search tuning | Not required | efSearch | nprobe |
| Build-time tuning | Minimal | M, efConstruction | nlist, training configuration |
| Additional index structures | Minimal | Graph connections | Centroids and inverted lists |
| Vector compression | No | No | No |
| Index construction | Fast | Computationally expensive | Training followed by insertion |
| Distribution changes | No retraining | May benefit from rebuilding | May require retraining |

---

## 10. Production Considerations

Selecting a vector-search algorithm for a production RAG system requires evaluating more than search speed.

Important considerations include:

- Dataset size and dimensionality
- Embedding distribution
- Retrieval accuracy requirements
- Query latency and throughput requirements
- Available memory
- Index construction time
- Frequency of knowledge-base updates
- Index persistence and recovery
- Infrastructure and operational costs

An index optimized for low query latency may introduce higher construction costs or additional memory requirements.

Similarly, an index optimized for fast construction may require more candidate exploration to achieve the desired recall.

The appropriate algorithm should be selected through workload-specific benchmarking rather than assumptions.

---

## 11. Experiment Limitations

This experiment has the following limitations:

- Synthetic random vectors were used instead of real text embeddings.
- Only one dataset size was evaluated.
- Only one embedding dimension was evaluated.
- IVF was evaluated using a single nlist configuration.
- HNSW was evaluated using fixed M and efConstruction values.
- Search timings represent batch execution rather than individual request latency.
- Index construction timings represent a single benchmark execution.
- Serialized index size does not represent total runtime memory consumption.
- The experiment does not measure semantic relevance, answer correctness or hallucination rates.
- Results may vary across hardware, FAISS versions, thread configurations and embedding distributions.

Real-world embeddings may exhibit different clustering and neighborhood characteristics.

Therefore, these results should be treated as experimental observations rather than production performance guarantees.

---

## 12. Architectural Decision for AI DevOps Study Buddy

The current AI DevOps Study Buddy knowledge base contains approximately 125 indexed vectors.

At this scale, exhaustive search remains computationally inexpensive.

Therefore, the application will continue using IndexFlatIP as its primary retrieval mechanism.

HNSW and IVF implementations are retained as learning and benchmarking experiments to understand how vector-search infrastructure can evolve as the knowledge base grows.

Introducing approximate search into the application at its current scale would add unnecessary complexity without a demonstrated performance benefit.

This decision can be revisited when the knowledge base grows significantly or when retrieval performance becomes a measurable bottleneck.

---

## 13. Key Learnings

This milestone provided practical understanding of:

- Exact versus approximate nearest-neighbor search
- Vector-space partitioning
- K-means clustering and centroid generation
- IVF index training
- Coarse quantizers
- Inverted lists
- Similarity metrics
- HNSW graph construction
- Recall-latency trade-offs
- nprobe and efSearch tuning
- Index construction and storage overhead
- Reproducible benchmarking
- Workload-driven architectural decision-making

The most important learning is that vector-search optimization is a multidimensional engineering problem.

Faster retrieval is not necessarily better retrieval, and a more sophisticated algorithm is not necessarily the right architectural choice.

---

## 14. Next Steps — RAG Evaluation

The project has now explored the infrastructure required to retrieve nearest-neighbor vectors efficiently.

However, retrieving the nearest vectors does not guarantee that the retrieved context is relevant to the user's question.

Similarly, retrieving relevant context does not guarantee that the LLM generates a correct and grounded answer.

The next milestone will focus on RAG evaluation, including:

- Retrieval relevance
- Context quality
- Answer correctness
- Answer faithfulness
- Hallucination detection
- Evaluation datasets
- Retrieval and generation metrics

This represents the transition from evaluating vector-search infrastructure to evaluating the effectiveness of the complete RAG pipeline.

---

## Milestone Information

| Attribute | Details |
|---|---|
| Project | AI DevOps Study Buddy |
| Milestone | FAISS IVF and Vector Search Comparison |
| Branch | feature/faiss-ivf |
| Target release | v0.5-faiss-ivf |
| Benchmark implementation | Completed |
| Benchmark execution | December 19, 2026 |
| Next milestone | RAG Evaluation |