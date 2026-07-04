"""SQLite storage for the first Graph RAG structured import loop."""

from __future__ import annotations

import json
import math
import sqlite3
import struct
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from uuid import uuid4

from veccore.vectorstores.sqlite_blob import content_hash


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_dump(value: dict[str, Any] | list[Any] | None) -> str:
    return json.dumps(value or {}, ensure_ascii=False, sort_keys=True)


def _json_load(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    loaded = json.loads(value)
    return loaded if isinstance(loaded, dict) else {}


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


class SQLiteGraphRagStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn_lock = threading.RLock()
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._migrate()

    def close(self) -> None:
        with self._conn_lock:
            self._conn.close()

    def _migrate(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS graph_nodes (
                node_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                properties_json TEXT NOT NULL DEFAULT '{}',
                source TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS graph_edges (
                edge_id TEXT PRIMARY KEY,
                source_node_id TEXT NOT NULL,
                target_node_id TEXT NOT NULL,
                relation_type TEXT NOT NULL,
                evidence TEXT,
                confidence REAL,
                properties_json TEXT NOT NULL DEFAULT '{}',
                source TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(source_node_id) REFERENCES graph_nodes(node_id) ON DELETE CASCADE,
                FOREIGN KEY(target_node_id) REFERENCES graph_nodes(node_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS graph_node_embeddings (
                embedding_id TEXT PRIMARY KEY,
                node_id TEXT NOT NULL,
                model_id TEXT NOT NULL,
                dimension INTEGER NOT NULL,
                vector BLOB,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(node_id) REFERENCES graph_nodes(node_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS graph_edge_embeddings (
                embedding_id TEXT PRIMARY KEY,
                edge_id TEXT NOT NULL,
                model_id TEXT NOT NULL,
                dimension INTEGER NOT NULL,
                vector BLOB,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(edge_id) REFERENCES graph_edges(edge_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS graph_import_jobs (
                job_id TEXT PRIMARY KEY,
                source TEXT,
                status TEXT NOT NULL,
                node_count INTEGER NOT NULL DEFAULT 0,
                edge_count INTEGER NOT NULL DEFAULT 0,
                error_message TEXT,
                created_at TEXT NOT NULL,
                finished_at TEXT
            );

            CREATE TABLE IF NOT EXISTS graph_retrieval_logs (
                retrieval_id TEXT PRIMARY KEY,
                query TEXT NOT NULL,
                retriever_id TEXT NOT NULL,
                result_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS graph_embedding_jobs (
                job_id TEXT PRIMARY KEY,
                scope TEXT NOT NULL,
                status TEXT NOT NULL,
                target_model_id TEXT,
                total_nodes INTEGER NOT NULL DEFAULT 0,
                total_edges INTEGER NOT NULL DEFAULT 0,
                processed_nodes INTEGER NOT NULL DEFAULT 0,
                processed_edges INTEGER NOT NULL DEFAULT 0,
                succeeded_nodes INTEGER NOT NULL DEFAULT 0,
                succeeded_edges INTEGER NOT NULL DEFAULT 0,
                failed_nodes INTEGER NOT NULL DEFAULT 0,
                failed_edges INTEGER NOT NULL DEFAULT 0,
                error_message TEXT,
                created_at TEXT NOT NULL,
                started_at TEXT,
                updated_at TEXT NOT NULL,
                finished_at TEXT
            );
            """
        )
        self._conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_graph_node_embeddings_node_model
                ON graph_node_embeddings(node_id, model_id);
            CREATE INDEX IF NOT EXISTS idx_graph_node_embeddings_status
                ON graph_node_embeddings(status);
            CREATE INDEX IF NOT EXISTS idx_graph_edge_embeddings_edge_model
                ON graph_edge_embeddings(edge_id, model_id);
            CREATE INDEX IF NOT EXISTS idx_graph_edge_embeddings_status
                ON graph_edge_embeddings(status);
            CREATE INDEX IF NOT EXISTS idx_graph_retrieval_logs_created_at
                ON graph_retrieval_logs(created_at);
            CREATE INDEX IF NOT EXISTS idx_graph_embedding_jobs_created_at
                ON graph_embedding_jobs(created_at);
            CREATE INDEX IF NOT EXISTS idx_graph_embedding_jobs_status
                ON graph_embedding_jobs(status);
            """
        )
        self._conn.commit()

    def health(self) -> dict[str, Any]:
        nodes = self._conn.execute("SELECT COUNT(*) FROM graph_nodes").fetchone()[0]
        edges = self._conn.execute("SELECT COUNT(*) FROM graph_edges").fetchone()[0]
        node_embeddings = self._conn.execute(
            "SELECT COUNT(*) FROM graph_node_embeddings WHERE status = 'embedded'"
        ).fetchone()[0]
        edge_embeddings = self._conn.execute(
            "SELECT COUNT(*) FROM graph_edge_embeddings WHERE status = 'embedded'"
        ).fetchone()[0]
        stale_node_embeddings = self._conn.execute(
            "SELECT COUNT(*) FROM graph_node_embeddings WHERE status = 'stale'"
        ).fetchone()[0]
        stale_edge_embeddings = self._conn.execute(
            "SELECT COUNT(*) FROM graph_edge_embeddings WHERE status = 'stale'"
        ).fetchone()[0]
        jobs = self._conn.execute("SELECT COUNT(*) FROM graph_import_jobs").fetchone()[0]
        embedding_jobs = self._conn.execute(
            "SELECT COUNT(*) FROM graph_embedding_jobs"
        ).fetchone()[0]
        pending_embedding_jobs = self._conn.execute(
            """
            SELECT COUNT(*) FROM graph_embedding_jobs
            WHERE status IN ('pending', 'running')
            """
        ).fetchone()[0]
        return {
            "ok": True,
            "store_id": "graph_rag_store_sqlite",
            "db_path": self.db_path,
            "counts": {
                "nodes": nodes,
                "edges": edges,
                "node_embeddings": node_embeddings,
                "edge_embeddings": edge_embeddings,
                "stale_node_embeddings": stale_node_embeddings,
                "stale_edge_embeddings": stale_edge_embeddings,
                "import_jobs": jobs,
                "embedding_jobs": embedding_jobs,
                "pending_embedding_jobs": pending_embedding_jobs,
            },
            "latest_embedding_job": self.latest_graph_embedding_job(),
        }

    def import_structured(
        self,
        *,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        source: str,
    ) -> dict[str, Any]:
        now = utc_now()
        job_id = f"graph_import_{uuid4().hex}"
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO graph_import_jobs
                (job_id, source, status, node_count, edge_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (job_id, source, "running", 0, 0, now),
            )
        try:
            with self._conn:
                imported_nodes = [self._upsert_node(node, source, now) for node in nodes]
                imported_edges = [self._upsert_edge(edge, source, now) for edge in edges]
                self._conn.execute(
                    """
                    UPDATE graph_import_jobs
                    SET status = ?, node_count = ?, edge_count = ?, finished_at = ?
                    WHERE job_id = ?
                    """,
                    (
                        "completed",
                        len(imported_nodes),
                        len(imported_edges),
                        utc_now(),
                        job_id,
                    ),
                )
        except Exception as exc:
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE graph_import_jobs
                    SET status = ?, error_message = ?, finished_at = ?
                    WHERE job_id = ?
                    """,
                    ("failed", str(exc), utc_now(), job_id),
                )
            raise

        return {
            "ok": True,
            "job": self.get_import_job(job_id),
            "imported": {
                "nodes": imported_nodes,
                "edges": imported_edges,
            },
        }

    def record_failed_import(self, *, source: str, error_message: str) -> dict[str, Any]:
        now = utc_now()
        job_id = f"graph_import_{uuid4().hex}"
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO graph_import_jobs
                (job_id, source, status, node_count, edge_count, error_message,
                 created_at, finished_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (job_id, source, "failed", 0, 0, error_message, now, utc_now()),
            )
        job = self.get_import_job(job_id)
        if job is None:
            raise RuntimeError("failed import job was not persisted")
        return job

    def _upsert_node(self, node: dict[str, Any], source: str, now: str) -> dict[str, Any]:
        node_id = str(node.get("node_id") or f"graph_node_{uuid4().hex}")
        name = str(node.get("name") or "").strip()
        node_type = str(node.get("type") or "entity").strip() or "entity"
        if not name:
            raise ValueError("node.name is required")
        self._conn.execute(
            """
            INSERT INTO graph_nodes
            (node_id, name, type, properties_json, source, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(node_id) DO UPDATE SET
              name = excluded.name,
              type = excluded.type,
              properties_json = excluded.properties_json,
              source = excluded.source,
              updated_at = excluded.updated_at
            """,
            (
                node_id,
                name,
                node_type,
                _json_dump(node.get("properties") if isinstance(node.get("properties"), dict) else {}),
                source,
                now,
                now,
            ),
        )
        self._conn.execute(
            """
            UPDATE graph_node_embeddings
            SET status = 'stale', updated_at = ?
            WHERE node_id = ? AND status = 'embedded'
            """,
            (now, node_id),
        )
        return self.get_node(node_id)

    def _upsert_edge(self, edge: dict[str, Any], source: str, now: str) -> dict[str, Any]:
        source_node_id = str(edge.get("source_node_id") or "").strip()
        target_node_id = str(edge.get("target_node_id") or "").strip()
        relation_type = str(edge.get("relation_type") or "").strip()
        if not source_node_id or not target_node_id or not relation_type:
            raise ValueError(
                "edge.source_node_id, edge.target_node_id, and edge.relation_type are required"
            )
        if self.get_node(source_node_id) is None or self.get_node(target_node_id) is None:
            raise ValueError("edge source_node_id and target_node_id must reference existing nodes")
        edge_id = str(edge.get("edge_id") or f"graph_edge_{uuid4().hex}")
        confidence = edge.get("confidence")
        self._conn.execute(
            """
            INSERT INTO graph_edges
            (edge_id, source_node_id, target_node_id, relation_type, evidence,
             confidence, properties_json, source, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(edge_id) DO UPDATE SET
              source_node_id = excluded.source_node_id,
              target_node_id = excluded.target_node_id,
              relation_type = excluded.relation_type,
              evidence = excluded.evidence,
              confidence = excluded.confidence,
              properties_json = excluded.properties_json,
              source = excluded.source,
              updated_at = excluded.updated_at
            """,
            (
                edge_id,
                source_node_id,
                target_node_id,
                relation_type,
                edge.get("evidence"),
                float(confidence) if confidence is not None else None,
                _json_dump(edge.get("properties") if isinstance(edge.get("properties"), dict) else {}),
                source,
                now,
                now,
            ),
        )
        self._conn.execute(
            """
            UPDATE graph_edge_embeddings
            SET status = 'stale', updated_at = ?
            WHERE edge_id = ? AND status = 'embedded'
            """,
            (now, edge_id),
        )
        return self.get_edge(edge_id)

    def update_node(
        self,
        node_id: str,
        *,
        name: str | None = None,
        node_type: str | None = None,
        properties: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        existing = self.get_node(node_id)
        if existing is None:
            return None
        clean_name = str(name).strip() if name is not None else str(existing["name"])
        clean_type = str(node_type).strip() if node_type is not None else str(existing["type"])
        if not clean_name:
            raise ValueError("node.name must be non-empty")
        if not clean_type:
            raise ValueError("node.type must be non-empty")
        clean_properties = properties if properties is not None else existing["properties"]
        now = utc_now()
        with self._conn_lock:
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE graph_nodes
                    SET name = ?, type = ?, properties_json = ?, updated_at = ?
                    WHERE node_id = ?
                    """,
                    (clean_name, clean_type, _json_dump(clean_properties), now, node_id),
                )
                self._conn.execute(
                    """
                    UPDATE graph_node_embeddings
                    SET status = 'stale', updated_at = ?
                    WHERE node_id = ? AND status = 'embedded'
                    """,
                    (now, node_id),
                )
                self._conn.execute(
                    """
                    UPDATE graph_edge_embeddings
                    SET status = 'stale', updated_at = ?
                    WHERE edge_id IN (
                        SELECT edge_id FROM graph_edges
                        WHERE source_node_id = ? OR target_node_id = ?
                    )
                    AND status = 'embedded'
                    """,
                    (now, node_id, node_id),
                )
        return self.get_node(node_id)

    def delete_node(self, node_id: str) -> dict[str, Any] | None:
        existing = self.get_node(node_id)
        if existing is None:
            return None
        with self._conn_lock:
            related_edge_count = self._conn.execute(
                """
                SELECT COUNT(*) FROM graph_edges
                WHERE source_node_id = ? OR target_node_id = ?
                """,
                (node_id, node_id),
            ).fetchone()[0]
            with self._conn:
                self._conn.execute("DELETE FROM graph_nodes WHERE node_id = ?", (node_id,))
        return {
            "ok": True,
            "deleted_node": existing,
            "deleted_node_id": node_id,
            "deleted_edge_count": int(related_edge_count),
            "message": "Graph node deleted with related edges and embeddings.",
        }

    def update_edge(
        self,
        edge_id: str,
        *,
        source_node_id: str | None = None,
        target_node_id: str | None = None,
        relation_type: str | None = None,
        evidence: str | None = None,
        confidence: float | None = None,
        properties: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        existing = self.get_edge(edge_id)
        if existing is None:
            return None
        clean_source_id = (
            str(source_node_id).strip()
            if source_node_id is not None
            else str(existing["source_node_id"])
        )
        clean_target_id = (
            str(target_node_id).strip()
            if target_node_id is not None
            else str(existing["target_node_id"])
        )
        clean_relation = (
            str(relation_type).strip()
            if relation_type is not None
            else str(existing["relation_type"])
        )
        if not clean_source_id or not clean_target_id or not clean_relation:
            raise ValueError(
                "edge.source_node_id, edge.target_node_id, and edge.relation_type must be non-empty"
            )
        if self.get_node(clean_source_id) is None or self.get_node(clean_target_id) is None:
            raise ValueError("edge source_node_id and target_node_id must reference existing nodes")
        clean_properties = properties if properties is not None else existing["properties"]
        clean_evidence = evidence if evidence is not None else existing["evidence"]
        clean_confidence = confidence if confidence is not None else existing["confidence"]
        now = utc_now()
        with self._conn_lock:
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE graph_edges
                    SET source_node_id = ?,
                        target_node_id = ?,
                        relation_type = ?,
                        evidence = ?,
                        confidence = ?,
                        properties_json = ?,
                        updated_at = ?
                    WHERE edge_id = ?
                    """,
                    (
                        clean_source_id,
                        clean_target_id,
                        clean_relation,
                        clean_evidence,
                        float(clean_confidence) if clean_confidence is not None else None,
                        _json_dump(clean_properties),
                        now,
                        edge_id,
                    ),
                )
                self._conn.execute(
                    """
                    UPDATE graph_edge_embeddings
                    SET status = 'stale', updated_at = ?
                    WHERE edge_id = ? AND status = 'embedded'
                    """,
                    (now, edge_id),
                )
        return self.get_edge(edge_id)

    def delete_edge(self, edge_id: str) -> dict[str, Any] | None:
        existing = self.get_edge(edge_id)
        if existing is None:
            return None
        with self._conn_lock:
            with self._conn:
                self._conn.execute("DELETE FROM graph_edges WHERE edge_id = ?", (edge_id,))
        return {
            "ok": True,
            "deleted_edge": existing,
            "deleted_edge_id": edge_id,
            "message": "Graph edge deleted with related embeddings.",
        }

    def get_node(
        self,
        node_id: str,
        *,
        current_model_id: str | None = None,
    ) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM graph_nodes WHERE node_id = ?",
            (node_id,),
        ).fetchone()
        return self._node_from_row(row, current_model_id=current_model_id) if row else None

    def get_edge(
        self,
        edge_id: str,
        *,
        current_model_id: str | None = None,
    ) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM graph_edges WHERE edge_id = ?",
            (edge_id,),
        ).fetchone()
        return self._edge_from_row(row, current_model_id=current_model_id) if row else None

    def get_edge_detail(
        self,
        edge_id: str,
        *,
        current_model_id: str | None = None,
    ) -> dict[str, Any] | None:
        edge = self.get_edge(edge_id, current_model_id=current_model_id)
        if edge is None:
            return None
        return {
            "ok": True,
            "edge": edge,
            "source_node": self.get_node(
                str(edge["source_node_id"]),
                current_model_id=current_model_id,
            ),
            "target_node": self.get_node(
                str(edge["target_node_id"]),
                current_model_id=current_model_id,
            ),
            "embeddings": edge["embeddings"],
        }

    def get_node_neighbors(
        self,
        node_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
        current_model_id: str | None = None,
    ) -> dict[str, Any] | None:
        center = self.get_node(node_id, current_model_id=current_model_id)
        if center is None:
            return None

        limit = max(1, min(int(limit), 200))
        offset = max(0, int(offset))
        rows = self._conn.execute(
            """
            SELECT * FROM graph_edges
            WHERE source_node_id = ? OR target_node_id = ?
            ORDER BY updated_at DESC, edge_id ASC
            LIMIT ? OFFSET ?
            """,
            (node_id, node_id, limit + 1, offset),
        ).fetchall()
        edges = [
            self._edge_from_row(row, current_model_id=current_model_id)
            for row in rows[:limit]
        ]
        incoming = [edge for edge in edges if edge["target_node_id"] == node_id]
        outgoing = [edge for edge in edges if edge["source_node_id"] == node_id]
        neighbor_ids = {
            edge["source_node_id"] if edge["target_node_id"] == node_id else edge["target_node_id"]
            for edge in edges
        }
        neighbor_nodes = [
            node
            for node in (
                self.get_node(neighbor_id, current_model_id=current_model_id)
                for neighbor_id in sorted(neighbor_ids)
            )
            if node is not None
        ]
        return {
            "ok": True,
            "center": center,
            "incoming_edges": incoming,
            "outgoing_edges": outgoing,
            "neighbor_nodes": neighbor_nodes,
            "count": {
                "incoming_edges": len(incoming),
                "outgoing_edges": len(outgoing),
                "neighbor_nodes": len(neighbor_nodes),
            },
            "limit": limit,
            "offset": offset,
            "has_more": len(rows) > limit,
        }

    def list_nodes(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        current_model_id: str | None = None,
    ) -> dict[str, Any]:
        limit = max(1, min(int(limit), 200))
        offset = max(0, int(offset))
        rows = self._conn.execute(
            """
            SELECT * FROM graph_nodes
            ORDER BY updated_at DESC, node_id ASC
            LIMIT ? OFFSET ?
            """,
            (limit + 1, offset),
        ).fetchall()
        items = [
            self._node_from_row(row, current_model_id=current_model_id)
            for row in rows[:limit]
        ]
        return {
            "ok": True,
            "nodes": items,
            "count": len(items),
            "limit": limit,
            "offset": offset,
            "has_more": len(rows) > limit,
        }

    def list_edges(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        current_model_id: str | None = None,
    ) -> dict[str, Any]:
        limit = max(1, min(int(limit), 200))
        offset = max(0, int(offset))
        rows = self._conn.execute(
            """
            SELECT * FROM graph_edges
            ORDER BY updated_at DESC, edge_id ASC
            LIMIT ? OFFSET ?
            """,
            (limit + 1, offset),
        ).fetchall()
        items = [
            self._edge_from_row(row, current_model_id=current_model_id)
            for row in rows[:limit]
        ]
        return {
            "ok": True,
            "edges": items,
            "count": len(items),
            "limit": limit,
            "offset": offset,
            "has_more": len(rows) > limit,
        }

    def list_nodes_for_embedding(
        self,
        *,
        model_id: str,
        scope: str = "stale",
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        clause = ""
        params: list[Any] = [model_id]
        if scope in {"stale", "model_mismatch"}:
            clause = """
            WHERE NOT EXISTS (
                SELECT 1 FROM graph_node_embeddings
                WHERE graph_node_embeddings.node_id = graph_nodes.node_id
                    AND graph_node_embeddings.model_id = ?
                    AND graph_node_embeddings.status = 'embedded'
            )
            OR EXISTS (
                SELECT 1 FROM graph_node_embeddings
                WHERE graph_node_embeddings.node_id = graph_nodes.node_id
                    AND graph_node_embeddings.status = 'stale'
            )
            """
        else:
            params = []
        limit_clause = ""
        if limit is not None:
            limit_clause = "LIMIT ?"
            params.append(max(1, min(int(limit), 1000)))
        rows = self._conn.execute(
            f"""
            SELECT * FROM graph_nodes
            {clause}
            ORDER BY updated_at DESC, node_id ASC
            {limit_clause}
            """,
            params,
        ).fetchall()
        return [self._node_from_row(row) for row in rows]

    def list_edges_for_embedding(
        self,
        *,
        model_id: str,
        scope: str = "stale",
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        clause = ""
        params: list[Any] = [model_id]
        if scope in {"stale", "model_mismatch"}:
            clause = """
            WHERE NOT EXISTS (
                SELECT 1 FROM graph_edge_embeddings
                WHERE graph_edge_embeddings.edge_id = graph_edges.edge_id
                    AND graph_edge_embeddings.model_id = ?
                    AND graph_edge_embeddings.status = 'embedded'
            )
            OR EXISTS (
                SELECT 1 FROM graph_edge_embeddings
                WHERE graph_edge_embeddings.edge_id = graph_edges.edge_id
                    AND graph_edge_embeddings.status = 'stale'
            )
            """
        else:
            params = []
        limit_clause = ""
        if limit is not None:
            limit_clause = "LIMIT ?"
            params.append(max(1, min(int(limit), 1000)))
        rows = self._conn.execute(
            f"""
            SELECT * FROM graph_edges
            {clause}
            ORDER BY updated_at DESC, edge_id ASC
            {limit_clause}
            """,
            params,
        ).fetchall()
        return [self._edge_from_row(row) for row in rows]

    def upsert_node_embedding(
        self,
        *,
        node_id: str,
        embedding_id: str,
        model_id: str,
        vector: list[float],
    ) -> dict[str, Any]:
        now = utc_now()
        dimension = len(vector)
        stored_id = self._graph_embedding_id(
            prefix="graph_node_embedding",
            natural_id=node_id,
            model_id=model_id,
            upstream_embedding_id=embedding_id,
        )
        with self._conn_lock:
            with self._conn:
                self._conn.execute(
                    """
                    DELETE FROM graph_node_embeddings
                    WHERE node_id = ? AND model_id = ?
                    """,
                    (node_id, model_id),
                )
                self._conn.execute(
                    """
                    INSERT INTO graph_node_embeddings (
                        embedding_id, node_id, model_id, dimension, vector,
                        status, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, 'embedded', ?, ?)
                    """,
                    (
                        stored_id,
                        node_id,
                        model_id,
                        dimension,
                        _pack_vector(vector),
                        now,
                        now,
                    ),
                )
        return {
            "embedding_id": stored_id,
            "node_id": node_id,
            "model_id": model_id,
            "dimension": dimension,
            "status": "embedded",
        }

    def upsert_edge_embedding(
        self,
        *,
        edge_id: str,
        embedding_id: str,
        model_id: str,
        vector: list[float],
    ) -> dict[str, Any]:
        now = utc_now()
        dimension = len(vector)
        stored_id = self._graph_embedding_id(
            prefix="graph_edge_embedding",
            natural_id=edge_id,
            model_id=model_id,
            upstream_embedding_id=embedding_id,
        )
        with self._conn_lock:
            with self._conn:
                self._conn.execute(
                    """
                    DELETE FROM graph_edge_embeddings
                    WHERE edge_id = ? AND model_id = ?
                    """,
                    (edge_id, model_id),
                )
                self._conn.execute(
                    """
                    INSERT INTO graph_edge_embeddings (
                        embedding_id, edge_id, model_id, dimension, vector,
                        status, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, 'embedded', ?, ?)
                    """,
                    (
                        stored_id,
                        edge_id,
                        model_id,
                        dimension,
                        _pack_vector(vector),
                        now,
                        now,
                    ),
                )
        return {
            "embedding_id": stored_id,
            "edge_id": edge_id,
            "model_id": model_id,
            "dimension": dimension,
            "status": "embedded",
        }

    def list_node_embeddings(self, *, node_id: str) -> list[dict[str, Any]]:
        with self._conn_lock:
            rows = self._conn.execute(
                """
                SELECT embedding_id, node_id, model_id, dimension, status, created_at, updated_at
                FROM graph_node_embeddings
                WHERE node_id = ?
                ORDER BY updated_at DESC
                """,
                (node_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_edge_embeddings(self, *, edge_id: str) -> list[dict[str, Any]]:
        with self._conn_lock:
            rows = self._conn.execute(
                """
                SELECT embedding_id, edge_id, model_id, dimension, status, created_at, updated_at
                FROM graph_edge_embeddings
                WHERE edge_id = ?
                ORDER BY updated_at DESC
                """,
                (edge_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def search_node_embeddings(
        self,
        *,
        query_vector: list[float],
        model_id: str,
        top_k: int,
    ) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT
                graph_node_embeddings.embedding_id,
                graph_node_embeddings.model_id,
                graph_node_embeddings.dimension,
                graph_node_embeddings.vector,
                graph_nodes.*
            FROM graph_node_embeddings
            JOIN graph_nodes ON graph_nodes.node_id = graph_node_embeddings.node_id
            WHERE graph_node_embeddings.model_id = ?
                AND graph_node_embeddings.status = 'embedded'
            """,
            (model_id,),
        ).fetchall()
        hits: list[dict[str, Any]] = []
        for row in rows:
            node = self._node_from_row(row, current_model_id=model_id)
            score = _cosine(
                query_vector,
                _unpack_vector(row["vector"], int(row["dimension"])),
            )
            hits.append(
                {
                    "hit_type": "node",
                    "score": score,
                    "node_id": node["node_id"],
                    "node": node,
                    "embedding_id": row["embedding_id"],
                    "model_id": row["model_id"],
                    "dimension": row["dimension"],
                }
            )
        return sorted(hits, key=lambda hit: hit["score"], reverse=True)[:top_k]

    def search_edge_embeddings(
        self,
        *,
        query_vector: list[float],
        model_id: str,
        top_k: int,
    ) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT
                graph_edge_embeddings.embedding_id,
                graph_edge_embeddings.model_id,
                graph_edge_embeddings.dimension,
                graph_edge_embeddings.vector,
                graph_edges.*
            FROM graph_edge_embeddings
            JOIN graph_edges ON graph_edges.edge_id = graph_edge_embeddings.edge_id
            WHERE graph_edge_embeddings.model_id = ?
                AND graph_edge_embeddings.status = 'embedded'
            """,
            (model_id,),
        ).fetchall()
        hits: list[dict[str, Any]] = []
        for row in rows:
            edge = self._edge_from_row(row, current_model_id=model_id)
            score = _cosine(
                query_vector,
                _unpack_vector(row["vector"], int(row["dimension"])),
            )
            hits.append(
                {
                    "hit_type": "edge",
                    "score": score,
                    "edge_id": edge["edge_id"],
                    "edge": edge,
                    "embedding_id": row["embedding_id"],
                    "model_id": row["model_id"],
                    "dimension": row["dimension"],
                }
            )
        return sorted(hits, key=lambda hit: hit["score"], reverse=True)[:top_k]

    def one_hop_subgraph(
        self,
        *,
        node_ids: set[str],
        edge_ids: set[str],
        limit: int = 100,
        current_model_id: str | None = None,
    ) -> dict[str, Any]:
        collected_node_ids = set(node_ids)
        collected_edge_ids = set(edge_ids)
        for edge_id in list(edge_ids):
            edge = self.get_edge(edge_id, current_model_id=current_model_id)
            if edge is None:
                continue
            collected_node_ids.add(str(edge["source_node_id"]))
            collected_node_ids.add(str(edge["target_node_id"]))

        for node_id in list(collected_node_ids):
            neighbors = self.get_node_neighbors(
                node_id,
                limit=limit,
                current_model_id=current_model_id,
            )
            if neighbors is None:
                continue
            for edge in [*neighbors["incoming_edges"], *neighbors["outgoing_edges"]]:
                collected_edge_ids.add(str(edge["edge_id"]))
                collected_node_ids.add(str(edge["source_node_id"]))
                collected_node_ids.add(str(edge["target_node_id"]))

        nodes = [
            node
            for node in (
                self.get_node(node_id, current_model_id=current_model_id)
                for node_id in sorted(collected_node_ids)
            )
            if node is not None
        ][:limit]
        visible_node_ids = {str(node["node_id"]) for node in nodes}
        edges = [
            edge
            for edge in (
                self.get_edge(edge_id, current_model_id=current_model_id)
                for edge_id in sorted(collected_edge_ids)
            )
            if edge is not None
            and str(edge["source_node_id"]) in visible_node_ids
            and str(edge["target_node_id"]) in visible_node_ids
        ][:limit]
        return {
            "nodes": nodes,
            "edges": edges,
            "count": {"nodes": len(nodes), "edges": len(edges)},
        }

    def log_graph_retrieval(
        self,
        *,
        query: str,
        retriever_id: str,
        result: dict[str, Any],
    ) -> None:
        self._conn.execute(
            """
            INSERT INTO graph_retrieval_logs
            (retrieval_id, query, retriever_id, result_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                f"graph_retrieval_{uuid4().hex}",
                query,
                retriever_id,
                json.dumps(result, ensure_ascii=False, sort_keys=True),
                utc_now(),
            ),
        )
        self._conn.commit()

    def create_graph_embedding_job(
        self,
        *,
        scope: str,
        target_model_id: str,
        total_nodes: int,
        total_edges: int,
    ) -> dict[str, Any]:
        now = utc_now()
        job_id = f"graph_embedding_job_{uuid4().hex}"
        with self._conn_lock:
            with self._conn:
                self._conn.execute(
                    """
                    INSERT INTO graph_embedding_jobs (
                        job_id, scope, status, target_model_id,
                        total_nodes, total_edges,
                        processed_nodes, processed_edges,
                        succeeded_nodes, succeeded_edges,
                        failed_nodes, failed_edges,
                        created_at, updated_at
                    )
                    VALUES (?, ?, 'pending', ?, ?, ?, 0, 0, 0, 0, 0, 0, ?, ?)
                    """,
                    (job_id, scope, target_model_id, total_nodes, total_edges, now, now),
                )
        job = self.get_graph_embedding_job(job_id)
        if job is None:  # pragma: no cover - defensive
            raise RuntimeError(f"graph embedding job was not created: {job_id}")
        return job

    def mark_graph_embedding_job_running(self, job_id: str) -> dict[str, Any] | None:
        now = utc_now()
        with self._conn_lock:
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE graph_embedding_jobs
                    SET status = 'running', started_at = COALESCE(started_at, ?), updated_at = ?
                    WHERE job_id = ?
                    """,
                    (now, now, job_id),
                )
        return self.get_graph_embedding_job(job_id)

    def update_graph_embedding_job_progress(
        self,
        job_id: str,
        *,
        processed_nodes: int | None = None,
        processed_edges: int | None = None,
        succeeded_nodes: int | None = None,
        succeeded_edges: int | None = None,
        failed_nodes: int | None = None,
        failed_edges: int | None = None,
    ) -> dict[str, Any] | None:
        updates: list[str] = ["updated_at = ?"]
        params: list[Any] = [utc_now()]
        for column, value in (
            ("processed_nodes", processed_nodes),
            ("processed_edges", processed_edges),
            ("succeeded_nodes", succeeded_nodes),
            ("succeeded_edges", succeeded_edges),
            ("failed_nodes", failed_nodes),
            ("failed_edges", failed_edges),
        ):
            if value is not None:
                updates.append(f"{column} = ?")
                params.append(int(value))
        params.append(job_id)
        with self._conn_lock:
            with self._conn:
                self._conn.execute(
                    f"UPDATE graph_embedding_jobs SET {', '.join(updates)} WHERE job_id = ?",
                    params,
                )
        return self.get_graph_embedding_job(job_id)

    def finish_graph_embedding_job(
        self,
        job_id: str,
        *,
        status: str,
        error_message: str | None = None,
    ) -> dict[str, Any] | None:
        now = utc_now()
        with self._conn_lock:
            with self._conn:
                self._conn.execute(
                    """
                    UPDATE graph_embedding_jobs
                    SET status = ?, error_message = ?, updated_at = ?, finished_at = ?
                    WHERE job_id = ?
                    """,
                    (status, error_message, now, now, job_id),
                )
        return self.get_graph_embedding_job(job_id)

    def get_graph_embedding_job(self, job_id: str) -> dict[str, Any] | None:
        with self._conn_lock:
            row = self._conn.execute(
                "SELECT * FROM graph_embedding_jobs WHERE job_id = ?",
                (job_id,),
            ).fetchone()
        return self._graph_embedding_job_from_row(row) if row else None

    def list_graph_embedding_jobs(self, *, limit: int = 20) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 100))
        with self._conn_lock:
            rows = self._conn.execute(
                """
                SELECT * FROM graph_embedding_jobs
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (bounded_limit,),
            ).fetchall()
        return [self._graph_embedding_job_from_row(row) for row in rows]

    def latest_graph_embedding_job(self) -> dict[str, Any] | None:
        jobs = self.list_graph_embedding_jobs(limit=1)
        return jobs[0] if jobs else None

    def get_import_job(self, job_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM graph_import_jobs WHERE job_id = ?",
            (job_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "job_id": row["job_id"],
            "source": row["source"],
            "status": row["status"],
            "node_count": row["node_count"],
            "edge_count": row["edge_count"],
            "error_message": row["error_message"],
            "created_at": row["created_at"],
            "finished_at": row["finished_at"],
        }

    def _graph_embedding_job_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "job_id": row["job_id"],
            "scope": row["scope"],
            "status": row["status"],
            "target_model_id": row["target_model_id"],
            "total_nodes": row["total_nodes"],
            "total_edges": row["total_edges"],
            "processed_nodes": row["processed_nodes"],
            "processed_edges": row["processed_edges"],
            "succeeded_nodes": row["succeeded_nodes"],
            "succeeded_edges": row["succeeded_edges"],
            "failed_nodes": row["failed_nodes"],
            "failed_edges": row["failed_edges"],
            "error_message": row["error_message"],
            "created_at": row["created_at"],
            "started_at": row["started_at"],
            "updated_at": row["updated_at"],
            "finished_at": row["finished_at"],
        }

    def _embedding_status(
        self,
        records: list[dict[str, Any]],
        *,
        current_model_id: str | None = None,
    ) -> dict[str, Any]:
        embedded_count = sum(1 for record in records if record["status"] == "embedded")
        stale_count = sum(1 for record in records if record["status"] == "stale")
        latest = max((str(record["updated_at"]) for record in records), default=None)
        model_ids = sorted({str(record["model_id"]) for record in records})
        current_records = [
            record for record in records if current_model_id and record["model_id"] == current_model_id
        ]
        current_model_embedded = any(
            record["status"] == "embedded" for record in current_records
        )
        missing_current_model = bool(current_model_id and not current_model_embedded)
        if stale_count:
            status = "stale"
        elif missing_current_model:
            status = "missing_current_model"
        elif embedded_count:
            status = "embedded"
        else:
            status = "missing"
        return {
            "status": status,
            "embedding_count": len(records),
            "embedded_count": embedded_count,
            "stale_count": stale_count,
            "model_ids": model_ids,
            "current_model_id": current_model_id,
            "current_model_embedded": current_model_embedded,
            "missing_current_model": missing_current_model,
            "latest_embedding_updated_at": latest,
        }

    def _node_from_row(
        self,
        row: sqlite3.Row,
        *,
        current_model_id: str | None = None,
    ) -> dict[str, Any]:
        embeddings = self.list_node_embeddings(node_id=row["node_id"])
        return {
            "node_id": row["node_id"],
            "name": row["name"],
            "type": row["type"],
            "properties": _json_load(row["properties_json"]),
            "source": row["source"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "embeddings": embeddings,
            "embedding_status": self._embedding_status(
                embeddings,
                current_model_id=current_model_id,
            ),
        }

    def _edge_from_row(
        self,
        row: sqlite3.Row,
        *,
        current_model_id: str | None = None,
    ) -> dict[str, Any]:
        embeddings = self.list_edge_embeddings(edge_id=row["edge_id"])
        return {
            "edge_id": row["edge_id"],
            "source_node_id": row["source_node_id"],
            "target_node_id": row["target_node_id"],
            "relation_type": row["relation_type"],
            "evidence": row["evidence"],
            "confidence": row["confidence"],
            "properties": _json_load(row["properties_json"]),
            "source": row["source"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "embeddings": embeddings,
            "embedding_status": self._embedding_status(
                embeddings,
                current_model_id=current_model_id,
            ),
        }

    def _graph_embedding_id(
        self,
        *,
        prefix: str,
        natural_id: str,
        model_id: str,
        upstream_embedding_id: str,
    ) -> str:
        digest = content_hash(f"{natural_id}:{model_id}:{upstream_embedding_id}")[:16]
        return f"{prefix}_{digest}"
