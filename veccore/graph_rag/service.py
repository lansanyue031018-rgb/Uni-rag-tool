"""Graph RAG service facade."""

from __future__ import annotations

import csv
import io
import json
from functools import lru_cache
from typing import Any

from .config import GraphRagRuntimeConfig
from .store import SQLiteGraphRagStore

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
    def __init__(self, store: SQLiteGraphRagStore) -> None:
        self.store = store

    def close(self) -> None:
        self.store.close()

    def health(self) -> dict[str, Any]:
        store_health = self.store.health()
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
                    "status": "coming_soon",
                },
                "view": {
                    "id": "graph_knowledge_view",
                    "status": "coming_soon",
                },
            },
            "store": store_health,
            "message": (
                "Graph RAG Phase 1 supports structured import only; "
                "LLM extraction and graph vector retrieval are coming soon."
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
        return self.store.list_nodes(limit=limit, offset=offset)

    def list_edges(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        return self.store.list_edges(limit=limit, offset=offset)

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        return self.store.get_node(node_id)

    def get_node_neighbors(
        self,
        node_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any] | None:
        return self.store.get_node_neighbors(node_id, limit=limit, offset=offset)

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
    return GraphRagService(SQLiteGraphRagStore(config.db_path))
