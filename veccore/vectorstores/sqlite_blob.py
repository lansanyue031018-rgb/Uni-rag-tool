"""SQLite BLOB vector store with Python cosine search."""

from __future__ import annotations

import json
import hashlib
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


def content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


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

    vector_store_id = "sqlite_blob_vectorstore"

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
        self._apply_migrations()
        self._migrate_columns()
        self._create_indexes()
        self._conn.commit()

    def _apply_migrations(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL
            )
            """
        )
        migrations_dir = Path(__file__).resolve().parents[2] / "database" / "migrations"
        if not migrations_dir.exists():
            return
        applied = {
            str(row["version"])
            for row in self._conn.execute(
                "SELECT version FROM schema_migrations"
            ).fetchall()
        }
        for migration_path in sorted(migrations_dir.glob("*.sql")):
            version = migration_path.stem
            if version in applied:
                continue
            self._conn.executescript(migration_path.read_text(encoding="utf-8"))
            self._conn.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (version, utc_now()),
            )
        self._conn.commit()

    def _migrate_columns(self) -> None:
        raw_columns = self._column_names("raw_messages")
        if "content_hash" not in raw_columns:
            self._conn.execute("ALTER TABLE raw_messages ADD COLUMN content_hash TEXT")
        if "metadata_json" not in raw_columns:
            self._conn.execute(
                "ALTER TABLE raw_messages ADD COLUMN metadata_json TEXT NOT NULL DEFAULT '{}'"
            )
        if "updated_at" not in raw_columns:
            self._conn.execute("ALTER TABLE raw_messages ADD COLUMN updated_at TEXT")
        if "raw_md_path" not in raw_columns:
            self._conn.execute("ALTER TABLE raw_messages ADD COLUMN raw_md_path TEXT")

        document_columns = self._column_names("documents")
        if "raw_message_id" not in document_columns:
            self._conn.execute("ALTER TABLE documents ADD COLUMN raw_message_id TEXT")
        if "doc_type" not in document_columns:
            self._conn.execute(
                "ALTER TABLE documents ADD COLUMN doc_type TEXT NOT NULL DEFAULT 'demo'"
            )
        if "title" not in document_columns:
            self._conn.execute("ALTER TABLE documents ADD COLUMN title TEXT")
        if "source_uri" not in document_columns:
            self._conn.execute("ALTER TABLE documents ADD COLUMN source_uri TEXT")
        if "md_path" not in document_columns:
            self._conn.execute("ALTER TABLE documents ADD COLUMN md_path TEXT")
        if "metadata_json" not in document_columns:
            self._conn.execute(
                "ALTER TABLE documents ADD COLUMN metadata_json TEXT NOT NULL DEFAULT '{}'"
            )
        if "content_hash" not in document_columns:
            self._conn.execute("ALTER TABLE documents ADD COLUMN content_hash TEXT")
        if "updated_at" not in document_columns:
            self._conn.execute("ALTER TABLE documents ADD COLUMN updated_at TEXT")
        if "deleted_at" not in document_columns:
            self._conn.execute("ALTER TABLE documents ADD COLUMN deleted_at TEXT")

        chunk_columns = self._column_names("chunks")
        if "raw_message_id" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN raw_message_id TEXT")
        if "char_count" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN char_count INTEGER")
        if "status" not in chunk_columns:
            self._conn.execute(
                "ALTER TABLE chunks ADD COLUMN status TEXT NOT NULL DEFAULT 'embedded'"
            )
        if "updated_at" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN updated_at TEXT")
        if "edited_at" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN edited_at TEXT")
        if "deleted_at" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN deleted_at TEXT")
        if "content_hash" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN content_hash TEXT")
        if "chunker_id" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN chunker_id TEXT")
        if "chunk_size" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN chunk_size INTEGER")
        if "chunk_overlap" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN chunk_overlap INTEGER")
        if "start_char" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN start_char INTEGER")
        if "end_char" not in chunk_columns:
            self._conn.execute("ALTER TABLE chunks ADD COLUMN end_char INTEGER")

        embedding_columns = self._column_names("embeddings")
        if "status" not in embedding_columns:
            self._conn.execute(
                "ALTER TABLE embeddings ADD COLUMN status TEXT NOT NULL DEFAULT 'embedded'"
            )
        if "updated_at" not in embedding_columns:
            self._conn.execute("ALTER TABLE embeddings ADD COLUMN updated_at TEXT")
        if "error_message" not in embedding_columns:
            self._conn.execute("ALTER TABLE embeddings ADD COLUMN error_message TEXT")

        retrieval_columns = self._column_names("retrieval_logs")
        if "caller" not in retrieval_columns:
            self._conn.execute(
                "ALTER TABLE retrieval_logs ADD COLUMN caller TEXT NOT NULL DEFAULT 'mcp_agent'"
            )
        if "retriever_id" not in retrieval_columns:
            self._conn.execute("ALTER TABLE retrieval_logs ADD COLUMN retriever_id TEXT")
        if "debug_json" not in retrieval_columns:
            self._conn.execute(
                "ALTER TABLE retrieval_logs ADD COLUMN debug_json TEXT NOT NULL DEFAULT '{}'"
            )
        self._conn.execute(
            "UPDATE retrieval_logs SET retriever_id = mode WHERE retriever_id IS NULL"
        )

        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                target_type TEXT NOT NULL,
                target_id TEXT,
                surface TEXT NOT NULL,
                status TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            )
            """
        )

        raw_rows = self._conn.execute(
            "SELECT id, content, created_at FROM raw_messages WHERE updated_at IS NULL OR content_hash IS NULL"
        ).fetchall()
        for row in raw_rows:
            self._conn.execute(
                """
                UPDATE raw_messages
                SET updated_at = COALESCE(updated_at, ?),
                    content_hash = COALESCE(content_hash, ?)
                WHERE id = ?
                """,
                (row["created_at"], content_hash(str(row["content"])), row["id"]),
            )
        document_rows = self._conn.execute(
            "SELECT id, content, created_at FROM documents WHERE updated_at IS NULL OR content_hash IS NULL"
        ).fetchall()
        for row in document_rows:
            self._conn.execute(
                """
                UPDATE documents
                SET updated_at = COALESCE(updated_at, ?),
                    content_hash = COALESCE(content_hash, ?)
                WHERE id = ?
                """,
                (row["created_at"], content_hash(str(row["content"])), row["id"]),
            )
        rows = self._conn.execute(
            """
            SELECT id, content, created_at, metadata_json
            FROM chunks
            WHERE updated_at IS NULL
                OR content_hash IS NULL
                OR char_count IS NULL
                OR chunker_id IS NULL
                OR start_char IS NULL
                OR end_char IS NULL
            """
        ).fetchall()
        for row in rows:
            metadata = self._metadata(row["metadata_json"])
            chunker_id = str(metadata.get("chunker_id") or "simple_message_chunker")
            self._conn.execute(
                """
                UPDATE chunks
                SET updated_at = COALESCE(updated_at, ?),
                    content_hash = COALESCE(content_hash, ?),
                    char_count = COALESCE(char_count, ?),
                    chunker_id = COALESCE(chunker_id, ?),
                    start_char = COALESCE(start_char, 0),
                    end_char = COALESCE(end_char, ?)
                WHERE id = ?
                """,
                (
                    row["created_at"],
                    content_hash(str(row["content"])),
                    len(str(row["content"])),
                    chunker_id,
                    len(str(row["content"])),
                    row["id"],
                ),
            )
        self._conn.execute(
            "UPDATE embeddings SET updated_at = created_at WHERE updated_at IS NULL"
        )

    def _create_indexes(self) -> None:
        self._conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_raw_messages_source_hash
                ON raw_messages(source, content_hash);
            CREATE INDEX IF NOT EXISTS idx_documents_raw_message_id
                ON documents(raw_message_id);
            CREATE INDEX IF NOT EXISTS idx_documents_source_hash
                ON documents(source, content_hash);
            CREATE INDEX IF NOT EXISTS idx_chunks_raw_message_id
                ON chunks(raw_message_id);
            CREATE INDEX IF NOT EXISTS idx_chunks_content_hash
                ON chunks(content_hash);
            CREATE INDEX IF NOT EXISTS idx_retrieval_logs_created_at
                ON retrieval_logs(created_at);
            CREATE INDEX IF NOT EXISTS idx_eval_queries_created_at
                ON eval_queries(created_at);
            CREATE INDEX IF NOT EXISTS idx_eval_runs_created_at
                ON eval_runs(created_at);
            CREATE INDEX IF NOT EXISTS idx_embedding_jobs_created_at
                ON embedding_jobs(created_at);
            CREATE INDEX IF NOT EXISTS idx_embedding_jobs_status
                ON embedding_jobs(status);
            CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at
                ON audit_logs(created_at);
            CREATE INDEX IF NOT EXISTS idx_audit_logs_action
                ON audit_logs(action);
            """
        )

    def _column_names(self, table: str) -> set[str]:
        return {
            str(row["name"])
            for row in self._conn.execute(f"PRAGMA table_info({table})").fetchall()
        }

    def health(self) -> dict[str, object]:
        chunk_count = self._conn.execute(
            "SELECT COUNT(*) FROM chunks WHERE deleted_at IS NULL"
        ).fetchone()[0]
        embedding_count = self._conn.execute(
            "SELECT COUNT(*) FROM embeddings WHERE status = 'embedded'"
        ).fetchone()[0]
        return {
            "ok": True,
            "vector_store_id": self.vector_store_id,
            "db_path": self.db_path,
            "chunks": chunk_count,
            "embeddings": embedding_count,
        }

    def pending_reembedding_count(self, *, current_model_id: str | None) -> int:
        params: list[Any] = []
        model_clause = ""
        if current_model_id:
            model_clause = """
                OR NOT EXISTS (
                    SELECT 1
                    FROM embeddings AS current_embeddings
                    WHERE current_embeddings.chunk_id = chunks.id
                        AND current_embeddings.model_id = ?
                        AND current_embeddings.status = 'embedded'
                )
            """
            params.append(current_model_id)
        row = self._conn.execute(
            f"""
            SELECT COUNT(*) AS count
            FROM chunks
            WHERE chunks.deleted_at IS NULL
                AND (
                    chunks.status = 'needs_embedding'
                    OR EXISTS (
                        SELECT 1
                        FROM embeddings
                        WHERE embeddings.chunk_id = chunks.id
                            AND embeddings.status = 'stale'
                    )
                    {model_clause}
                )
            """,
            params,
        ).fetchone()
        return int(row["count"] if row is not None else 0)

    def embedding_index_summary(
        self,
        *,
        current_model_id: str | None,
    ) -> dict[str, object]:
        rows = self._conn.execute(
            """
            SELECT model_id, dimension, status, COUNT(*) AS count
            FROM embeddings
            WHERE status IN ('embedded', 'stale')
            GROUP BY model_id, dimension, status
            ORDER BY model_id, dimension, status
            """
        ).fetchall()
        models: list[dict[str, object]] = [
            {
                "model_id": row["model_id"],
                "dimension": int(row["dimension"]),
                "status": row["status"],
                "count": int(row["count"]),
            }
            for row in rows
        ]
        total = sum(int(model["count"]) for model in models)
        current_dimensions = sorted(
            {
                int(model["dimension"])
                for model in models
                if current_model_id and model["model_id"] == current_model_id
            }
        )
        if total == 0:
            status = "uninitialized"
            requires_reembedding = False
            message = "no embeddings have been written yet"
        elif not current_model_id:
            status = "unconfigured"
            requires_reembedding = False
            message = "embedding model is not configured"
        elif not current_dimensions:
            status = "model_mismatch"
            requires_reembedding = True
            message = "current embedding model has no vectors in this index"
        elif len(current_dimensions) > 1:
            status = "mixed_dimensions"
            requires_reembedding = True
            message = "current embedding model has multiple vector dimensions"
        else:
            status = "compatible"
            requires_reembedding = False
            message = "current embedding model matches the vector index"

        return {
            "status": status,
            "requires_reembedding": requires_reembedding,
            "message": message,
            "current_model_id": current_model_id,
            "current_model_dimensions": current_dimensions,
            "models": models,
        }

    def add_raw_message(
        self,
        *,
        content: str,
        source: str = "demo",
        role: str = "user",
        metadata: dict[str, Any] | None = None,
        created_at: str | None = None,
        message_id: str | None = None,
        raw_md_path: str | None = None,
    ) -> str:
        message_id = message_id or f"raw_{uuid.uuid4().hex}"
        now = created_at or utc_now()
        self._conn.execute(
            """
            INSERT INTO raw_messages (
                id, source, role, content, created_at, updated_at,
                content_hash, metadata_json, raw_md_path
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                message_id,
                source,
                role,
                content,
                now,
                now,
                content_hash(content),
                json.dumps(metadata or {}, ensure_ascii=True, sort_keys=True),
                raw_md_path,
            ),
        )
        self._conn.commit()
        return message_id

    def add_document_with_chunk(
        self,
        *,
        content: str,
        source: str = "demo",
        metadata: dict[str, Any] | None = None,
        status: str = "needs_embedding",
        raw_message_id: str | None = None,
        created_at: str | None = None,
        md_path: str | None = None,
    ) -> dict[str, str]:
        result = self.add_document_with_chunks(
            content=content,
            chunks=[
                {
                    "content": content,
                    "chunk_index": 0,
                    "start_char": 0,
                    "end_char": len(content),
                    "metadata": {"chunker_id": "simple_message_chunker"},
                }
            ],
            source=source,
            metadata=metadata,
            status=status,
            raw_message_id=raw_message_id,
            created_at=created_at,
            md_path=md_path,
            chunker_id="simple_message_chunker",
            chunk_size=len(content),
            chunk_overlap=0,
        )
        return {
            "document_id": result["document_id"],
            "chunk_id": result["chunk_ids"][0],
        }

    def add_document_with_chunks(
        self,
        *,
        content: str,
        chunks: list[dict[str, Any]],
        source: str = "demo",
        metadata: dict[str, Any] | None = None,
        status: str = "needs_embedding",
        raw_message_id: str | None = None,
        created_at: str | None = None,
        md_path: str | None = None,
        chunker_id: str = "fixed_length_chunker",
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ) -> dict[str, Any]:
        if not chunks:
            raise ValueError("chunks must contain at least one item")
        document_id = f"doc_{uuid.uuid4().hex}"
        now = created_at or utc_now()
        document_metadata = {
            **(metadata or {}),
            "chunker_id": chunker_id,
            "chunk_size": chunk_size,
            "chunk_overlap": chunk_overlap,
            "chunk_count": len(chunks),
        }
        metadata_json = json.dumps(
            document_metadata,
            ensure_ascii=True,
            sort_keys=True,
        )
        digest = content_hash(content)
        self._conn.execute(
            """
            INSERT INTO documents (
                id, source, content, created_at, updated_at, raw_message_id,
                doc_type, md_path, metadata_json, content_hash
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                source,
                content,
                now,
                now,
                raw_message_id,
                "raw_message" if raw_message_id else "demo",
                md_path,
                metadata_json,
                digest,
            ),
        )
        chunk_ids: list[str] = []
        chunk_rows: list[dict[str, Any]] = []
        for item in chunks:
            chunk_content = str(item["content"])
            chunk_id = f"chunk_{uuid.uuid4().hex}"
            chunk_metadata = {
                **document_metadata,
                **(
                    item.get("metadata")
                    if isinstance(item.get("metadata"), dict)
                    else {}
                ),
                "document_id": document_id,
            }
            chunk_metadata_json = json.dumps(
                chunk_metadata,
                ensure_ascii=True,
                sort_keys=True,
            )
            self._conn.execute(
                """
                INSERT INTO chunks (
                    id, document_id, content, chunk_index, metadata_json,
                    created_at, updated_at, raw_message_id, content_hash,
                    char_count, status, chunker_id, chunk_size, chunk_overlap,
                    start_char, end_char
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    chunk_id,
                    document_id,
                    chunk_content,
                    int(item.get("chunk_index") or 0),
                    chunk_metadata_json,
                    now,
                    now,
                    raw_message_id,
                    content_hash(chunk_content),
                    len(chunk_content),
                    status,
                    chunker_id,
                    chunk_size,
                    chunk_overlap,
                    int(item.get("start_char") or 0),
                    int(item.get("end_char") or len(chunk_content)),
                ),
            )
            chunk_ids.append(chunk_id)
            chunk_rows.append(
                {
                    "chunk_id": chunk_id,
                    "document_id": document_id,
                    "content": chunk_content,
                    "chunk_index": int(item.get("chunk_index") or 0),
                }
            )
        self._conn.commit()
        return {
            "document_id": document_id,
            "chunk_ids": chunk_ids,
            "chunks": chunk_rows,
        }

    def find_active_document_by_content_hash(
        self,
        *,
        source: str,
        content_hash_value: str,
    ) -> dict[str, Any] | None:
        row = self._conn.execute(
            """
            SELECT id, raw_message_id, content_hash
            FROM documents
            WHERE source = ?
                AND content_hash = ?
                AND deleted_at IS NULL
            ORDER BY created_at ASC
            LIMIT 1
            """,
            (source, content_hash_value),
        ).fetchone()
        if row is None:
            return None
        chunks = self._conn.execute(
            """
            SELECT id AS chunk_id, chunk_index, status
            FROM chunks
            WHERE document_id = ? AND deleted_at IS NULL
            ORDER BY chunk_index ASC
            """,
            (row["id"],),
        ).fetchall()
        return {
            "document_id": row["id"],
            "raw_message_id": row["raw_message_id"],
            "content_hash": row["content_hash"],
            "chunk_ids": [chunk["chunk_id"] for chunk in chunks],
            "chunks": [dict(chunk) for chunk in chunks],
        }

    def find_active_chunk_by_content_hash(
        self,
        *,
        source: str,
        content_hash_value: str,
    ) -> dict[str, Any] | None:
        row = self._conn.execute(
            """
            SELECT
                chunks.id AS chunk_id,
                chunks.document_id AS document_id,
                chunks.raw_message_id AS raw_message_id,
                chunks.content_hash AS content_hash,
                chunks.status AS status
            FROM chunks
            JOIN documents ON documents.id = chunks.document_id
            WHERE documents.source = ?
                AND chunks.content_hash = ?
                AND chunks.deleted_at IS NULL
                AND documents.deleted_at IS NULL
            ORDER BY chunks.created_at ASC
            LIMIT 1
            """,
            (source, content_hash_value),
        ).fetchone()
        return dict(row) if row is not None else None

    def upsert_embedding(
        self,
        *,
        chunk_id: str,
        embedding_id: str,
        model_id: str,
        vector: list[float],
    ) -> dict[str, object]:
        dimension = len(vector)
        stored_embedding_id = self._unique_embedding_id(
            embedding_id=embedding_id,
            chunk_id=chunk_id,
            model_id=model_id,
        )
        self._conn.execute(
            """
            INSERT INTO embeddings (
                id, chunk_id, model_id, dimension, vector,
                created_at, updated_at, status, error_message
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL)
            ON CONFLICT(chunk_id, model_id) DO UPDATE SET
                id = excluded.id,
                dimension = excluded.dimension,
                vector = excluded.vector,
                created_at = excluded.created_at,
                updated_at = excluded.updated_at,
                status = excluded.status,
                error_message = NULL
            """,
            (
                stored_embedding_id,
                chunk_id,
                model_id,
                dimension,
                _pack_vector(vector),
                utc_now(),
                utc_now(),
                "embedded",
            ),
        )
        self._conn.execute(
            """
            UPDATE chunks
            SET status = 'embedded', updated_at = ?
            WHERE id = ? AND deleted_at IS NULL
            """,
            (utc_now(), chunk_id),
        )
        self._conn.commit()
        return {
            "chunk_id": chunk_id,
            "embedding_id": stored_embedding_id,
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
                AND embeddings.status = 'embedded'
                AND chunks.deleted_at IS NULL
            """,
            (model_id,),
        ).fetchall()
        hits: list[dict[str, Any]] = []
        for row in rows:
            vector = _unpack_vector(row["vector"], int(row["dimension"]))
            score = _cosine(query_vector, vector)
            hits.append(self._row_hit(row, score, "semantic"))
        return sorted(hits, key=lambda hit: hit["score"], reverse=True)[:top_k]

    def hybrid_search(
        self,
        *,
        semantic_hits: list[dict[str, Any]],
        query: str,
        top_k: int,
        alpha: float = 0.65,
        beta: float = 0.30,
    ) -> list[dict[str, Any]]:
        keyword_hits = self.keyword_search(query=query, top_k=max(top_k, 20))
        semantic_by_id = {str(hit["chunk_id"]): hit for hit in semantic_hits}
        keyword_by_id = {str(hit["chunk_id"]): hit for hit in keyword_hits}
        max_keyword = max(
            (float(hit["score"]) for hit in keyword_hits),
            default=0.0,
        )
        chunk_ids = set(semantic_by_id) | set(keyword_by_id)
        hits: list[dict[str, Any]] = []
        for chunk_id in chunk_ids:
            semantic_hit = semantic_by_id.get(chunk_id)
            keyword_hit = keyword_by_id.get(chunk_id)
            base_hit = semantic_hit or keyword_hit
            if base_hit is None:
                continue
            semantic_score = float(semantic_hit["score"]) if semantic_hit else 0.0
            raw_keyword_score = float(keyword_hit["score"]) if keyword_hit else 0.0
            keyword_score = raw_keyword_score / max_keyword if max_keyword else 0.0
            score = (alpha * semantic_score) + (beta * keyword_score)
            hits.append(
                {
                    **base_hit,
                    "score": score,
                    "semantic_score": semantic_score,
                    "keyword_score": keyword_score,
                    "keyword_raw_score": raw_keyword_score,
                    "retrieval_mode": "hybrid",
                    "embedding_id": (
                        semantic_hit.get("embedding_id") if semantic_hit else None
                    ),
                    "dimension": semantic_hit.get("dimension") if semantic_hit else None,
                    "model_id": semantic_hit.get("model_id") if semantic_hit else None,
                }
            )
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
            WHERE deleted_at IS NULL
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
                        "semantic_score": 0.0,
                        "keyword_score": score,
                        "keyword_raw_score": score,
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
        retriever_id: str,
        top_k: int,
        reranker_id: str,
        fallback_reason: str | None,
        caller: str,
        debug: dict[str, Any] | None = None,
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO retrieval_logs
                (
                    id, query, mode, retriever_id, top_k, reranker_id,
                    fallback_reason, caller, debug_json, created_at
                )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"retrieval_{uuid.uuid4().hex}",
                query,
                mode,
                retriever_id,
                top_k,
                reranker_id,
                fallback_reason,
                caller,
                json.dumps(debug or {}, ensure_ascii=True, sort_keys=True),
                utc_now(),
            ),
        )
        self._conn.commit()

    def list_retrieval_logs(self, *, limit: int = 50) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 200))
        rows = self._conn.execute(
            """
            SELECT
                id, query, mode, retriever_id, top_k, reranker_id,
                fallback_reason, caller, debug_json, created_at
            FROM retrieval_logs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (bounded_limit,),
        ).fetchall()
        return [
            {
                "retrieval_id": row["id"],
                "query": row["query"],
                "mode": row["mode"],
                "retriever_id": row["retriever_id"] or row["mode"],
                "top_k": int(row["top_k"]),
                "reranker_id": row["reranker_id"],
                "fallback_reason": row["fallback_reason"],
                "caller": row["caller"],
                "debug": self._metadata(row["debug_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def create_eval_query(
        self,
        *,
        query: str,
        expected_chunk_ids: list[str],
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        eval_query_id = f"eval_query_{uuid.uuid4().hex}"
        now = utc_now()
        self._conn.execute(
            """
            INSERT INTO eval_queries (
                id, query, expected_chunk_ids_json, tags_json, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                eval_query_id,
                query,
                json.dumps(expected_chunk_ids, ensure_ascii=True),
                json.dumps(tags or [], ensure_ascii=True),
                now,
                now,
            ),
        )
        self._conn.commit()
        eval_query = self.get_eval_query(eval_query_id)
        if eval_query is None:
            raise RuntimeError(f"eval query was not created: {eval_query_id}")
        return eval_query

    def get_eval_query(self, eval_query_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            """
            SELECT id, query, expected_chunk_ids_json, tags_json, created_at, updated_at
            FROM eval_queries
            WHERE id = ?
            """,
            (eval_query_id,),
        ).fetchone()
        return self._eval_query_row(row) if row is not None else None

    def list_eval_queries(self, *, limit: int = 50) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 200))
        rows = self._conn.execute(
            """
            SELECT id, query, expected_chunk_ids_json, tags_json, created_at, updated_at
            FROM eval_queries
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (bounded_limit,),
        ).fetchall()
        return [self._eval_query_row(row) for row in rows]

    def create_eval_run(
        self,
        *,
        eval_query_id: str,
        top_k: int,
        retrieved_chunk_ids: list[str],
        recall_at_k: float,
        mrr: float,
        ndcg: float,
        vector_store: str,
        embedding_model: str | None,
        retriever: str,
    ) -> dict[str, Any]:
        run_id = f"eval_run_{uuid.uuid4().hex}"
        now = utc_now()
        self._conn.execute(
            """
            INSERT INTO eval_runs (
                id, eval_query_id, top_k, retrieved_chunk_ids_json,
                recall_at_k, mrr, ndcg, vector_store, embedding_model,
                retriever, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                eval_query_id,
                int(top_k),
                json.dumps(retrieved_chunk_ids, ensure_ascii=True),
                recall_at_k,
                mrr,
                ndcg,
                vector_store,
                embedding_model,
                retriever,
                now,
            ),
        )
        self._conn.commit()
        run = self.get_eval_run(run_id)
        if run is None:
            raise RuntimeError(f"eval run was not created: {run_id}")
        return run

    def get_eval_run(self, run_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            """
            SELECT
                id, eval_query_id, top_k, retrieved_chunk_ids_json,
                recall_at_k, mrr, ndcg, vector_store, embedding_model,
                retriever, created_at
            FROM eval_runs
            WHERE id = ?
            """,
            (run_id,),
        ).fetchone()
        return self._eval_run_row(row) if row is not None else None

    def list_eval_runs(self, *, limit: int = 50) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 200))
        rows = self._conn.execute(
            """
            SELECT
                id, eval_query_id, top_k, retrieved_chunk_ids_json,
                recall_at_k, mrr, ndcg, vector_store, embedding_model,
                retriever, created_at
            FROM eval_runs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (bounded_limit,),
        ).fetchall()
        return [self._eval_run_row(row) for row in rows]

    def select_chunks_for_reembedding(
        self,
        *,
        scope: str,
        current_model_id: str | None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        if scope not in {"model_mismatch", "stale", "all"}:
            raise ValueError("scope must be one of: model_mismatch, stale, all")
        if scope == "model_mismatch" and not current_model_id:
            return []

        params: list[Any] = []
        where = "chunks.deleted_at IS NULL"
        if scope == "stale":
            where += """
                AND (
                    chunks.status = 'needs_embedding'
                    OR EXISTS (
                        SELECT 1
                        FROM embeddings
                        WHERE embeddings.chunk_id = chunks.id
                            AND embeddings.status = 'stale'
                    )
                )
            """
        elif scope == "model_mismatch":
            where += """
                AND NOT EXISTS (
                    SELECT 1
                    FROM embeddings
                    WHERE embeddings.chunk_id = chunks.id
                        AND embeddings.model_id = ?
                        AND embeddings.status = 'embedded'
                )
            """
            params.append(current_model_id)

        limit_clause = ""
        if limit is not None:
            bounded_limit = max(1, min(int(limit), 500))
            limit_clause = "LIMIT ?"
            params.append(bounded_limit)

        rows = self._conn.execute(
            f"""
            SELECT
                chunks.id AS chunk_id,
                chunks.document_id AS document_id,
                chunks.content AS content,
                chunks.status AS status
            FROM chunks
            WHERE {where}
            ORDER BY chunks.updated_at ASC, chunks.created_at ASC
            {limit_clause}
            """,
            params,
        ).fetchall()
        return [dict(row) for row in rows]

    def create_embedding_job(
        self,
        *,
        scope: str,
        target_model_id: str | None,
        total_chunks: int,
    ) -> dict[str, Any]:
        job_id = f"embedding_job_{uuid.uuid4().hex}"
        now = utc_now()
        self._conn.execute(
            """
            INSERT INTO embedding_jobs (
                id, scope, status, target_model_id, total_chunks,
                processed_chunks, succeeded_chunks, failed_chunks,
                error_message, created_at, started_at, updated_at, finished_at
            )
            VALUES (?, ?, ?, ?, ?, 0, 0, 0, NULL, ?, NULL, ?, NULL)
            """,
            (job_id, scope, "pending", target_model_id, int(total_chunks), now, now),
        )
        self._conn.commit()
        job = self.get_embedding_job(job_id)
        if job is None:
            raise RuntimeError(f"embedding job was not created: {job_id}")
        return job

    def start_embedding_job(self, job_id: str) -> dict[str, Any] | None:
        now = utc_now()
        self._conn.execute(
            """
            UPDATE embedding_jobs
            SET status = 'running',
                started_at = COALESCE(started_at, ?),
                updated_at = ?
            WHERE id = ?
            """,
            (now, now, job_id),
        )
        self._conn.commit()
        return self.get_embedding_job(job_id)

    def record_embedding_job_progress(
        self,
        *,
        job_id: str,
        succeeded: bool,
        error_message: str | None = None,
    ) -> dict[str, Any] | None:
        now = utc_now()
        self._conn.execute(
            """
            UPDATE embedding_jobs
            SET processed_chunks = processed_chunks + 1,
                succeeded_chunks = succeeded_chunks + ?,
                failed_chunks = failed_chunks + ?,
                error_message = COALESCE(?, error_message),
                updated_at = ?
            WHERE id = ?
            """,
            (1 if succeeded else 0, 0 if succeeded else 1, error_message, now, job_id),
        )
        self._conn.commit()
        return self.get_embedding_job(job_id)

    def finish_embedding_job(
        self,
        *,
        job_id: str,
        status: str,
        error_message: str | None = None,
    ) -> dict[str, Any] | None:
        now = utc_now()
        self._conn.execute(
            """
            UPDATE embedding_jobs
            SET status = ?,
                error_message = COALESCE(?, error_message),
                updated_at = ?,
                finished_at = ?
            WHERE id = ?
            """,
            (status, error_message, now, now, job_id),
        )
        self._conn.commit()
        return self.get_embedding_job(job_id)

    def get_embedding_job(self, job_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            """
            SELECT
                id, scope, status, target_model_id, total_chunks,
                processed_chunks, succeeded_chunks, failed_chunks,
                error_message, created_at, started_at, updated_at, finished_at
            FROM embedding_jobs
            WHERE id = ?
            """,
            (job_id,),
        ).fetchone()
        return self._embedding_job_row(row) if row is not None else None

    def list_embedding_jobs(self, *, limit: int = 20) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 200))
        rows = self._conn.execute(
            """
            SELECT
                id, scope, status, target_model_id, total_chunks,
                processed_chunks, succeeded_chunks, failed_chunks,
                error_message, created_at, started_at, updated_at, finished_at
            FROM embedding_jobs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (bounded_limit,),
        ).fetchall()
        return [self._embedding_job_row(row) for row in rows]

    def latest_embedding_job(self) -> dict[str, Any] | None:
        jobs = self.list_embedding_jobs(limit=1)
        return jobs[0] if jobs else None

    def embedding_job_count(self, *, statuses: set[str] | None = None) -> int:
        if not statuses:
            row = self._conn.execute(
                "SELECT COUNT(*) AS count FROM embedding_jobs"
            ).fetchone()
            return int(row["count"] if row is not None else 0)
        placeholders = ", ".join("?" for _ in statuses)
        row = self._conn.execute(
            f"SELECT COUNT(*) AS count FROM embedding_jobs WHERE status IN ({placeholders})",
            sorted(statuses),
        ).fetchone()
        return int(row["count"] if row is not None else 0)

    def list_visualization_chunks(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        include_deleted: bool = True,
    ) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 200))
        bounded_offset = max(0, int(offset))
        deleted_clause = "" if include_deleted else "WHERE chunks.deleted_at IS NULL"
        rows = self._conn.execute(
            f"""
            SELECT
                chunks.id AS chunk_id,
                chunks.document_id AS document_id,
                chunks.raw_message_id AS raw_message_id,
                chunks.content AS content,
                chunks.chunk_index AS chunk_index,
                chunks.created_at AS created_at,
                chunks.updated_at AS updated_at,
                chunks.edited_at AS edited_at,
                chunks.deleted_at AS deleted_at,
                chunks.status AS status,
                chunks.char_count AS char_count,
                chunks.chunker_id AS chunker_id,
                chunks.chunk_size AS chunk_size,
                chunks.chunk_overlap AS chunk_overlap,
                chunks.start_char AS start_char,
                chunks.end_char AS end_char,
                documents.source AS document_source,
                documents.doc_type AS document_type,
                documents.md_path AS document_md_path,
                documents.deleted_at AS document_deleted_at,
                raw_messages.source AS raw_source,
                raw_messages.role AS raw_role,
                raw_messages.raw_md_path AS raw_md_path,
                COUNT(embeddings.id) AS embedding_count,
                SUM(CASE WHEN embeddings.status = 'embedded' THEN 1 ELSE 0 END) AS embedded_count,
                SUM(CASE WHEN embeddings.status = 'stale' THEN 1 ELSE 0 END) AS stale_count,
                GROUP_CONCAT(embeddings.id || '|' || embeddings.model_id || '|' || embeddings.dimension || '|' || embeddings.status) AS embedding_rows
            FROM chunks
            LEFT JOIN documents ON documents.id = chunks.document_id
            LEFT JOIN raw_messages ON raw_messages.id = chunks.raw_message_id
            LEFT JOIN embeddings ON embeddings.chunk_id = chunks.id
            {deleted_clause}
            GROUP BY chunks.id
            ORDER BY chunks.updated_at DESC, chunks.created_at DESC
            LIMIT ?
            OFFSET ?
            """,
            (bounded_limit, bounded_offset),
        ).fetchall()
        return [self._visualization_chunk_row(row) for row in rows]

    def list_chunks(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        status: str = "active",
    ) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 200))
        bounded_offset = max(0, int(offset))
        where_clause = self._chunk_status_where_clause(status)
        rows = self._conn.execute(
            f"""
            SELECT
                chunks.id AS chunk_id,
                chunks.document_id AS document_id,
                chunks.raw_message_id AS raw_message_id,
                chunks.content AS content,
                chunks.chunk_index AS chunk_index,
                chunks.metadata_json AS metadata_json,
                chunks.created_at AS created_at,
                chunks.updated_at AS updated_at,
                chunks.edited_at AS edited_at,
                chunks.deleted_at AS deleted_at,
                chunks.status AS status,
                chunks.content_hash AS content_hash,
                chunks.char_count AS char_count,
                chunks.chunker_id AS chunker_id,
                chunks.chunk_size AS chunk_size,
                chunks.chunk_overlap AS chunk_overlap,
                chunks.start_char AS start_char,
                chunks.end_char AS end_char,
                COUNT(embeddings.id) AS embedding_count,
                SUM(CASE WHEN embeddings.status = 'embedded' THEN 1 ELSE 0 END) AS embedded_count,
                SUM(CASE WHEN embeddings.status = 'stale' THEN 1 ELSE 0 END) AS stale_count
            FROM chunks
            LEFT JOIN embeddings ON embeddings.chunk_id = chunks.id
            {where_clause}
            GROUP BY chunks.id
            ORDER BY chunks.updated_at DESC, chunks.created_at DESC
            LIMIT ?
            OFFSET ?
            """,
            (bounded_limit, bounded_offset),
        ).fetchall()
        return [self._chunk_summary(row) for row in rows]

    def get_chunk(self, chunk_id: str, *, include_deleted: bool = False) -> dict[str, Any] | None:
        deleted_clause = "" if include_deleted else "AND chunks.deleted_at IS NULL"
        row = self._conn.execute(
            f"""
            SELECT
                chunks.id AS chunk_id,
                chunks.document_id AS document_id,
                chunks.raw_message_id AS raw_message_id,
                chunks.content AS content,
                chunks.chunk_index AS chunk_index,
                chunks.metadata_json AS metadata_json,
                chunks.created_at AS created_at,
                chunks.updated_at AS updated_at,
                chunks.edited_at AS edited_at,
                chunks.deleted_at AS deleted_at,
                chunks.status AS status,
                chunks.content_hash AS content_hash,
                chunks.char_count AS char_count,
                chunks.chunker_id AS chunker_id,
                chunks.chunk_size AS chunk_size,
                chunks.chunk_overlap AS chunk_overlap,
                chunks.start_char AS start_char,
                chunks.end_char AS end_char
            FROM chunks
            WHERE chunks.id = ? {deleted_clause}
            """,
            (chunk_id,),
        ).fetchone()
        if row is None:
            return None
        chunk = self._chunk_detail(row)
        embedding_rows = self._conn.execute(
            """
            SELECT id, model_id, dimension, status, created_at, updated_at, error_message
            FROM embeddings
            WHERE chunk_id = ?
            ORDER BY updated_at DESC, created_at DESC
            """,
            (chunk_id,),
        ).fetchall()
        chunk["embeddings"] = [
            {
                "embedding_id": embedding["id"],
                "model_id": embedding["model_id"],
                "dimension": embedding["dimension"],
                "status": embedding["status"],
                "created_at": embedding["created_at"],
                "updated_at": embedding["updated_at"],
                "error_message": embedding["error_message"],
            }
            for embedding in embedding_rows
        ]
        return chunk

    def update_chunk_content(self, *, chunk_id: str, content: str) -> dict[str, Any] | None:
        clean_content = content.strip()
        if not clean_content:
            raise ValueError("content must be non-empty")
        now = utc_now()
        cursor = self._conn.execute(
            """
            UPDATE chunks
            SET content = ?,
                content_hash = ?,
                status = 'needs_embedding',
                updated_at = ?,
                edited_at = ?
            WHERE id = ? AND deleted_at IS NULL
            """,
            (clean_content, content_hash(clean_content), now, now, chunk_id),
        )
        if cursor.rowcount == 0:
            return None
        self._conn.execute(
            """
            UPDATE embeddings
            SET status = 'stale', updated_at = ?, error_message = NULL
            WHERE chunk_id = ? AND status = 'embedded'
            """,
            (now, chunk_id),
        )
        self._conn.commit()
        return self.get_chunk(chunk_id)

    def soft_delete_chunk(self, chunk_id: str) -> dict[str, Any] | None:
        now = utc_now()
        cursor = self._conn.execute(
            """
            UPDATE chunks
            SET status = 'deleted',
                updated_at = ?,
                deleted_at = ?
            WHERE id = ? AND deleted_at IS NULL
            """,
            (now, now, chunk_id),
        )
        if cursor.rowcount == 0:
            return None
        self._conn.execute(
            """
            UPDATE embeddings
            SET status = 'stale', updated_at = ?
            WHERE chunk_id = ?
            """,
            (now, chunk_id),
        )
        self._conn.commit()
        return self.get_chunk(chunk_id, include_deleted=True)

    def restore_chunk(self, chunk_id: str) -> dict[str, Any] | None:
        now = utc_now()
        cursor = self._conn.execute(
            """
            UPDATE chunks
            SET status = 'needs_embedding',
                updated_at = ?,
                deleted_at = NULL
            WHERE id = ? AND deleted_at IS NOT NULL
            """,
            (now, chunk_id),
        )
        if cursor.rowcount == 0:
            return None
        self._conn.execute(
            """
            UPDATE embeddings
            SET status = 'stale', updated_at = ?
            WHERE chunk_id = ?
            """,
            (now, chunk_id),
        )
        self._conn.commit()
        return self.get_chunk(chunk_id)

    def hard_delete_chunk(self, chunk_id: str) -> dict[str, Any] | None:
        chunk = self.get_chunk(chunk_id, include_deleted=True)
        if chunk is None:
            return None
        embedding_count = len(chunk.get("embeddings", []))
        with self._conn:
            self._conn.execute("DELETE FROM embeddings WHERE chunk_id = ?", (chunk_id,))
            self._conn.execute("DELETE FROM chunks WHERE id = ?", (chunk_id,))
        chunk["hard_deleted"] = True
        chunk["deleted_embedding_count"] = embedding_count
        return chunk

    def log_audit(
        self,
        *,
        action: str,
        target_type: str,
        target_id: str | None,
        surface: str,
        status: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        audit_id = f"audit_{uuid.uuid4().hex}"
        now = utc_now()
        self._conn.execute(
            """
            INSERT INTO audit_logs (
                id, action, target_type, target_id, surface, status,
                metadata_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                audit_id,
                action,
                target_type,
                target_id,
                surface,
                status,
                json.dumps(metadata or {}, ensure_ascii=True, sort_keys=True),
                now,
            ),
        )
        self._conn.commit()
        return {
            "audit_id": audit_id,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "surface": surface,
            "status": status,
            "metadata": metadata or {},
            "created_at": now,
        }

    def list_audit_logs(self, *, limit: int = 50) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 200))
        rows = self._conn.execute(
            """
            SELECT
                id, action, target_type, target_id, surface, status,
                metadata_json, created_at
            FROM audit_logs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (bounded_limit,),
        ).fetchall()
        return [
            {
                "audit_id": row["id"],
                "action": row["action"],
                "target_type": row["target_type"],
                "target_id": row["target_id"],
                "surface": row["surface"],
                "status": row["status"],
                "metadata": self._metadata(row["metadata_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def _chunk_summary(self, row: sqlite3.Row) -> dict[str, Any]:
        content = str(row["content"])
        return {
            "chunk_id": row["chunk_id"],
            "document_id": row["document_id"],
            "raw_message_id": row["raw_message_id"],
            "content_preview": content[:180],
            "char_count": int(row["char_count"] or len(content)),
            "chunk_index": row["chunk_index"],
            "status": row["status"],
            "content_hash": row["content_hash"],
            "chunker_id": row["chunker_id"],
            "chunk_size": row["chunk_size"],
            "chunk_overlap": row["chunk_overlap"],
            "start_char": row["start_char"],
            "end_char": row["end_char"],
            "metadata": self._metadata(row["metadata_json"]),
            "embedding_count": int(row["embedding_count"] or 0),
            "embedded_count": int(row["embedded_count"] or 0),
            "stale_count": int(row["stale_count"] or 0),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "edited_at": row["edited_at"],
            "deleted_at": row["deleted_at"],
        }

    def _chunk_status_where_clause(self, status: str) -> str:
        clean_status = status.strip()
        if clean_status == "all":
            return ""
        if clean_status == "deleted":
            return "WHERE chunks.deleted_at IS NOT NULL"
        if clean_status == "embedded":
            return "WHERE chunks.deleted_at IS NULL AND chunks.status = 'embedded'"
        if clean_status == "needs_embedding":
            return "WHERE chunks.deleted_at IS NULL AND chunks.status = 'needs_embedding'"
        if clean_status == "stale":
            return (
                "WHERE chunks.deleted_at IS NULL AND "
                "(chunks.status = 'needs_embedding' OR EXISTS ("
                "SELECT 1 FROM embeddings stale_embeddings "
                "WHERE stale_embeddings.chunk_id = chunks.id "
                "AND stale_embeddings.status = 'stale'))"
            )
        return "WHERE chunks.deleted_at IS NULL"

    def _chunk_detail(self, row: sqlite3.Row) -> dict[str, Any]:
        summary = self._chunk_summary(
            {
                **dict(row),
                "embedding_count": 0,
                "embedded_count": 0,
                "stale_count": 0,
            }  # type: ignore[arg-type]
        )
        summary["content"] = row["content"]
        return summary

    def _visualization_chunk_row(self, row: sqlite3.Row) -> dict[str, Any]:
        content = str(row["content"])
        embeddings: list[dict[str, Any]] = []
        for encoded in str(row["embedding_rows"] or "").split(","):
            if not encoded:
                continue
            embedding_id, model_id, dimension, status = (encoded.split("|") + ["", "", "", ""])[:4]
            embeddings.append(
                {
                    "embedding_id": embedding_id,
                    "model_id": model_id,
                    "dimension": int(dimension or 0),
                    "status": status,
                }
            )
        raw_message_id = row["raw_message_id"]
        document_id = row["document_id"]
        chunk_id = row["chunk_id"]
        lineage = [
            value
            for value in [
                raw_message_id,
                document_id,
                chunk_id,
                *(embedding["embedding_id"] for embedding in embeddings),
            ]
            if value
        ]
        return {
            "chunk_id": chunk_id,
            "document_id": document_id,
            "raw_message_id": raw_message_id,
            "content_preview": content[:180],
            "char_count": int(row["char_count"] or len(content)),
            "chunk_index": int(row["chunk_index"] or 0),
            "status": row["status"],
            "chunker_id": row["chunker_id"],
            "chunk_size": row["chunk_size"],
            "chunk_overlap": row["chunk_overlap"],
            "start_char": row["start_char"],
            "end_char": row["end_char"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "edited_at": row["edited_at"],
            "deleted_at": row["deleted_at"],
            "document": {
                "document_id": document_id,
                "source": row["document_source"],
                "doc_type": row["document_type"],
                "md_path": row["document_md_path"],
                "deleted_at": row["document_deleted_at"],
            },
            "raw_message": {
                "raw_message_id": raw_message_id,
                "source": row["raw_source"],
                "role": row["raw_role"],
                "raw_md_path": row["raw_md_path"],
            },
            "embedding_status": {
                "embedding_count": int(row["embedding_count"] or 0),
                "embedded_count": int(row["embedded_count"] or 0),
                "stale_count": int(row["stale_count"] or 0),
                "deleted": row["deleted_at"] is not None,
                "needs_embedding": row["status"] == "needs_embedding",
            },
            "embeddings": embeddings,
            "lineage": lineage,
        }

    def _metadata(self, value: str) -> dict[str, Any]:
        try:
            data = json.loads(value or "{}")
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def _unique_embedding_id(
        self,
        *,
        embedding_id: str,
        chunk_id: str,
        model_id: str,
    ) -> str:
        row = self._conn.execute(
            "SELECT chunk_id, model_id FROM embeddings WHERE id = ?",
            (embedding_id,),
        ).fetchone()
        if row is None:
            return embedding_id
        if row["chunk_id"] == chunk_id and row["model_id"] == model_id:
            return embedding_id
        suffix = content_hash(f"{chunk_id}:{model_id}")[:12]
        return f"{embedding_id}_{suffix}"

    def _embedding_job_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "job_id": row["id"],
            "scope": row["scope"],
            "status": row["status"],
            "target_model_id": row["target_model_id"],
            "total_chunks": int(row["total_chunks"] or 0),
            "processed_chunks": int(row["processed_chunks"] or 0),
            "succeeded_chunks": int(row["succeeded_chunks"] or 0),
            "failed_chunks": int(row["failed_chunks"] or 0),
            "error_message": row["error_message"],
            "created_at": row["created_at"],
            "started_at": row["started_at"],
            "updated_at": row["updated_at"],
            "finished_at": row["finished_at"],
        }

    def _eval_query_row(self, row: sqlite3.Row) -> dict[str, Any]:
        try:
            expected_chunk_ids = json.loads(row["expected_chunk_ids_json"] or "[]")
        except json.JSONDecodeError:
            expected_chunk_ids = []
        try:
            tags = json.loads(row["tags_json"] or "[]")
        except json.JSONDecodeError:
            tags = []
        return {
            "eval_query_id": row["id"],
            "query": row["query"],
            "expected_chunk_ids": (
                expected_chunk_ids if isinstance(expected_chunk_ids, list) else []
            ),
            "tags": tags if isinstance(tags, list) else [],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def _eval_run_row(self, row: sqlite3.Row) -> dict[str, Any]:
        try:
            retrieved_chunk_ids = json.loads(row["retrieved_chunk_ids_json"] or "[]")
        except json.JSONDecodeError:
            retrieved_chunk_ids = []
        return {
            "eval_run_id": row["id"],
            "eval_query_id": row["eval_query_id"],
            "top_k": int(row["top_k"]),
            "retrieved_chunk_ids": (
                retrieved_chunk_ids if isinstance(retrieved_chunk_ids, list) else []
            ),
            "recall_at_k": float(row["recall_at_k"] or 0.0),
            "mrr": float(row["mrr"] or 0.0),
            "ndcg": float(row["ndcg"] or 0.0),
            "vector_store": row["vector_store"],
            "embedding_model": row["embedding_model"],
            "retriever": row["retriever"],
            "created_at": row["created_at"],
        }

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
            "semantic_score": score if retrieval_mode == "semantic" else 0.0,
            "keyword_score": 0.0,
            "keyword_raw_score": 0.0,
            "embedding_id": row["embedding_id"],
            "dimension": row["dimension"],
            "model_id": row["model_id"],
        }
