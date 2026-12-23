"""A small, in-memory BM25 index over the same chunks used by FAISS."""

import math
import re
from collections import Counter, defaultdict

# Keep technical terms and negation. Split punctuation, including underscores,
# so a query for "create before destroy" can match create_before_destroy.
STOP_WORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could", "do", "does",
    "for", "from", "how", "i", "in", "is", "it", "me", "my", "of", "on", "or",
    "should", "that", "the", "this", "to", "what", "when", "where", "which", "who",
    "why", "with", "would",
})


def tokenize(text):
    return [word for word in re.findall(r"[^\W_]+", text.casefold()) if word not in STOP_WORDS]


class BM25Index:
    """Build once per corpus. Each posting stores a document ID and term count."""

    def __init__(self, chunks, k1=1.5, b=0.75):
        if not chunks:
            raise ValueError("BM25 requires at least one chunk.")
        if not math.isfinite(k1) or k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("BM25 requires k1 > 0 and 0 <= b <= 1.")

        self.chunks = chunks
        self.k1 = k1
        self.b = b
        self.postings = defaultdict(list)
        self.lengths = []
        for doc_id, chunk in enumerate(chunks):
            tokens = tokenize(chunk["content"])
            self.lengths.append(len(tokens))
            for term, count in Counter(tokens).items():
                self.postings[term].append((doc_id, count))

        self.avg_length = sum(self.lengths) / len(chunks)

    def search(self, query, top_k=3):
        if top_k < 1:
            raise ValueError("top_k must be positive.")

        scores = defaultdict(float)
        matches = defaultdict(list)
        # Each distinct query term contributes once, in a stable order.
        for term in dict.fromkeys(tokenize(query)):
            postings = self.postings.get(term)
            if not postings:
                continue

            df = len(postings)
            idf = math.log1p((len(self.chunks) - df + 0.5) / (df + 0.5))
            for doc_id, tf in postings:
                # A posting guarantees that the average length is nonzero.
                length_ratio = self.lengths[doc_id] / self.avg_length
                penalty = self.k1 * (1 - self.b + self.b * length_ratio)
                scores[doc_id] += idf * tf * (self.k1 + 1) / (tf + penalty)
                matches[doc_id].append(term)

        # Break ties by original metadata order, never pad with zero scores.
        ranked = sorted(scores, key=lambda i: (-scores[i], i))
        return [
            {**self.chunks[i], "score": scores[i], "matched_terms": matches[i]}
            for i in ranked[:top_k]
        ]
