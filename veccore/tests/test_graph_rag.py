from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from veccore.console_api.graph_rag import create_graph_rag_router
from veccore.console_api.rag import create_rag_router
from veccore.graph_rag.service import GraphRagService
from veccore.graph_rag.store import SQLiteGraphRagStore
from veccore.rag.service import RagService
from veccore.tests.test_rag_runtime import FakeEmbedder
from veccore.vectorstores.sqlite_blob import SQLiteBlobVectorStore

NODES_CSV = """node_id,name,type,properties_json
person_ada,Ada,person,"{""role"":""builder""}"
project_unirag,UniRAG,project,"{""stage"":""phase-2""}"
"""

EDGES_CSV = """edge_id,source_node_id,target_node_id,relation_type,evidence,confidence,properties_json
edge_ada_unirag,person_ada,project_unirag,builds,Ada builds UniRAG.,0.9,"{""source"":""unit-test""}"
"""

WORDBOOK_JSON = {
    "source_app": "wordbook-unit-test",
    "wordbook": {"id": "wb_demo", "name": "Demo Wordbook"},
    "units": [
        {
            "id": "unit_001",
            "name": "Unit 1",
            "entries": [
                {
                    "entry_id": "entry_abandon",
                    "word": "abandon",
                    "hidden_word": "a____on",
                    "part_of_speech": "verb",
                    "senses": ["to leave behind", "to give up"],
                    "extra_meanings": ["with complete lack of restraint"],
                    "examples": [
                        {
                            "text": "He abandoned the plan.",
                            "translation": "He gave up the plan.",
                        }
                    ],
                    "tags": ["core", "verb"],
                }
            ],
        }
    ],
}

LINKLINK_EXPORT_JSON = {
    "exportVersion": "unit-test",
    "dictionary": {
        "dictName": "Command Tips",
        "words": [
            {
                "word": "unirag",
                "linkKey": "main-link-1",
                "definition": (
                    '<p>Use <span data-link-word-key="hidden-link-1" '
                    'data-link-display-text="sqlite mcp" '
                    'data-link-scope="linkplus-hidden">sqlite mcp</span>.</p>'
                ),
                "example": (
                    '<p><span data-extra-word="self build" '
                    'data-extra-def="<b>local notes</b>">self build</span></p>'
                ),
            }
        ],
    },
    "linkedHiddenDictionaries": [
        {
            "dictName": "Command Tips Hidden",
            "hiddenKind": "linklink_plus",
            "words": [
                {
                    "word": "sqlite mcp",
                    "linkKey": "hidden-link-1",
                    "definition": (
                        '<p>See <span data-link-word-key="hidden-link-2" '
                        'data-link-display-text="vector table" '
                        'data-link-scope="linkplus-hidden">vector table</span>.</p>'
                    ),
                },
                {
                    "word": "vector table",
                    "linkKey": "hidden-link-2",
                    "definition": "<p>Stores graph vectors.</p>",
                },
            ],
        }
    ],
}


def wait_for_graph_job(service: GraphRagService, job_id: str) -> dict[str, object]:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        job = service.store.get_graph_embedding_job(job_id)
        if job and job["status"] not in {"pending", "running"}:
            return job
        time.sleep(0.02)
    raise AssertionError(f"graph embedding job did not finish: {job_id}")


