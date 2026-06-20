"""Rerank placeholders."""

from __future__ import annotations

from typing import Any


class PassthroughReranker:
    """Observable no-op reranker for the first retrieval pipeline."""

    reranker_id = "passthrough_reranker"

    def rerank(
        self,
        *,
        query: str,
        hits: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        return [
            {
                **hit,
                "reranker_id": self.reranker_id,
                "rerank_score": hit.get("score"),
            }
            for hit in hits
        ]
