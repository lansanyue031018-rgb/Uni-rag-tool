from __future__ import annotations

import tempfile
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


class GraphRagApiTests(unittest.TestCase):
    def build_graph_service(self, tmpdir: str) -> GraphRagService:
        return GraphRagService(
            SQLiteGraphRagStore(str(Path(tmpdir) / "graph-rag.db"))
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


if __name__ == "__main__":
    unittest.main()
