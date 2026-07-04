from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from veccore.console_api.pipelines import create_pipelines_router
from veccore.pipelines.registry import (
    ACTIVE_PIPELINE_ENV,
    PipelineConfiguration,
    build_default_pipeline_registry,
)


class PipelineProfileTests(unittest.TestCase):
    def build_client(self, configuration: PipelineConfiguration) -> TestClient:
        app = FastAPI()
        app.include_router(
            create_pipelines_router(
                registry=build_default_pipeline_registry(),
                configuration=configuration,
            )
        )
        return TestClient(app)

    def test_registry_exposes_stage_modules_and_incompatibility_reasons(self) -> None:
        registry = build_default_pipeline_registry()
        vector_stages = registry.stage_payloads("vector_rag")
        graph_stages = registry.stage_payloads("graph_rag")

        self.assertEqual(
            [
                "ingest",
                "segmentation",
                "extraction",
                "embedding",
                "store",
                "retrieval",
                "rerank",
                "visualization",
                "eval",
            ],
            [stage["stage_id"] for stage in vector_stages],
        )
        graph_store_stage = next(stage for stage in graph_stages if stage["stage_id"] == "store")
        self.assertEqual("graph_rag_store_sqlite", graph_store_stage["selected_module_id"])
        graph_ingest_stage = next(stage for stage in graph_stages if stage["stage_id"] == "ingest")
        self.assertIn(
            "wordbook_json_parser",
            {module["module_id"] for module in graph_ingest_stage["modules"]},
        )
        graph_segmentation_stage = next(
            stage for stage in graph_stages if stage["stage_id"] == "segmentation"
        )
        self.assertIn(
            "wordbook_json_parser",
            {module["module_id"] for module in graph_segmentation_stage["modules"]},
        )
        vector_store_module = next(
            module
            for module in graph_store_stage["modules"]
            if module["module_id"] == "sqlite_blob_vectorstore"
        )
        self.assertFalse(vector_store_module["compatible"])
        self.assertIn("Only compatible with Vector RAG", vector_store_module["disabled_reason"])

    def test_api_switches_active_pipeline_and_surface_modes(self) -> None:
        with patch.dict("os.environ", {}, clear=True):
            registry = build_default_pipeline_registry()
            configuration = PipelineConfiguration(registry)
            client = self.build_client(configuration)

            active = client.get("/api/pipelines/active").json()
            self.assertEqual("vector_rag", active["active_profile_id"])
            self.assertEqual(
                "message_ingest",
                active["active_profile"]["surfaces"]["ingest"]["mode"],
            )
            self.assertEqual(
                "chunk_lineage",
                active["active_profile"]["surfaces"]["memory"]["mode"],
            )

            updated = client.patch(
                "/api/pipelines/active",
                json={"profile_id": "graph_rag"},
            ).json()
            self.assertEqual("graph_rag", updated["active_profile_id"])
            self.assertEqual(
                "graph_structured_import",
                updated["active_profile"]["surfaces"]["ingest"]["mode"],
            )
            self.assertEqual(
                "graph_knowledge_view",
                updated["active_profile"]["surfaces"]["memory"]["mode"],
            )

    def test_active_pipeline_persists_to_runtime_env_when_configured(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime_env = Path(tmpdir) / "runtime.env"
            runtime_env.write_text("VECCORE_CHUNK_SIZE=1200\n", encoding="utf-8")
            with patch.dict(
                "os.environ",
                {"VECCORE_RUNTIME_CONFIG_PATH": str(runtime_env)},
                clear=True,
            ):
                registry = build_default_pipeline_registry()
                configuration = PipelineConfiguration(registry)
                result = configuration.activate("graph_rag")

                self.assertTrue(result["ok"])
                self.assertTrue(result["persisted"])
                self.assertIn(
                    f"{ACTIVE_PIPELINE_ENV}=graph_rag",
                    runtime_env.read_text(encoding="utf-8"),
                )

                reloaded = PipelineConfiguration(registry)
                self.assertEqual("graph_rag", reloaded.active_profile_id)

    def test_api_rejects_unknown_pipeline(self) -> None:
        with patch.dict("os.environ", {}, clear=True):
            registry = build_default_pipeline_registry()
            configuration = PipelineConfiguration(registry)
            client = self.build_client(configuration)

            response = client.patch(
                "/api/pipelines/active",
                json={"profile_id": "missing"},
            )

            self.assertEqual(404, response.status_code)
            self.assertEqual("PIPELINE_PROFILE_NOT_FOUND", response.json()["detail"]["code"])


if __name__ == "__main__":
    unittest.main()
