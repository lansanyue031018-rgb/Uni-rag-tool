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


def import_wordbook_json(
    service: Any,
    context: Any | None = None,
    **payload: Any,
) -> dict[str, object]:
    payload.pop("surface", None)
    payload.pop("import_type", None)
    return service.import_wordbook_json(**payload)


def structured_table_no_segmentation(payload: dict[str, object]) -> dict[str, object]:
    return {"ok": True, "segments": [payload], "segmenter_id": "structured_table_no_segmentation"}


def extract_graph_later_placeholder(*_: Any, **__: Any) -> dict[str, object]:
    return {
        "ok": False,
        "code": "COMING_SOON",
        "module_id": "graph_extractor_llm",
        "message": "LLM graph extraction is not implemented yet.",
    }


def embed_graph_nodes_edges(
    service: Any,
    context: Any | None = None,
    **payload: Any,
) -> dict[str, object]:
    payload.pop("surface", None)
    payload.pop("action", None)
    return service.reindex_embeddings(**payload)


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
    if action == "update_node":
        node_id = str(payload.pop("node_id", "") or "")
        node = service.update_node(node_id, **payload)
        if node is None:
            return {
                "ok": False,
                "code": "GRAPH_NODE_NOT_FOUND",
                "message": f"Graph node '{node_id}' was not found.",
            }
        return {"ok": True, "node": node}
    if action == "delete_node":
        node_id = str(payload.get("node_id") or "")
        result = service.delete_node(node_id)
        if result is None:
            return {
                "ok": False,
                "code": "GRAPH_NODE_NOT_FOUND",
                "message": f"Graph node '{node_id}' was not found.",
            }
        return result
    if action == "edge":
        edge_id = str(payload.get("edge_id") or "")
        edge = service.get_edge_detail(edge_id)
        if edge is None:
            return {
                "ok": False,
                "code": "GRAPH_EDGE_NOT_FOUND",
                "message": f"Graph edge '{edge_id}' was not found.",
            }
        return edge
    if action == "update_edge":
        edge_id = str(payload.pop("edge_id", "") or "")
        edge = service.update_edge(edge_id, **payload)
        if edge is None:
            return {
                "ok": False,
                "code": "GRAPH_EDGE_NOT_FOUND",
                "message": f"Graph edge '{edge_id}' was not found.",
            }
        return {"ok": True, "edge": edge}
    if action == "delete_edge":
        edge_id = str(payload.get("edge_id") or "")
        result = service.delete_edge(edge_id)
        if result is None:
            return {
                "ok": False,
                "code": "GRAPH_EDGE_NOT_FOUND",
                "message": f"Graph edge '{edge_id}' was not found.",
            }
        return result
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


def search_graph(service: Any, context: Any | None = None, **payload: Any) -> dict[str, object]:
    payload.pop("surface", None)
    return service.search(**payload)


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
