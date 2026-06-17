"""SQLite BLOB vector store with Python cosine search."""

from __future__ import annotations

import json
import math
import re
import sqlite3
import struct
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pack_vector(vector: Iterable[float]) -> bytes:
    values = [float(value) for value in vector]
    return struct.pack(f"<{len(values)}f", *values)


def _unpack_vector(blob: bytes, dimension: int) -> list[float]:
    if dimension <= 0:
        return []
    return list(struct.unpack(f"<{dimension}f", blob))


def _cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(left * right for left, right in zip(a, b))
    left_norm = math.sqrt(sum(value * value for value in a))
    right_norm = math.sqrt(sum(value * value for value in b))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot / (left_norm * right_norm)


def _tokens(text: str) -> list[str]:
    return [token.lower() for token in re.findall(r"[\w\u4e00-\u9fff]+", text)]


class SQLiteBlobVectorStore:
    """Stores chunks and embeddings in SQLite without sqlite extensions."""

    vector_store_id = "sqlite_blob"

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self.initialize()

    def close(self) -> None:
        self._conn.close()

    def initialize(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS raw_messages (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS chunks (
                id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                content TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                metadata_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS embeddings (
                id TEXT PRIMARY KEY,
                chunk_id TEXT NOT NULL,
                model_id TEXT NOT NULL,
                dimension INTEGER NOT NULL,
                vector BLOB NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(chunk_id, model_id)
            );
            CREATE TABLE IF NOT EXISTS retrieval_logs (
                id TEXT PRIMARY KEY,
                query TEXT NOT NULL,
                mode TEXT NOT NULL,
                top_k INTEGER NOT NULL,
                reranker_id TEXT NOT NULL,
                fallback_reason TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        self._conn.commit()

    def health(self) -> dict[str, object]:
        chunk_count = self._conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        embedding_count = self._conn.execute("SELECT COUNT(*) FROM embeddings").fetchone()[0]
        return {
            "ok": True,
            "vector_store_id": self.vector_store_id,
            "db_path": self.db_path,
            "chunks": chunk_count,
            "embeddings": embedding_count,
        }

    def add_raw_message(
        self,
        *,
        content: str,
        source: str = "demo",
        role: str = "user",
    ) -> str:
        message_id = f"raw_{uuid.uuid4().hex}"
        self._conn.execute(
            """
            INSERT INTO raw_messages (id, source, role, content, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (message_id, source, role, content, utc_now()),
        )
        self._conn.commit()
        return message_id

    def add_document_with_chunk(
        self,
        *,
        content: str,
        source: str = "demo",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, str]:
        document_id = f"doc_{uuid.uuid4().hex}"
        chunk_id = f"chunk_{uuid.uuid4().hex}"
        now = utc_now()
        self._conn.execute(
            """
            INSERT INTO documents (id, source, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (document_id, source, content, now),
        )
        self._conn.execute(
            """
            INSERT INTO chunks (id, document_id, content, chunk_index, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                chunk_id,
                document_id,
                content,
                0,
                json.dumps(metadata or {}, ensure_ascii=True, sort_keys=True),
                now,
            ),
        )
        self._conn.commit()
        return {"document_id": document_id, "chunk_id": chunk_id}

    def upsert_embedding(
        self,
        *,
        chunk_id: str,
        embedding_id: str,
        model_id: str,
        vector: list[float],
    ) -> dict[str, object]:
        dimension = len(vector)
        self._conn.execute(
            """
            INSERT INTO embeddings (id, chunk_id, model_id, dimension, vector, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(chunk_id, model_id) DO UPDATE SET
                id = excluded.id,
                dimension = excluded.dimension,
                vector = excluded.vector,
                created_at = excluded.created_at
            """,
            (
                embedding_id,
                chunk_id,
                model_id,
                dimension,
                _pack_vector(vector),
                utc_now(),
            ),
        )
        self._conn.commit()
        return {
            "chunk_id": chunk_id,
            "embedding_id": embedding_id,
            "dimension": dimension,
            "model_id": model_id,
            "vector_store_id": self.vector_store_id,
        }

    def vector_search(
        self,
        *,
        query_vector: list[float],
        model_id: str,
        top_k: int,
    ) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT
                chunks.id AS chunk_id,
                chunks.content AS content,
                chunks.document_id AS document_id,
                embeddings.id AS embedding_id,
                embeddings.model_id AS model_id,
                embeddings.dimension AS dimension,
                embeddings.vector AS vector
            FROM embeddings
            JOIN chunks ON chunks.id = embeddings.chunk_id
            WHERE embeddings.model_id = ?
            """,
            (model_id,),
        ).fetchall()
        hits: list[dict[str, Any]] = []
        for row in rows:
            vector = _unpack_vector(row["vector"], int(row["dimension"]))
            score = _cosine(query_vector, vector)
            hits.append(self._row_hit(row, score, "semantic"))
        return sorted(hits, key=lambda hit: hit["score"], reverse=True)[:top_k]

    def keyword_search(self, *, query: str, top_k: int) -> list[dict[str, Any]]:
        query_tokens = _tokens(query)
        rows = self._conn.execute(
            """
            SELECT
                chunks.id AS chunk_id,
                chunks.content AS content,
                chunks.document_id AS document_id
            FROM chunks
            """
        ).fetchall()
        hits: list[dict[str, Any]] = []
        for row in rows:
            content = str(row["content"])
            content_lower = content.lower()
            content_tokens = _tokens(content)
            score = 0.0
            if query.strip().lower() in content_lower:
                score += 2.0
            score += sum(content_tokens.count(token) for token in query_tokens)
            if score > 0.0:
                hits.append(
                    {
                        "chunk_id": row["chunk_id"],
                        "document_id": row["document_id"],
                        "content": content,
                        "score": score,
                        "retrieval_mode": "keyword_fallback",
                        "embedding_id": None,
                        "dimension": None,
                        "model_id": None,
                    }
                )
        return sorted(hits, key=lambda hit: hit["score"], reverse=True)[:top_k]

    def log_retrieval(
        self,
        *,
        query: str,
        mode: str,
        top_k: int,
        reranker_id: str,
        fallback_reason: str | None,
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO retrieval_logs
                (id, query, mode, top_k, reranker_id, fallback_reason, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"retrieval_{uuid.uuid4().hex}",
                query,
                mode,
                top_k,
                reranker_id,
                fallback_reason,
                utc_now(),
            ),
        )
        self._conn.commit()

    def _row_hit(
        self,
        row: sqlite3.Row,
        score: float,
        retrieval_mode: str,
    ) -> dict[str, Any]:
        return {
            "chunk_id": row["chunk_id"],
            "document_id": row["document_id"],
            "content": row["content"],
            "score": score,
            "retrieval_mode": retrieval_mode,
            "embedding_id": row["embedding_id"],
            "dimension": row["dimension"],
            "model_id": row["model_id"],
        }
