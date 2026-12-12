import math
import re
from collections.abc import Callable
from collections import Counter

import jieba

from backend.models.retrieval import AttractionDocument


def tokenize(text: str) -> list[str]:
    normalized = re.sub(r"[^\w\u4e00-\u9fff]+", " ", text.lower())
    return [token.strip() for token in jieba.lcut(normalized) if token.strip()]


class BM25Retriever:
    def __init__(self, *, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b

    def rank(
        self,
        documents: list[AttractionDocument],
        query: str,
        *,
        limit: int = 10,
        text_getter: Callable[[object], str] | None = None,
    ) -> list[tuple[str, float]]:
        if not documents or not query.strip():
            return []
        corpus = [
            tokenize(text_getter(document) if text_getter else document.index_text())
            for document in documents
        ]
        query_tokens = tokenize(query)
        average_length = sum(map(len, corpus)) / len(corpus)
        document_frequency = Counter(
            token for tokens in corpus for token in set(tokens)
        )
        scores: list[tuple[str, float]] = []
        for document, tokens in zip(documents, corpus, strict=True):
            frequencies = Counter(tokens)
            score = 0.0
            for token in query_tokens:
                frequency = frequencies[token]
                if not frequency:
                    continue
                found_in = document_frequency[token]
                inverse_frequency = math.log(1 + (len(corpus) - found_in + 0.5) / (found_in + 0.5))
                denominator = frequency + self.k1 * (
                    1 - self.b + self.b * len(tokens) / max(average_length, 1)
                )
                score += inverse_frequency * frequency * (self.k1 + 1) / denominator
            if score > 0:
                scores.append((_document_id(document), score))
        return sorted(scores, key=lambda item: (-item[1], item[0]))[:limit]


def _document_id(document) -> str:
    """Support both attraction documents and Markdown RAG chunks."""

    poi_id = getattr(document, "poi_id", None)
    if poi_id:
        return str(poi_id)
    doc_id = getattr(document, "doc_id", None)
    if doc_id:
        return str(doc_id)
    raise AttributeError("检索文档缺少 poi_id 或 doc_id")
