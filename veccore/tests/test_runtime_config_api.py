from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from veccore.console_api.runtime_config import create_runtime_config_router


class RuntimeConfigApiTests(unittest.TestCase):
    def test_runtime_config_masks_sensitive_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime_env = Path(tmpdir) / "config" / "runtime.env"
            runtime_env.parent.mkdir()
            runtime_env.write_text(
                "VECCORE_EMBEDDING_API_KEY=sk-abcdefghijklmnopqrstuvwxyz\n"
                "VECCORE_EMBEDDING_MODEL=Qwen/Qwen3-Embedding-8B\n",
                encoding="utf-8",
            )
            app = FastAPI()
            app.include_router(create_runtime_config_router())
            with patch.dict(
                os.environ,
                {
                    "VECCORE_RUNTIME_CONFIG_PATH": str(runtime_env),
                    "UNIRAG_USER_DATA_DIR": tmpdir,
                },
                clear=False,
            ):
                response = TestClient(app).get("/api/runtime/config")

            self.assertEqual(200, response.status_code)
            payload = response.json()
            key_field = next(
                field
                for field in payload["fields"]
                if field["name"] == "VECCORE_EMBEDDING_API_KEY"
            )
            model_field = next(
                field
                for field in payload["fields"]
                if field["name"] == "VECCORE_EMBEDDING_MODEL"
            )
            self.assertTrue(key_field["has_value"])
            self.assertEqual("sk-a...wxyz", key_field["value"])
            self.assertIn("openai_compatible_embedding", model_field["module_ids"])
            self.assertIn("graph_node_edge_embedding", model_field["module_ids"])
            self.assertNotIn("abcdefghijklmnopqrstuvwxyz", str(payload))

    def test_runtime_config_patch_writes_allowed_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime_env = Path(tmpdir) / "config" / "runtime.env"
            app = FastAPI()
            app.include_router(create_runtime_config_router())
            with patch.dict(
                os.environ,
                {"VECCORE_RUNTIME_CONFIG_PATH": str(runtime_env)},
                clear=False,
            ):
                response = TestClient(app).patch(
                    "/api/runtime/config",
                    json={
                        "values": {
                            "VECCORE_EMBEDDING_API_KEY": "sk-test",
                            "VECCORE_CHUNK_SIZE": "900",
                            "VECCORE_GRAPH_RAG_DB_PATH": "data/sqlite/graph-rag.db",
                        }
                    },
                )

            self.assertEqual(200, response.status_code)
            self.assertTrue(response.json()["restart_required"])
            content = runtime_env.read_text(encoding="utf-8")
            self.assertIn("VECCORE_EMBEDDING_API_KEY=sk-test", content)
            self.assertIn("VECCORE_CHUNK_SIZE=900", content)
            self.assertIn("VECCORE_GRAPH_RAG_DB_PATH=data/sqlite/graph-rag.db", content)

    def test_runtime_config_patch_rejects_unknown_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            runtime_env = Path(tmpdir) / "runtime.env"
            app = FastAPI()
            app.include_router(create_runtime_config_router())
            with patch.dict(
                os.environ,
                {"VECCORE_RUNTIME_CONFIG_PATH": str(runtime_env)},
                clear=False,
            ):
                response = TestClient(app).patch(
                    "/api/runtime/config",
                    json={"values": {"UNSAFE_FIELD": "value"}},
                )

            self.assertEqual(400, response.status_code)
            self.assertEqual("UNKNOWN_CONFIG_FIELD", response.json()["detail"]["code"])

    def test_runtime_config_without_runtime_path_is_read_only(self) -> None:
        app = FastAPI()
        app.include_router(create_runtime_config_router())
        with patch.dict(
            os.environ,
            {"VECCORE_EMBEDDING_MODEL": "model-from-process"},
            clear=True,
        ):
            client = TestClient(app)
            get_response = client.get("/api/runtime/config")
            patch_response = client.patch(
                "/api/runtime/config",
                json={"values": {"VECCORE_CHUNK_SIZE": "900"}},
            )

        self.assertEqual(200, get_response.status_code)
        self.assertFalse(get_response.json()["writable"])
        self.assertEqual(409, patch_response.status_code)


if __name__ == "__main__":
    unittest.main()
