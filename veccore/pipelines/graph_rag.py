"""Graph RAG stage bindings."""

from __future__ import annotations

from typing import Any


def import_structured(service: Any, context: Any | None = None, **payload: Any) -> dict[str, object]:
    payload.pop("surface", None)
    payload.pop("import_type", None)
    return service.import_structured(**payload)


def import_csv(service: Any, context: Any | None = None, **payload: Any) -> dict[str, object]:
    payload.pop("surface", None)
    payload.pop("import_type", None)
    return service.import_csv(**payload)


def structured_table_no_segmentation(payload: dict[str, object]) -> dict[str, object]:
    return {"ok": True, "segments": [payload], "segmenter_id": "structured_table_no_segmentation"}


def extract_graph_later_placeholder(*_: Any, **__: Any) -> dict[str, object]:
    return {
        "ok": False,
        "code": "COMING_SOON",
        "module_id": "graph_extractor_llm",
        "message": "LLM graph extraction is not implemented yet.",
    }


def graph_node_edge_embedding_placeholder(*_: Any, **__: Any) -> dict[str, object]:
    return {
        "ok": False,
        "code": "COMING_SOON",
        "module_id": "graph_node_edge_embedding",
        "message": "Graph node and edge embeddings are not implemented yet.",
    }


def store_graph(service: Any, context: Any | None = None, **payload: Any) -> dict[str, object]:
    payload.pop("surface", None)
    action = str(payload.pop("action", "import"))
    if action == "nodes":
        return service.list_nodes(**payload)
    if action == "edges":
        return service.list_edges(**payload)
    if action == "node":
        node_id = str(payload.get("node_id") or "")
        node = service.get_node(node_id)
        if node is None:
            return {
                "ok": False,
                "code": "GRAPH_NODE_NOT_FOUND",
                "message": f"Graph node '{node_id}' was not found.",
            }
        return {"ok": True, "node": node}
    if action == "nodes_edges":
        limit = int(payload.get("limit", 50))
        offset = int(payload.get("offset", 0))
        return {
            "ok": True,
            "mode": "node_edge_management",
            "nodes": service.list_nodes(limit=limit, offset=offset),
            "edges": service.list_edges(limit=limit, offset=offset),
        }
    return service.import_structured(**payload)


def browse_graph(service: Any, context: Any | None = None, **payload: Any) -> dict[str, object] | None:
    payload.pop("surface", None)
    node_id = str(payload.get("node_id") or "")
    return service.get_node_neighbors(node_id)


def search_graph_later_placeholder(*_: Any, **__: Any) -> dict[str, object]:
    return {
        "ok": False,
        "code": "COMING_SOON",
        "module_id": "graph_vector_retriever",
        "message": "Graph vector retrieval is not implemented yet.",
    }


def rerank_graph_passthrough(results: list[dict[str, object]]) -> list[dict[str, object]]:
    return results


def visualize_graph(service: Any, context: Any | None = None, **payload: Any) -> dict[str, object] | None:
    payload.pop("surface", None)
    node_id = str(payload.get("node_id") or "")
    if node_id:
        neighbors = service.get_node_neighbors(node_id)
        if neighbors is None:
            return {
                "ok": False,
                "code": "GRAPH_NODE_NOT_FOUND",
                "message": f"Graph node '{node_id}' was not found.",
            }
        return neighbors
    limit = int(payload.get("limit", 50))
    offset = int(payload.get("offset", 0))
    return {
        "ok": True,
        "mode": "graph_knowledge_view",
        "health": service.health(),
        "nodes": service.list_nodes(limit=limit, offset=offset),
        "edges": service.list_edges(limit=limit, offset=offset),
    }


def graph_eval_later_placeholder(*_: Any, **__: Any) -> dict[str, object]:
    return {
        "ok": False,
        "code": "COMING_SOON",
        "module_id": "graph_basic_eval",
        "message": "Graph RAG eval is not implemented yet.",
    }
