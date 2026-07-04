"""Graph RAG service facade."""

from __future__ import annotations

import csv
import io
import json
import threading
import time
from functools import lru_cache
from typing import Any, Protocol

from veccore.embedding.openai_compatible import (
    EmbeddingConfigurationError,
    EmbeddingVector,
    OpenAICompatibleEmbedder,
)
from veccore.rag.config import RagRuntimeConfig

from .config import GraphRagRuntimeConfig
from .store import SQLiteGraphRagStore
from .wordbook_json import parse_wordbook_json

CSV_NODE_FIELDS = ("node_id", "name", "type", "properties_json")
CSV_EDGE_FIELDS = (
    "edge_id",
    "source_node_id",
    "target_node_id",
    "relation_type",
    "evidence",
    "confidence",
    "properties_json",
)


def _csv_error(line: int, field: str, message: str) -> dict[str, Any]:
    return {"line": line, "field": field, "message": message}


class GraphRagService:
    def __init__(
        self,
        store: SQLiteGraphRagStore,
        *,
        embedder: "GraphEmbedder | None" = None,
        embedding_config_error: str | None = None,
    ) -> None:
        self.store = store
        self.embedder = embedder
        self.embedding_config_error = embedding_config_error
        self._embedding_job_lock = threading.Lock()

    def close(self) -> None:
        self._embedding_job_lock.acquire()
        try:
            self.store.close()
        finally:
            self._embedding_job_lock.release()

    def health(self) -> dict[str, Any]:
        store_health = self.store.health()
        embedding_health: dict[str, object]
        if self.embedder is None:
            embedding_health = {
                "ok": False,
                "status": "unconfigured",
                "reason": self.embedding_config_error
                or "embedding env vars are not fully configured",
            }
        else:
            embedding_health = self.embedder.health()
        return {
            "status": "ok",
            "modules": {
                "store": {
                    "id": "graph_rag_store_sqlite",
                    "status": "experimental",
                    "db_path": store_health["db_path"],
                },
                "structured_importer": {
                    "id": "structured_graph_importer",
                    "status": "experimental",
                },
                "wordbook_json_parser": {
                    "id": "wordbook_json_parser",
                    "status": "experimental",
                },
                "semantic_segmenter": {
                    "id": "graph_semantic_segmenter",
                    "status": "coming_soon",
                },
                "extractor": {
                    "id": "graph_extractor_llm",
                    "status": "coming_soon",
                },
                "retriever": {
                    "id": "graph_vector_retriever",
                    "status": "experimental",
                },
                "view": {
                    "id": "graph_knowledge_view",
                    "status": "experimental",
                },
                "embedding": {
                    "id": "graph_node_edge_embedding",
                    "status": "ready" if embedding_health.get("ok") else "unconfigured",
                    "health": embedding_health,
                },
            },
            "embedding": embedding_health,
            "store": store_health,
            "message": (
                "Graph RAG supports structured import, node/edge graph embeddings, "
                "graph vector retrieval, and one-hop visualization."
            ),
        }

    def import_structured(
        self,
        *,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        source: str = "structured_import",
    ) -> dict[str, Any]:
        if not nodes and not edges:
            raise ValueError("nodes or edges must be provided")
        return self.store.import_structured(nodes=nodes, edges=edges, source=source)

    def import_wordbook_json(
        self,
        *,
        payload: dict[str, Any],
        source: str = "wordbook_json_import",
    ) -> dict[str, Any]:
        parsed = parse_wordbook_json(payload)
        result = self.import_structured(
            nodes=parsed["nodes"],
            edges=parsed["edges"],
            source=source,
        )
        result["parser_id"] = "wordbook_json_parser"
        result["report"] = {
            "nodes": {
                "total": len(parsed["nodes"]),
                "types": parsed["report"]["node_types"],
            },
            "edges": {
                "total": len(parsed["edges"]),
                "types": parsed["report"]["edge_types"],
            },
        }
        return result

    def import_csv(
        self,
        *,
        nodes_csv: str,
        edges_csv: str,
        source: str = "csv_import",
    ) -> dict[str, Any]:
        nodes, node_errors = self._parse_nodes_csv(nodes_csv)
        edges, edge_errors = self._parse_edges_csv(edges_csv)
        errors = [*node_errors, *edge_errors]

        if not nodes and not edges and not errors:
            errors.append(_csv_error(1, "nodes_csv", "nodes_csv or edges_csv must be provided"))

        csv_node_ids = {node["node_id"] for node in nodes}
        for edge in edges:
            for field in ("source_node_id", "target_node_id"):
                referenced_id = edge[field]
                if referenced_id not in csv_node_ids and self.store.get_node(referenced_id) is None:
                    errors.append(
                        _csv_error(
                            int(edge["_line"]),
                            field,
                            f"node '{referenced_id}' does not exist in this CSV batch or graph store",
                        )
                    )

        if errors:
            job = self.store.record_failed_import(
                source=source,
                error_message=f"CSV import validation failed with {len(errors)} error(s)",
            )
            return {
                "ok": False,
                "partial": False,
                "job": job,
                "imported": {"nodes": [], "edges": []},
                "report": {
                    "nodes": {"inserted": 0, "updated": 0, "total": 0},
                    "edges": {"inserted": 0, "updated": 0, "total": 0},
                },
                "errors": errors,
            }

        existing_nodes = {
            node["node_id"]: self.store.get_node(node["node_id"]) is not None for node in nodes
        }
        existing_edges = {
            edge["edge_id"]: self.store.get_edge(edge["edge_id"]) is not None for edge in edges
        }
        clean_nodes = [{key: value for key, value in node.items() if key != "_line"} for node in nodes]
        clean_edges = [{key: value for key, value in edge.items() if key != "_line"} for edge in edges]

        result = self.store.import_structured(nodes=clean_nodes, edges=clean_edges, source=source)
        result["partial"] = False
        result["report"] = {
            "nodes": {
                "inserted": sum(1 for existed in existing_nodes.values() if not existed),
                "updated": sum(1 for existed in existing_nodes.values() if existed),
                "total": len(clean_nodes),
            },
            "edges": {
                "inserted": sum(1 for existed in existing_edges.values() if not existed),
                "updated": sum(1 for existed in existing_edges.values() if existed),
                "total": len(clean_edges),
            },
        }
        result["errors"] = []
        return result

    def list_nodes(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        return self.store.list_nodes(
            limit=limit,
            offset=offset,
            current_model_id=self._current_model_id(),
        )

    def list_edges(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        return self.store.list_edges(
            limit=limit,
            offset=offset,
            current_model_id=self._current_model_id(),
        )

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        return self.store.get_node(node_id, current_model_id=self._current_model_id())

    def update_node(
        self,
        node_id: str,
        *,
        name: str | None = None,
        type: str | None = None,
        properties: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        return self.store.update_node(
            node_id,
            name=name,
            node_type=type,
            properties=properties,
        )

    def delete_node(self, node_id: str) -> dict[str, Any] | None:
        return self.store.delete_node(node_id)

    def get_edge(self, edge_id: str) -> dict[str, Any] | None:
        return self.store.get_edge(edge_id, current_model_id=self._current_model_id())

    def get_edge_detail(self, edge_id: str) -> dict[str, Any] | None:
        return self.store.get_edge_detail(
            edge_id,
            current_model_id=self._current_model_id(),
        )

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
        return self.store.update_edge(
            edge_id,
            source_node_id=source_node_id,
            target_node_id=target_node_id,
            relation_type=relation_type,
            evidence=evidence,
            confidence=confidence,
            properties=properties,
        )

    def delete_edge(self, edge_id: str) -> dict[str, Any] | None:
        return self.store.delete_edge(edge_id)

    def get_node_neighbors(
        self,
        node_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any] | None:
        return self.store.get_node_neighbors(
            node_id,
            limit=limit,
            offset=offset,
            current_model_id=self._current_model_id(),
        )

    def reindex_embeddings(
        self,
        *,
        scope: str = "stale",
        limit: int | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        clean_scope = scope.strip() or "stale"
        if clean_scope not in {"stale", "model_mismatch", "all"}:
            return {
                "ok": False,
                "code": "INVALID_GRAPH_REINDEX_SCOPE",
                "message": "scope must be one of: stale, model_mismatch, all",
            }
        if self.embedder is None:
            return {
                "ok": False,
                "code": "GRAPH_EMBEDDING_UNCONFIGURED",
                "message": self.embedding_config_error
                or "embedding is not configured for Graph RAG",
            }
        if not self._embedding_job_lock.acquire(blocking=False):
            return {
                "ok": False,
                "code": "GRAPH_EMBEDDING_JOB_RUNNING",
                "job": self.store.latest_graph_embedding_job(),
                "message": "A Graph RAG embedding reindex job is already running.",
            }

        model_id = self.embedder.model
        try:
            nodes = self.store.list_nodes_for_embedding(
                model_id=model_id,
                scope=clean_scope,
                limit=limit,
            )
            remaining_limit = None if limit is None else max(0, int(limit) - len(nodes))
            edges = (
                []
                if remaining_limit == 0
                else self.store.list_edges_for_embedding(
                    model_id=model_id,
                    scope=clean_scope,
                    limit=remaining_limit,
                )
            )
            job = self.store.create_graph_embedding_job(
                scope=clean_scope,
                target_model_id=model_id,
                total_nodes=len(nodes),
                total_edges=len(edges),
            )
            thread = threading.Thread(
                target=self._run_embedding_job,
                args=(job["job_id"], nodes, edges, model_id),
                daemon=True,
            )
            thread.start()
            return {
                "ok": True,
                "queued": True,
                "job": job,
                "message": "Graph embedding reindex job has been queued.",
            }
        except Exception:
            self._embedding_job_lock.release()
            raise

    def list_embedding_jobs(self, *, limit: int = 20) -> dict[str, Any]:
        jobs = self.store.list_graph_embedding_jobs(limit=limit)
        return {"ok": True, "jobs": jobs, "count": len(jobs)}

    def _run_embedding_job(
        self,
        job_id: str,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
        model_id: str,
    ) -> None:
        processed_nodes = 0
        processed_edges = 0
        succeeded_nodes = 0
        succeeded_edges = 0
        failed_nodes = 0
        failed_edges = 0
        failures: list[str] = []
        try:
            self.store.mark_graph_embedding_job_running(job_id)
            for node in nodes:
                processed_nodes += 1
                try:
                    if self.embedder is None:
                        raise RuntimeError("embedding is not configured for Graph RAG")
                    vector = self.embedder.embed([self.node_embedding_text(node)])[0]
                    self.store.upsert_node_embedding(
                        node_id=str(node["node_id"]),
                        embedding_id=vector.embedding_id,
                        model_id=vector.model_id,
                        vector=vector.vector,
                    )
                    succeeded_nodes += 1
                except Exception as exc:  # pragma: no cover - upstream errors vary
                    failed_nodes += 1
                    failures.append(f"node:{node.get('node_id')}: {exc}")
                self.store.update_graph_embedding_job_progress(
                    job_id,
                    processed_nodes=processed_nodes,
                    succeeded_nodes=succeeded_nodes,
                    failed_nodes=failed_nodes,
                )

            for edge in edges:
                processed_edges += 1
                try:
                    if self.embedder is None:
                        raise RuntimeError("embedding is not configured for Graph RAG")
                    vector = self.embedder.embed([self.edge_embedding_text(edge)])[0]
                    self.store.upsert_edge_embedding(
                        edge_id=str(edge["edge_id"]),
                        embedding_id=vector.embedding_id,
                        model_id=vector.model_id,
                        vector=vector.vector,
                    )
                    succeeded_edges += 1
                except Exception as exc:  # pragma: no cover - upstream errors vary
                    failed_edges += 1
                    failures.append(f"edge:{edge.get('edge_id')}: {exc}")
                self.store.update_graph_embedding_job_progress(
                    job_id,
                    processed_edges=processed_edges,
                    succeeded_edges=succeeded_edges,
                    failed_edges=failed_edges,
                )

            if failed_nodes or failed_edges:
                status = "partial_failed" if succeeded_nodes or succeeded_edges else "failed"
            else:
                status = "completed"
            self.store.finish_graph_embedding_job(
                job_id,
                status=status,
                error_message="; ".join(failures[:5]) if failures else None,
            )
        except Exception as exc:  # pragma: no cover - defensive
            self.store.finish_graph_embedding_job(
                job_id,
                status="failed",
                error_message=str(exc),
            )
        finally:
            self._embedding_job_lock.release()

    def reindex_embeddings_sync(
        self,
        *,
        scope: str = "stale",
        limit: int | None = None,
    ) -> dict[str, Any]:
        """Test helper for callers that explicitly need blocking reindex semantics."""
        result = self.reindex_embeddings(scope=scope, limit=limit)
        if not result.get("ok"):
            return result
        job = result["job"]
        while job["status"] in {"pending", "running"}:
            time.sleep(0.01)
            job = self.store.get_graph_embedding_job(job["job_id"]) or job
        return {"ok": job["status"] == "completed", "job": job}

    def search(
        self,
        *,
        query: str,
        top_k: int = 5,
        retriever_id: str = "graph_vector_retriever",
        debug: bool = True,
        **_: Any,
    ) -> dict[str, Any]:
        clean_query = query.strip()
        if not clean_query:
            return {
                "ok": False,
                "code": "EMPTY_GRAPH_QUERY",
                "message": "query must be non-empty",
            }
        if retriever_id not in {"graph_vector_retriever", "graph_node_edge_browser"}:
            return {
                "ok": False,
                "code": "INVALID_GRAPH_RETRIEVER",
                "message": "Graph RAG search supports graph_vector_retriever.",
            }
        if self.embedder is None:
            return {
                "ok": False,
                "code": "GRAPH_EMBEDDING_UNCONFIGURED",
                "query": clean_query,
                "message": self.embedding_config_error
                or "embedding is not configured for Graph RAG",
            }

        bounded_top_k = max(1, min(int(top_k), 20))
        query_vector = self.embedder.embed([clean_query])[0]
        node_hits = self.store.search_node_embeddings(
            query_vector=query_vector.vector,
            model_id=query_vector.model_id,
            top_k=bounded_top_k,
        )
        edge_hits = self.store.search_edge_embeddings(
            query_vector=query_vector.vector,
            model_id=query_vector.model_id,
            top_k=bounded_top_k,
        )
        hits = sorted([*node_hits, *edge_hits], key=lambda hit: hit["score"], reverse=True)[
            :bounded_top_k
        ]
        hit_node_ids = {
            str(hit["node_id"])
            for hit in hits
            if hit.get("hit_type") == "node" and hit.get("node_id")
        }
        hit_edge_ids = {
            str(hit["edge_id"])
            for hit in hits
            if hit.get("hit_type") == "edge" and hit.get("edge_id")
        }
        subgraph = self.store.one_hop_subgraph(
            node_ids=hit_node_ids,
            edge_ids=hit_edge_ids,
            limit=max(20, bounded_top_k * 6),
            current_model_id=query_vector.model_id,
        )
        result = {
            "ok": True,
            "query": clean_query,
            "mode": "graph_vector",
            "retriever_id": "graph_vector_retriever",
            "top_k": bounded_top_k,
            "embedding_model": query_vector.model_id,
            "hits": hits,
            "nodes": subgraph["nodes"],
            "edges": subgraph["edges"],
            "subgraph": subgraph,
            "debug": {
                "node_hit_count": len(node_hits),
                "edge_hit_count": len(edge_hits),
                "returned_hit_count": len(hits),
            }
            if debug
            else {},
        }
        self.store.log_graph_retrieval(
            query=clean_query,
            retriever_id="graph_vector_retriever",
            result=result,
        )
        return result

    def node_embedding_text(self, node: dict[str, Any]) -> str:
        return "\n".join(
            [
                f"name: {node.get('name')}",
                f"type: {node.get('type')}",
                f"source: {node.get('source')}",
                f"properties: {json.dumps(node.get('properties') or {}, ensure_ascii=False, sort_keys=True)}",
            ]
        )

    def _current_model_id(self) -> str | None:
        return self.embedder.model if self.embedder is not None else None

    def edge_embedding_text(self, edge: dict[str, Any]) -> str:
        source_node = self.store.get_node(str(edge.get("source_node_id") or ""))
        target_node = self.store.get_node(str(edge.get("target_node_id") or ""))
        return "\n".join(
            [
                f"source_node: {source_node.get('name') if source_node else edge.get('source_node_id')}",
                f"relation_type: {edge.get('relation_type')}",
                f"target_node: {target_node.get('name') if target_node else edge.get('target_node_id')}",
                f"evidence: {edge.get('evidence') or ''}",
                f"confidence: {edge.get('confidence')}",
                f"source: {edge.get('source')}",
                f"properties: {json.dumps(edge.get('properties') or {}, ensure_ascii=False, sort_keys=True)}",
            ]
        )

    def _parse_nodes_csv(self, text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        rows, errors = self._read_csv_rows(text, CSV_NODE_FIELDS, "nodes_csv")
        nodes: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for line, row in rows:
            node_id = str(row.get("node_id") or "").strip()
            name = str(row.get("name") or "").strip()
            node_type = str(row.get("type") or "").strip()
            properties = self._parse_properties_json(row.get("properties_json"), line, errors)

            for field, value in (
                ("node_id", node_id),
                ("name", name),
                ("type", node_type),
            ):
                if not value:
                    errors.append(_csv_error(line, field, f"{field} is required"))
            if node_id and node_id in seen_ids:
                errors.append(_csv_error(line, "node_id", f"duplicate node_id '{node_id}' in CSV"))
            seen_ids.add(node_id)
            if node_id and name and node_type and properties is not None:
                nodes.append(
                    {
                        "_line": line,
                        "node_id": node_id,
                        "name": name,
                        "type": node_type,
                        "properties": properties,
                    }
                )
        return nodes, errors

    def _parse_edges_csv(self, text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        rows, errors = self._read_csv_rows(text, CSV_EDGE_FIELDS, "edges_csv")
        edges: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for line, row in rows:
            edge_id = str(row.get("edge_id") or "").strip()
            source_node_id = str(row.get("source_node_id") or "").strip()
            target_node_id = str(row.get("target_node_id") or "").strip()
            relation_type = str(row.get("relation_type") or "").strip()
            evidence = str(row.get("evidence") or "").strip()
            confidence = self._parse_confidence(row.get("confidence"), line, errors)
            properties = self._parse_properties_json(row.get("properties_json"), line, errors)

            for field, value in (
                ("edge_id", edge_id),
                ("source_node_id", source_node_id),
                ("target_node_id", target_node_id),
                ("relation_type", relation_type),
            ):
                if not value:
                    errors.append(_csv_error(line, field, f"{field} is required"))
            if edge_id and edge_id in seen_ids:
                errors.append(_csv_error(line, "edge_id", f"duplicate edge_id '{edge_id}' in CSV"))
            seen_ids.add(edge_id)
            if (
                edge_id
                and source_node_id
                and target_node_id
                and relation_type
                and confidence is not None
                and properties is not None
            ):
                edges.append(
                    {
                        "_line": line,
                        "edge_id": edge_id,
                        "source_node_id": source_node_id,
                        "target_node_id": target_node_id,
                        "relation_type": relation_type,
                        "evidence": evidence,
                        "confidence": confidence,
                        "properties": properties,
                    }
                )
        return edges, errors

    def _read_csv_rows(
        self,
        text: str,
        required_fields: tuple[str, ...],
        payload_field: str,
    ) -> tuple[list[tuple[int, dict[str, str]]], list[dict[str, Any]]]:
        if not text.strip():
            return [], []
        stream = io.StringIO(text)
        try:
            reader = csv.DictReader(stream)
            fieldnames = reader.fieldnames or []
            missing = [field for field in required_fields if field not in fieldnames]
            if missing:
                return [], [
                    _csv_error(
                        1,
                        ",".join(missing),
                        f"{payload_field} is missing required column(s): {', '.join(missing)}",
                    )
                ]
            rows = [(index, dict(row)) for index, row in enumerate(reader, start=2)]
            return rows, []
        except csv.Error as exc:
            return [], [_csv_error(1, payload_field, f"invalid CSV: {exc}")]

    def _parse_properties_json(
        self,
        value: str | None,
        line: int,
        errors: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        raw = (value or "").strip()
        if not raw:
            return {}
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(_csv_error(line, "properties_json", f"invalid JSON: {exc.msg}"))
            return None
        if not isinstance(parsed, dict):
            errors.append(_csv_error(line, "properties_json", "properties_json must be a JSON object"))
            return None
        return parsed

    def _parse_confidence(
        self,
        value: str | None,
        line: int,
        errors: list[dict[str, Any]],
    ) -> float | None:
        raw = (value or "").strip()
        if not raw:
            errors.append(_csv_error(line, "confidence", "confidence is required"))
            return None
        try:
            parsed = float(raw)
        except ValueError:
            errors.append(_csv_error(line, "confidence", "confidence must be a number"))
            return None
        if parsed < 0 or parsed > 1:
            errors.append(_csv_error(line, "confidence", "confidence must be between 0 and 1"))
            return None
        return parsed


@lru_cache(maxsize=1)
def build_default_graph_rag_service() -> GraphRagService:
    config = GraphRagRuntimeConfig.from_env()
    rag_config = RagRuntimeConfig.from_env()
    embedder: OpenAICompatibleEmbedder | None = None
    embedding_config_error: str | None = None
    if rag_config.has_embedding_config:
        try:
            embedder = OpenAICompatibleEmbedder(
                api_base=rag_config.embedding_api_base or "",
                api_key=rag_config.embedding_api_key or "",
                model=rag_config.embedding_model or "",
                timeout_seconds=rag_config.embedding_timeout_seconds,
            )
        except EmbeddingConfigurationError as exc:
            embedding_config_error = str(exc)
    else:
        embedding_config_error = (
            "VECCORE_EMBEDDING_API_BASE, VECCORE_EMBEDDING_API_KEY, "
            "and VECCORE_EMBEDDING_MODEL are required for Graph RAG embeddings"
        )
    return GraphRagService(
        SQLiteGraphRagStore(config.db_path),
        embedder=embedder,
        embedding_config_error=embedding_config_error,
    )


class GraphEmbedder(Protocol):
    model: str

    def health(self) -> dict[str, object]:
        ...

    def embed(self, texts: list[str]) -> list[EmbeddingVector]:
        ...
