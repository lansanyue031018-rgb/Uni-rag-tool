"""SQLite storage for the first Graph RAG structured import loop."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_dump(value: dict[str, Any] | list[Any] | None) -> str:
    return json.dumps(value or {}, ensure_ascii=False, sort_keys=True)


def _json_load(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    loaded = json.loads(value)
    return loaded if isinstance(loaded, dict) else {}


class SQLiteGraphRagStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._migrate()

    def close(self) -> None:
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
            """
        )
        self._conn.commit()

    def health(self) -> dict[str, Any]:
        nodes = self._conn.execute("SELECT COUNT(*) FROM graph_nodes").fetchone()[0]
        edges = self._conn.execute("SELECT COUNT(*) FROM graph_edges").fetchone()[0]
        node_embeddings = self._conn.execute(
            "SELECT COUNT(*) FROM graph_node_embeddings"
        ).fetchone()[0]
        edge_embeddings = self._conn.execute(
            "SELECT COUNT(*) FROM graph_edge_embeddings"
        ).fetchone()[0]
        jobs = self._conn.execute("SELECT COUNT(*) FROM graph_import_jobs").fetchone()[0]
        return {
            "ok": True,
            "store_id": "graph_rag_store_sqlite",
            "db_path": self.db_path,
            "counts": {
                "nodes": nodes,
                "edges": edges,
                "node_embeddings": node_embeddings,
                "edge_embeddings": edge_embeddings,
                "import_jobs": jobs,
            },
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
        return self.get_edge(edge_id)

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM graph_nodes WHERE node_id = ?",
            (node_id,),
        ).fetchone()
        return self._node_from_row(row) if row else None

    def get_edge(self, edge_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM graph_edges WHERE edge_id = ?",
            (edge_id,),
        ).fetchone()
        return self._edge_from_row(row) if row else None

    def get_node_neighbors(
        self,
        node_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any] | None:
        center = self.get_node(node_id)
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
        edges = [self._edge_from_row(row) for row in rows[:limit]]
        incoming = [edge for edge in edges if edge["target_node_id"] == node_id]
        outgoing = [edge for edge in edges if edge["source_node_id"] == node_id]
        neighbor_ids = {
            edge["source_node_id"] if edge["target_node_id"] == node_id else edge["target_node_id"]
            for edge in edges
        }
        neighbor_nodes = [
            node
            for node in (self.get_node(neighbor_id) for neighbor_id in sorted(neighbor_ids))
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

    def list_nodes(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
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
        items = [self._node_from_row(row) for row in rows[:limit]]
        return {
            "ok": True,
            "nodes": items,
            "count": len(items),
            "limit": limit,
            "offset": offset,
            "has_more": len(rows) > limit,
        }

    def list_edges(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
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
        items = [self._edge_from_row(row) for row in rows[:limit]]
        return {
            "ok": True,
            "edges": items,
            "count": len(items),
            "limit": limit,
            "offset": offset,
            "has_more": len(rows) > limit,
        }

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

    def _node_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "node_id": row["node_id"],
            "name": row["name"],
            "type": row["type"],
            "properties": _json_load(row["properties_json"]),
            "source": row["source"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }

    def _edge_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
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
        }