class GraphRagApiTests(unittest.TestCase):
    def build_graph_service(self, tmpdir: str) -> GraphRagService:
        return GraphRagService(
            SQLiteGraphRagStore(str(Path(tmpdir) / "graph-rag.db"))
        )

    def build_embedded_graph_service(self, tmpdir: str) -> GraphRagService:
        return GraphRagService(
            SQLiteGraphRagStore(str(Path(tmpdir) / "graph-rag.db")),
            embedder=FakeEmbedder(),
        )

    def test_empty_graph_db_initializes_and_reports_health(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                health = service.health()

                self.assertEqual("ok", health["status"])
                self.assertEqual("graph_rag_store_sqlite", health["store"]["store_id"])
                self.assertTrue(str(health["store"]["db_path"]).endswith("graph-rag.db"))
                self.assertEqual(0, health["store"]["counts"]["nodes"])
                self.assertEqual(0, health["store"]["counts"]["edges"])
                self.assertEqual("coming_soon", health["modules"]["extractor"]["status"])
                self.assertEqual("experimental", health["modules"]["retriever"]["status"])
                self.assertEqual("unconfigured", health["modules"]["embedding"]["status"])
            finally:
                service.close()

    def test_structured_import_writes_nodes_edges_and_job(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                imported = service.import_structured(
                    source="unit-test",
                    nodes=[
                        {
                            "node_id": "node_alpha",
                            "name": "Alpha",
                            "type": "concept",
                            "properties": {"alias": "A"},
                        },
                        {
                            "node_id": "node_beta",
                            "name": "Beta",
                            "type": "concept",
                        },
                    ],
                    edges=[
                        {
                            "edge_id": "edge_alpha_beta",
                            "source_node_id": "node_alpha",
                            "target_node_id": "node_beta",
                            "relation_type": "relates_to",
                            "evidence": "Alpha relates to Beta.",
                            "confidence": 0.8,
                        }
                    ],
                )
                nodes = service.list_nodes()
                edges = service.list_edges()

                self.assertTrue(imported["ok"])
                self.assertEqual("completed", imported["job"]["status"])
                self.assertEqual(2, imported["job"]["node_count"])
                self.assertEqual(1, imported["job"]["edge_count"])
                self.assertEqual(2, nodes["count"])
                self.assertEqual(1, edges["count"])
                self.assertEqual(
                    {"node_alpha", "node_beta"},
                    {node["node_id"] for node in nodes["nodes"]},
                )
                self.assertEqual("relates_to", edges["edges"][0]["relation_type"])
                self.assertEqual(0.8, edges["edges"][0]["confidence"])
                self.assertEqual(2, service.health()["store"]["counts"]["nodes"])
                self.assertEqual(1, service.health()["store"]["counts"]["edges"])
            finally:
                service.close()

    def test_failed_structured_import_records_failed_job(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                with self.assertRaisesRegex(ValueError, "must reference existing nodes"):
                    service.import_structured(
                        source="unit-test-failure",
                        nodes=[],
                        edges=[
                            {
                                "edge_id": "bad_edge",
                                "source_node_id": "missing_a",
                                "target_node_id": "missing_b",
                                "relation_type": "missing_relation",
                            }
                        ],
                    )
                row = service.store._conn.execute(
                    """
                    SELECT status, edge_count, error_message
                    FROM graph_import_jobs
                    WHERE source = ?
                    ORDER BY created_at DESC
                    LIMIT 1
                    """,
                    ("unit-test-failure",),
                ).fetchone()

                self.assertIsNotNone(row)
                self.assertEqual("failed", row["status"])
                self.assertEqual(0, row["edge_count"])
                self.assertIn("must reference existing nodes", row["error_message"])
            finally:
                service.close()

    def test_csv_import_writes_nodes_edges_and_reports_insert_update(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                imported = service.import_csv(
                    source="csv-unit-test",
                    nodes_csv=NODES_CSV,
                    edges_csv=EDGES_CSV,
                )
                updated = service.import_csv(
                    source="csv-unit-test",
                    nodes_csv=NODES_CSV.replace("Ada,person", "Ada Updated,person"),
                    edges_csv=EDGES_CSV,
                )

                self.assertTrue(imported["ok"])
                self.assertFalse(imported["partial"])
                self.assertEqual(2, imported["report"]["nodes"]["inserted"])
                self.assertEqual(1, imported["report"]["edges"]["inserted"])
                self.assertEqual([], imported["errors"])
                self.assertEqual("completed", imported["job"]["status"])
                self.assertEqual(2, service.list_nodes()["count"])
                self.assertEqual(1, service.list_edges()["count"])
                self.assertTrue(updated["ok"])
                self.assertEqual(0, updated["report"]["nodes"]["inserted"])
                self.assertEqual(2, updated["report"]["nodes"]["updated"])
                self.assertEqual("Ada Updated", service.get_node("person_ada")["name"])
            finally:
                service.close()

    def test_wordbook_json_import_writes_generic_graph_nodes_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                imported = service.import_wordbook_json(
                    payload=WORDBOOK_JSON,
                    source="wordbook-json-test",
                )
                nodes = service.list_nodes(limit=50)
                edges = service.list_edges(limit=50)

                self.assertTrue(imported["ok"])
                self.assertEqual("wordbook_json_parser", imported["parser_id"])
                self.assertEqual("completed", imported["job"]["status"])
                self.assertEqual(11, imported["job"]["node_count"])
                self.assertEqual(10, imported["job"]["edge_count"])
                self.assertEqual(11, nodes["count"])
                self.assertEqual(10, edges["count"])
                self.assertEqual(
                    {
                        "Wordbook",
                        "Unit",
                        "WordEntry",
                        "Word",
                        "HiddenWord",
                        "Sense",
                        "ExtraMeaning",
                        "Example",
                        "Tag",
                    },
                    {node["type"] for node in nodes["nodes"]},
                )
                self.assertIn(
                    "has_hidden_word",
                    {edge["relation_type"] for edge in edges["edges"]},
                )
                self.assertTrue(
                    all(node["properties"].get("domain") == "wordbook" for node in nodes["nodes"])
                )
                self.assertTrue(
                    any(
                        str(node["properties"].get("virtual_path", "")).endswith("/abandon")
                        for node in nodes["nodes"]
                    )
                )
            finally:
                service.close()

    def test_linklink_export_import_uses_link_keys_and_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                imported = service.import_wordbook_json(
                    payload=LINKLINK_EXPORT_JSON,
                    source="linklink-export-test",
                )
                nodes = service.list_nodes(limit=50)
                edges = service.list_edges(limit=50)

                self.assertTrue(imported["ok"])
                self.assertEqual("wordbook_json_parser", imported["parser_id"])
                self.assertEqual(6, imported["job"]["node_count"])
                self.assertEqual(7, imported["job"]["edge_count"])
                self.assertEqual(
                    {
                        "Dictionary",
                        "HiddenDictionary",
                        "WordEntry",
                        "ExtraMeaning",
                    },
                    {node["type"] for node in nodes["nodes"]},
                )
                entry_nodes = {
                    node["properties"].get("linkKey"): node
                    for node in nodes["nodes"]
                    if node["type"] == "WordEntry"
                }
                self.assertEqual(
                    {"main-link-1", "hidden-link-1", "hidden-link-2"},
                    set(entry_nodes),
                )
                self.assertTrue(entry_nodes["hidden-link-1"]["properties"]["is_hidden_entry"])
                link_edges = [
                    edge for edge in edges["edges"] if edge["relation_type"] == "linklink_plus"
                ]
                self.assertEqual(2, len(link_edges))
                self.assertTrue(
                    any(
                        edge["properties"].get("from_link_key") == "main-link-1"
                        and edge["properties"].get("to_link_key") == "hidden-link-1"
                        and edge["properties"].get("edge_label") == "sqlite mcp"
                        for edge in link_edges
                    )
                )
                self.assertTrue(
                    any(
                        edge["properties"].get("from_link_key") == "hidden-link-1"
                        and edge["properties"].get("to_link_key") == "hidden-link-2"
                        and edge["properties"].get("edge_label") == "vector table"
                        for edge in link_edges
                    )
                )
                self.assertIn(
                    "has_extra_meaning",
                    {edge["relation_type"] for edge in edges["edges"]},
                )
            finally:
                service.close()

    def test_csv_import_missing_required_column_fails_without_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                result = service.import_csv(
                    source="bad-csv",
                    nodes_csv="node_id,name,properties_json\nnode_a,A,{}\n",
                    edges_csv="",
                )

                self.assertFalse(result["ok"])
                self.assertFalse(result["partial"])
                self.assertEqual("failed", result["job"]["status"])
                self.assertEqual(1, result["errors"][0]["line"])
                self.assertIn("type", result["errors"][0]["field"])
                self.assertEqual(0, service.list_nodes()["count"])
            finally:
                service.close()

    def test_csv_import_invalid_properties_json_fails_without_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                result = service.import_csv(
                    source="bad-json",
                    nodes_csv=(
                        "node_id,name,type,properties_json\n"
                        "node_a,A,concept,{bad json}\n"
                    ),
                    edges_csv="",
                )

                self.assertFalse(result["ok"])
                self.assertEqual("properties_json", result["errors"][0]["field"])
                self.assertEqual(0, service.list_nodes()["count"])
            finally:
                service.close()

    def test_csv_import_confidence_out_of_range_fails_without_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                result = service.import_csv(
                    source="bad-confidence",
                    nodes_csv=NODES_CSV,
                    edges_csv=EDGES_CSV.replace(",0.9,", ",1.2,"),
                )

                self.assertFalse(result["ok"])
                self.assertEqual("confidence", result["errors"][0]["field"])
                self.assertEqual(0, service.list_nodes()["count"])
                self.assertEqual(0, service.list_edges()["count"])
            finally:
                service.close()

    def test_csv_import_missing_edge_reference_fails_without_writes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                result = service.import_csv(
                    source="bad-reference",
                    nodes_csv=NODES_CSV.replace(
                        "project_unirag,UniRAG,project,\"{\"\"stage\"\":\"\"phase-2\"\"}\"\n",
                        "",
                    ),
                    edges_csv=EDGES_CSV,
                )

                self.assertFalse(result["ok"])
                self.assertEqual("target_node_id", result["errors"][0]["field"])
                self.assertEqual(0, service.list_nodes()["count"])
            finally:
                service.close()

    def test_nodes_and_edges_lists_clamp_pagination_bounds(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                service.import_structured(
                    source="pagination-test",
                    nodes=[
                        {"node_id": "node_a", "name": "A"},
                        {"node_id": "node_b", "name": "B"},
                    ],
                    edges=[
                        {
                            "edge_id": "edge_a_b",
                            "source_node_id": "node_a",
                            "target_node_id": "node_b",
                            "relation_type": "relates_to",
                        }
                    ],
                )

                nodes = service.list_nodes(limit=1000, offset=-50)
                edges = service.list_edges(limit=0, offset=-1)

                self.assertEqual(200, nodes["limit"])
                self.assertEqual(0, nodes["offset"])
                self.assertEqual(2, nodes["count"])
                self.assertEqual(1, edges["limit"])
                self.assertEqual(0, edges["offset"])
                self.assertEqual(1, edges["count"])
            finally:
                service.close()

    def test_graph_node_edge_admin_updates_and_deletes_with_embeddings(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_embedded_graph_service(tmpdir)
            try:
                service.import_structured(
                    source="admin-test",
                    nodes=[
                        {"node_id": "node_a", "name": "Alpha", "type": "concept"},
                        {"node_id": "node_b", "name": "Beta", "type": "concept"},
                    ],
                    edges=[
                        {
                            "edge_id": "edge_a_b",
                            "source_node_id": "node_a",
                            "target_node_id": "node_b",
                            "relation_type": "relates_to",
                            "evidence": "Alpha relates to Beta.",
                        }
                    ],
                )
                embedded = service.reindex_embeddings_sync(scope="all")
                self.assertTrue(embedded["ok"])
                self.assertEqual(
                    "embedded",
                    service.get_node("node_a")["embedding_status"]["status"],
                )
                self.assertEqual(
                    "embedded",
                    service.get_edge("edge_a_b")["embedding_status"]["status"],
                )

                updated_node = service.update_node(
                    "node_a",
                    name="Alpha Updated",
                    type="topic",
                    properties={"edited": True},
                )
                updated_edge = service.update_edge(
                    "edge_a_b",
                    relation_type="supports",
                    evidence="Alpha supports Beta.",
                    confidence=0.7,
                    properties={"edited": True},
                )

                self.assertIsNotNone(updated_node)
                self.assertEqual("Alpha Updated", updated_node["name"])
                self.assertEqual("topic", updated_node["type"])
                self.assertEqual("stale", updated_node["embedding_status"]["status"])
                self.assertIsNotNone(updated_edge)
                self.assertEqual("supports", updated_edge["relation_type"])
                self.assertEqual(0.7, updated_edge["confidence"])
                self.assertEqual("stale", updated_edge["embedding_status"]["status"])

                deleted = service.delete_node("node_a")

                self.assertTrue(deleted["ok"])
                self.assertEqual(1, deleted["deleted_edge_count"])
                self.assertIsNone(service.get_node("node_a"))
                self.assertIsNone(service.get_edge("edge_a_b"))
                self.assertEqual(1, service.health()["store"]["counts"]["nodes"])
                self.assertEqual(0, service.health()["store"]["counts"]["edges"])
            finally:
                service.close()

    def test_get_node_and_neighbors_returns_one_hop_graph(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                service.import_csv(
                    source="neighbors-test",
                    nodes_csv=NODES_CSV
                    + 'concept_graph,Graph RAG,concept,"{""kind"":""concept""}"\n',
                    edges_csv=EDGES_CSV
                    + 'edge_graph_ada,concept_graph,person_ada,informs,Graph informs Ada.,0.7,"{}"\n',
                )

                node = service.get_node("person_ada")
                neighbors = service.get_node_neighbors("person_ada", limit=10)

                self.assertIsNotNone(node)
                self.assertEqual("Ada", node["name"])
                self.assertIsNotNone(neighbors)
                self.assertEqual("person_ada", neighbors["center"]["node_id"])
                self.assertEqual(1, neighbors["count"]["incoming_edges"])
                self.assertEqual(1, neighbors["count"]["outgoing_edges"])
                self.assertEqual(
                    {"concept_graph", "project_unirag"},
                    {node["node_id"] for node in neighbors["neighbor_nodes"]},
                )
            finally:
                service.close()

    def test_graph_rag_api_exposes_health_import_nodes_and_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                app = FastAPI()
                app.include_router(create_graph_rag_router(lambda: service))
                client = TestClient(app)

                health = client.get("/api/graph-rag/health")
                imported = client.post(
                    "/api/graph-rag/import/structured",
                    json={
                        "source": "api-test",
                        "nodes": [
                            {"node_id": "person_1", "name": "Ada", "type": "person"},
                            {"node_id": "project_1", "name": "UniRAG", "type": "project"},
                        ],
                        "edges": [
                            {
                                "edge_id": "edge_1",
                                "source_node_id": "person_1",
                                "target_node_id": "project_1",
                                "relation_type": "builds",
                                "evidence": "Ada builds UniRAG.",
                                "confidence": 0.9,
                            }
                        ],
                    },
                )
                nodes = client.get("/api/graph-rag/nodes")
                edges = client.get("/api/graph-rag/edges")

                self.assertEqual(200, health.status_code)
                self.assertEqual(200, imported.status_code)
                self.assertTrue(imported.json()["ok"])
                self.assertEqual(2, nodes.json()["count"])
                self.assertEqual(1, edges.json()["count"])
                self.assertEqual("builds", edges.json()["edges"][0]["relation_type"])
            finally:
                service.close()

    def test_graph_rag_api_updates_and_deletes_nodes_and_edges(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                service.import_structured(
                    source="api-admin-test",
                    nodes=[
                        {"node_id": "node_a", "name": "Alpha", "type": "concept"},
                        {"node_id": "node_b", "name": "Beta", "type": "concept"},
                    ],
                    edges=[
                        {
                            "edge_id": "edge_a_b",
                            "source_node_id": "node_a",
                            "target_node_id": "node_b",
                            "relation_type": "relates_to",
                        }
                    ],
                )
                app = FastAPI()
                app.include_router(create_graph_rag_router(lambda: service))
                client = TestClient(app)

                node_patch = client.patch(
                    "/api/graph-rag/nodes/node_a",
                    json={"name": "Alpha Updated", "type": "topic", "properties": {"x": 1}},
                )
                edge_patch = client.patch(
                    "/api/graph-rag/edges/edge_a_b",
                    json={"relation_type": "supports", "evidence": "A supports B."},
                )
                edge_delete = client.delete("/api/graph-rag/edges/edge_a_b")
                node_delete = client.delete("/api/graph-rag/nodes/node_a")

                self.assertEqual(200, node_patch.status_code)
                self.assertEqual("Alpha Updated", node_patch.json()["node"]["name"])
                self.assertEqual(200, edge_patch.status_code)
                self.assertEqual("supports", edge_patch.json()["edge"]["relation_type"])
                self.assertEqual(200, edge_delete.status_code)
                self.assertEqual("edge_a_b", edge_delete.json()["deleted_edge_id"])
                self.assertEqual(200, node_delete.status_code)
                self.assertEqual(0, node_delete.json()["deleted_edge_count"])
                self.assertIsNone(service.get_node("node_a"))
                self.assertEqual(1, service.list_nodes()["count"])
                self.assertEqual(0, service.list_edges()["count"])
            finally:
                service.close()

    def test_graph_rag_api_exposes_csv_import_node_detail_and_neighbors(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_graph_service(tmpdir)
            try:
                app = FastAPI()
                app.include_router(create_graph_rag_router(lambda: service))
                client = TestClient(app)

                imported = client.post(
                    "/api/graph-rag/import/csv",
                    json={
                        "source": "api-csv-test",
                        "nodes_csv": NODES_CSV,
                        "edges_csv": EDGES_CSV,
                    },
                )
                node = client.get("/api/graph-rag/nodes/person_ada")
                neighbors = client.get("/api/graph-rag/nodes/person_ada/neighbors")
                missing = client.get("/api/graph-rag/nodes/missing_node")

                self.assertEqual(200, imported.status_code)
                self.assertTrue(imported.json()["ok"])
                self.assertEqual(2, imported.json()["report"]["nodes"]["inserted"])
                self.assertEqual(200, node.status_code)
                self.assertEqual("Ada", node.json()["node"]["name"])
                self.assertEqual(200, neighbors.status_code)
                self.assertEqual(1, neighbors.json()["count"]["outgoing_edges"])
                self.assertEqual("project_unirag", neighbors.json()["neighbor_nodes"][0]["node_id"])
                self.assertEqual(404, missing.status_code)
            finally:
                service.close()

    def test_graph_embeddings_and_search_return_one_hop_subgraph(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_embedded_graph_service(tmpdir)
            try:
                service.import_structured(
                    source="graph-search-test",
                    nodes=[
                        {
                            "node_id": "node_sqlite",
                            "name": "SQLite Graph Store",
                            "type": "database",
                            "properties": {"keyword": "sqlite"},
                        },
                        {
                            "node_id": "node_unirag",
                            "name": "UniRAG",
                            "type": "project",
                        },
                    ],
                    edges=[
                        {
                            "edge_id": "edge_store_unirag",
                            "source_node_id": "node_sqlite",
                            "target_node_id": "node_unirag",
                            "relation_type": "stores",
                            "evidence": "SQLite stores graph nodes and edges.",
                            "confidence": 0.91,
                        }
                    ],
                )

                before_nodes = service.list_nodes()
                before_edges = service.list_edges()
                self.assertEqual(
                    "missing_current_model",
                    before_nodes["nodes"][0]["embedding_status"]["status"],
                )
                self.assertEqual(
                    "missing_current_model",
                    before_edges["edges"][0]["embedding_status"]["status"],
                )

                reindex = service.reindex_embeddings(scope="all")
                job = wait_for_graph_job(service, reindex["job"]["job_id"])
                search = service.search(query="sqlite", top_k=3)
                after_nodes = service.list_nodes()
                after_edges = service.list_edges()

                self.assertTrue(reindex["ok"])
                self.assertEqual("completed", job["status"])
                self.assertEqual(2, job["processed_nodes"])
                self.assertEqual(1, job["processed_edges"])
                self.assertEqual(2, service.health()["store"]["counts"]["node_embeddings"])
                self.assertEqual(1, service.health()["store"]["counts"]["edge_embeddings"])
                self.assertEqual(
                    "embedded",
                    after_nodes["nodes"][0]["embedding_status"]["status"],
                )
                self.assertFalse(
                    after_nodes["nodes"][0]["embedding_status"]["missing_current_model"]
                )
                self.assertEqual(1, after_edges["edges"][0]["embedding_status"]["embedded_count"])
                self.assertTrue(search["ok"])
                self.assertEqual("graph_vector_retriever", search["retriever_id"])
                self.assertGreaterEqual(len(search["hits"]), 1)
                self.assertIn("nodes", search["subgraph"])
                self.assertIn("edges", search["subgraph"])
                self.assertIn(
                    "node_sqlite",
                    {node["node_id"] for node in search["subgraph"]["nodes"]},
                )
                self.assertIn(
                    "edge_store_unirag",
                    {edge["edge_id"] for edge in search["subgraph"]["edges"]},
                )

                service.import_structured(
                    source="graph-search-test-update",
                    nodes=[
                        {
                            "node_id": "node_sqlite",
                            "name": "SQLite Graph Store Updated",
                            "type": "database",
                        }
                    ],
                    edges=[],
                )
                stale_node = service.get_node("node_sqlite")
                self.assertIsNotNone(stale_node)
                self.assertEqual("stale", stale_node["embedding_status"]["status"])
            finally:
                service.close()

    def test_graph_rag_api_exposes_edge_detail_reindex_and_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = self.build_embedded_graph_service(tmpdir)
            try:
                service.import_csv(
                    source="api-embedding-test",
                    nodes_csv=NODES_CSV,
                    edges_csv=EDGES_CSV,
                )
                app = FastAPI()
                app.include_router(create_graph_rag_router(lambda: service))
                client = TestClient(app)

                reindex = client.post(
                    "/api/graph-rag/embeddings/reindex",
                    json={"scope": "all"},
                )

                self.assertEqual(200, reindex.status_code)
                self.assertTrue(reindex.json()["ok"])
                wait_for_graph_job(service, reindex.json()["job"]["job_id"])
                jobs = client.get("/api/graph-rag/embeddings/jobs")
                search = client.post(
                    "/api/graph-rag/search",
                    json={"query": "Ada", "top_k": 2},
                )
                edge = client.get("/api/graph-rag/edges/edge_ada_unirag")
                self.assertEqual(200, jobs.status_code)
                self.assertEqual("completed", jobs.json()["jobs"][0]["status"])
                self.assertEqual(200, search.status_code)
                self.assertTrue(search.json()["ok"])
                self.assertEqual("graph_vector", search.json()["mode"])
                self.assertIn("nodes", search.json())
                self.assertIn("edges", search.json())
                self.assertEqual(200, edge.status_code)
                self.assertEqual("edge_ada_unirag", edge.json()["edge"]["edge_id"])
                self.assertEqual("person_ada", edge.json()["source_node"]["node_id"])
                self.assertEqual("embedded", edge.json()["edge"]["embedding_status"]["status"])
                self.assertEqual(1, edge.json()["edge"]["embedding_status"]["embedded_count"])
                self.assertEqual(1, len(edge.json()["embeddings"]))
            finally:
                service.close()

    def test_invalid_graph_import_does_not_break_rag_health_or_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            graph_service = self.build_graph_service(tmpdir)
            rag_service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "rag.db")),
                embedder=FakeEmbedder(),
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
            )
            try:
                rag_service.ingest_demo(texts=["alpha ordinary rag remains available"])

                app = FastAPI()
                app.include_router(create_graph_rag_router(lambda: graph_service))
                app.include_router(create_rag_router(lambda: rag_service))
                client = TestClient(app, raise_server_exceptions=False)

                invalid = client.post(
                    "/api/graph-rag/import/structured",
                    json={
                        "nodes": [],
                        "edges": [
                            {
                                "source_node_id": "missing_a",
                                "target_node_id": "missing_b",
                                "relation_type": "missing_relation",
                            }
                        ],
                    },
                )
                rag_health = client.get("/api/rag/health")
                rag_search = client.post(
                    "/api/search/test",
                    json={"query": "ordinary rag", "top_k": 1},
                )

                self.assertEqual(400, invalid.status_code)
                self.assertEqual("INVALID_GRAPH_IMPORT", invalid.json()["detail"]["code"])
                self.assertEqual(200, rag_health.status_code)
                self.assertEqual("ok", rag_health.json()["status"])
                self.assertEqual(200, rag_search.status_code)
                self.assertTrue(rag_search.json()["results"])
            finally:
                graph_service.close()
                rag_service.close()

    def test_invalid_graph_csv_import_does_not_break_rag_health_or_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            graph_service = self.build_graph_service(tmpdir)
            rag_service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "rag.db")),
                embedder=FakeEmbedder(),
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
            )
            try:
                rag_service.ingest_demo(texts=["ordinary rag survives graph csv failure"])

                app = FastAPI()
                app.include_router(create_graph_rag_router(lambda: graph_service))
                app.include_router(create_rag_router(lambda: rag_service))
                client = TestClient(app, raise_server_exceptions=False)

                invalid = client.post(
                    "/api/graph-rag/import/csv",
                    json={
                        "nodes_csv": NODES_CSV,
                        "edges_csv": EDGES_CSV.replace("project_unirag", "missing_node"),
                    },
                )
                rag_health = client.get("/api/rag/health")
                rag_search = client.post(
                    "/api/search/test",
                    json={"query": "ordinary rag", "top_k": 1},
                )

                self.assertEqual(200, invalid.status_code)
                self.assertFalse(invalid.json()["ok"])
                self.assertEqual(0, graph_service.list_nodes()["count"])
                self.assertEqual(200, rag_health.status_code)
                self.assertEqual("ok", rag_health.json()["status"])
                self.assertEqual(200, rag_search.status_code)
                self.assertTrue(rag_search.json()["results"])
            finally:
                graph_service.close()
                rag_service.close()


if __name__ == "__main__":
    unittest.main()
