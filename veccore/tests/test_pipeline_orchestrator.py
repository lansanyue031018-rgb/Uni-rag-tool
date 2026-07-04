from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from veccore.console_api.graph_rag import create_graph_rag_router
from veccore.console_api.pipeline_runtime import create_pipeline_runtime_router
from veccore.console_api.rag import create_rag_router
from veccore.graph_rag.service import GraphRagService
from veccore.graph_rag.store import SQLiteGraphRagStore
from veccore.pipelines.executor import PipelineExecutor
from veccore.pipelines.registry import PipelineConfiguration, PipelineRegistry, build_default_pipeline_registry
from veccore.pipelines.stages import PipelineProfile, StageModule
from veccore.rag.service import RagService
from veccore.tests.test_graph_rag import EDGES_CSV, NODES_CSV, WORDBOOK_JSON
from veccore.tests.test_graph_rag import wait_for_graph_job
from veccore.tests.test_rag_runtime import FakeEmbedder
from veccore.vectorstores.sqlite_blob import SQLiteBlobVectorStore


class PipelineOrchestratorTests(unittest.TestCase):
    def build_client(
        self,
        rag_service: RagService,
        graph_service: GraphRagService,
        configuration: PipelineConfiguration,
    ) -> TestClient:
        app = FastAPI()
        app.include_router(
            create_pipeline_runtime_router(
                registry=build_default_pipeline_registry(),
                configuration=configuration,
                rag_service_factory=lambda: rag_service,
                graph_service_factory=lambda: graph_service,
            )
        )
        app.include_router(create_rag_router(lambda: rag_service))
        app.include_router(create_graph_rag_router(lambda: graph_service))
        return TestClient(app, raise_server_exceptions=False)

    def test_vector_pipeline_ingest_manage_search_and_memory(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir, patch.dict("os.environ", {}, clear=True):
            rag_service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "rag.db")),
                embedder=FakeEmbedder(),
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
            )
            graph_service = GraphRagService(SQLiteGraphRagStore(str(Path(tmpdir) / "graph.db")))
            configuration = PipelineConfiguration(build_default_pipeline_registry())
            try:
                client = self.build_client(rag_service, graph_service, configuration)

                ingest = client.post(
                    "/api/pipeline/ingest",
                    json={"content": "alpha vector pipeline memory", "source": "unit-test"},
                )
                manage = client.get("/api/pipeline/manage?status=all")
                memory = client.get("/api/pipeline/memory?limit=5")
                search = client.post(
                    "/api/pipeline/search",
                    json={"query": "alpha vector", "top_k": 1, "retriever_id": "hybrid_search"},
                )
                old_api = client.post(
                    "/api/search/test",
                    json={"query": "alpha vector", "top_k": 1},
                )

                self.assertEqual(200, ingest.status_code)
                self.assertEqual("vector_rag", ingest.json()["profile_id"])
                self.assertEqual("ingest", ingest.json()["stage_id"])
                self.assertEqual("raw_message_ingest", ingest.json()["module_id"])
                self.assertTrue(ingest.json()["data"]["chunk_ids"])
                self.assertEqual(200, manage.status_code)
                self.assertEqual(1, manage.json()["data"]["count"])
                self.assertEqual("sqlite_blob_vectorstore", manage.json()["module_id"])
                self.assertEqual(200, memory.status_code)
                self.assertIn("list_view", memory.json()["data"])
                self.assertIn("graph_view", memory.json()["data"])
                self.assertEqual(200, search.status_code)
                self.assertEqual("hybrid_search", search.json()["data"]["retriever_id"])
                self.assertEqual(200, old_api.status_code)
                self.assertTrue(old_api.json()["results"])
            finally:
                rag_service.close()
                graph_service.close()

    def test_graph_pipeline_import_manage_memory_reindex_and_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir, patch.dict("os.environ", {}, clear=True):
            rag_service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "rag.db")),
                embedder=FakeEmbedder(),
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
            )
            graph_service = GraphRagService(
                SQLiteGraphRagStore(str(Path(tmpdir) / "graph.db")),
                embedder=FakeEmbedder(),
            )
            registry = build_default_pipeline_registry()
            configuration = PipelineConfiguration(registry)
            configuration.activate("graph_rag")
            try:
                client = self.build_client(rag_service, graph_service, configuration)

                imported = client.post(
                    "/api/pipeline/ingest",
                    json={
                        "import_type": "csv",
                        "source": "pipeline-csv-test",
                        "nodes_csv": NODES_CSV,
                        "edges_csv": EDGES_CSV,
                    },
                )
                wordbook_imported = client.post(
                    "/api/pipeline/ingest",
                    json={
                        "import_type": "wordbook_json",
                        "source": "pipeline-wordbook-json-test",
                        "payload": WORDBOOK_JSON,
                    },
                )
                nodes = client.get("/api/pipeline/manage?resource=nodes")
                edges = client.get("/api/pipeline/manage?resource=edges")
                memory = client.get("/api/pipeline/memory?node_id=person_ada")
                reindex = client.post("/api/pipeline/reindex", json={"scope": "all"})
                self.assertEqual(200, reindex.status_code)
                wait_for_graph_job(graph_service, reindex.json()["data"]["job"]["job_id"])
                search = client.post(
                    "/api/pipeline/search",
                    json={
                        "query": "Ada",
                        "top_k": 2,
                        "retriever_id": "graph_vector_retriever",
                    },
                )
                eval_run = client.post(
                    "/api/pipeline/eval",
                    json={"action": "run", "eval_query_id": "eval_1"},
                )

                self.assertEqual(200, imported.status_code)
                self.assertEqual("graph_rag", imported.json()["profile_id"])
                self.assertEqual("csv_graph_importer", imported.json()["module_id"])
                self.assertEqual(2, imported.json()["data"]["report"]["nodes"]["inserted"])
                self.assertEqual(200, wordbook_imported.status_code)
                self.assertEqual("wordbook_json_parser", wordbook_imported.json()["module_id"])
                self.assertEqual(11, wordbook_imported.json()["data"]["report"]["nodes"]["total"])
                self.assertEqual(200, nodes.status_code)
                self.assertEqual(13, nodes.json()["data"]["count"])
                self.assertEqual(200, edges.status_code)
                self.assertEqual(11, edges.json()["data"]["count"])
                self.assertEqual(200, memory.status_code)
                self.assertEqual("person_ada", memory.json()["data"]["center"]["node_id"])
                self.assertEqual("graph_node_edge_embedding", reindex.json()["module_id"])
                self.assertTrue(reindex.json()["data"]["ok"])
                self.assertEqual("completed", graph_service.store.latest_graph_embedding_job()["status"])
                self.assertEqual(200, search.status_code)
                self.assertEqual("graph_vector_retriever", search.json()["module_id"])
                self.assertTrue(search.json()["data"]["ok"])
                self.assertTrue(search.json()["data"]["hits"])
                self.assertTrue(search.json()["data"]["subgraph"]["nodes"])
                self.assertTrue(search.json()["data"]["subgraph"]["edges"])
                self.assertEqual("graph_basic_eval", eval_run.json()["module_id"])
            finally:
                rag_service.close()
                graph_service.close()

    def test_missing_implementation_returns_structured_error(self) -> None:
        registry = build_default_pipeline_registry()
        vector_profile = registry.require("vector_rag")
        bad_ingest_stage = replace(
            vector_profile.stage("ingest"),
            modules=(
                StageModule(
                    module_id="bad_ingest",
                    name="Bad Ingest",
                    status="experimental",
                    implementation_path="veccore.pipelines.missing.nope",
                    description="Broken test implementation.",
                ),
            ),
            selected_module_id="bad_ingest",
        )
        bad_profile = PipelineProfile(
            profile_id="vector_rag",
            name=vector_profile.name,
            description=vector_profile.description,
            stages=tuple(
                bad_ingest_stage if stage.stage_id == "ingest" else stage
                for stage in vector_profile.stages
            ),
            surfaces=vector_profile.surfaces,
        )
        bad_registry = PipelineRegistry(
            {
                "vector_rag": bad_profile,
                "graph_rag": registry.require("graph_rag"),
            }
        )
        with patch.dict("os.environ", {}, clear=True):
            executor = PipelineExecutor(
                bad_registry,
                PipelineConfiguration(bad_registry),
            )
            result = executor.execute_stage("ingest", {"content": "alpha"})

        self.assertFalse(result.to_dict()["ok"])
        self.assertEqual("PIPELINE_IMPLEMENTATION_NOT_FOUND", result.to_dict()["code"])
        self.assertEqual("bad_ingest", result.to_dict()["module_id"])


if __name__ == "__main__":
    unittest.main()
