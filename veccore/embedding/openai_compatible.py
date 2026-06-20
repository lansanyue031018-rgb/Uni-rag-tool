"""OpenAI-compatible embedding adapter."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

import httpx


class EmbeddingConfigurationError(RuntimeError):
    """Raised when the remote embedding adapter is not configured."""


@dataclass(frozen=True)
class EmbeddingVector:
    embedding_id: str
    model_id: str
    vector: list[float]

    @property
    def dimension(self) -> int:
        return len(self.vector)


class OpenAICompatibleEmbedder:
    """Minimal client for providers exposing POST /embeddings."""

    module_id = "openai_compatible_embedding"

    def __init__(
        self,
        *,
        api_base: str,
        api_key: str,
        model: str,
        timeout_seconds: float = 30.0,
        client: httpx.Client | None = None,
    ) -> None:
        if not api_base.strip():
            raise EmbeddingConfigurationError("VECCORE_EMBEDDING_API_BASE is required")
        if not api_key.strip():
            raise EmbeddingConfigurationError("VECCORE_EMBEDDING_API_KEY is required")
        if not model.strip():
            raise EmbeddingConfigurationError("VECCORE_EMBEDDING_MODEL is required")
        self.api_base = api_base.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._api_key = api_key
        self._client = client

    def health(self) -> dict[str, object]:
        return {
            "ok": True,
            "adapter": "openai_compatible",
            "api_base": self.api_base,
            "model": self.model,
        }

    def embed(self, texts: Iterable[str]) -> list[EmbeddingVector]:
        inputs = [text for text in texts]
        if not inputs:
            return []

        payload = {"model": self.model, "input": inputs}
        headers = {"Authorization": f"Bearer {self._api_key}"}
        response = self._post_embeddings(payload, headers)
        data = response.get("data")
        if not isinstance(data, list):
            raise RuntimeError("embedding response missing data array")

        vectors: list[EmbeddingVector] = []
        for index, item in enumerate(data):
            if not isinstance(item, dict):
                raise RuntimeError("embedding response item is not an object")
            raw_vector = item.get("embedding")
            if not isinstance(raw_vector, list) or not raw_vector:
                raise RuntimeError("embedding response item missing vector")
            embedding_id = str(item.get("id") or f"{self.model}:{index}")
            vectors.append(
                EmbeddingVector(
                    embedding_id=embedding_id,
                    model_id=self.model,
                    vector=[float(value) for value in raw_vector],
                )
            )
        if len(vectors) != len(inputs):
            raise RuntimeError(
                f"embedding response count mismatch: expected {len(inputs)}, got {len(vectors)}"
            )
        return vectors

    def _post_embeddings(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
    ) -> dict[str, Any]:
        endpoint = f"{self.api_base}/embeddings"
        if self._client is not None:
            response = self._client.post(endpoint, json=payload, headers=headers)
        else:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(endpoint, json=payload, headers=headers)
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict):
            raise RuntimeError("embedding response is not a JSON object")
        return body
