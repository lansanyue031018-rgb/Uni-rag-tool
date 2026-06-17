from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from vecmem.console_api.rag import create_rag_router
from vecmem.embedding.openai_compatible import OpenAICompatibleEmbedder
from vecmem.interface_gateway.mcp_stdio_server import McpStdioServer
from vecmem.rag.service import RagService
from vecmem.vectorstores.sqlite_blob import SQLiteBlobVectorStore


class FakeEmbedder:
    model = "fake-embedding"

    def health(self) -> dict[str, object]:
        return {"ok": True, "adapter": "fake", "model": self.model}

    def embed(self, texts: list[str]):
        vectors = []
        for index, text in enumerate(texts):
            lower = text.lower()
            vectors.append(
                type(
                    "EmbeddingVector",
                    (),
                    {
                        "embedding_id": f"fake-{index}",
                        "model_id": self.model,
                        "vector": [
                            1.0 if "alpha" in lower else 0.0,
                            1.0 if "beta" in lower else 0.0,
                            1.0 if "sqlite" in lower else 0.0,
                        ],
                    },
                )()
            )
        return vectors


class FailingEmbedder(FakeEmbedder):
    def embed(self, texts: list[str]):
        raise RuntimeError("embedding upstream unavailable")


class OpenAICompatibleEmbedderTests(unittest.TestCase):
    def test_embed_parses_openai_compatible_response(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual("Bearer test-key", request.headers["Authorization"])
            payload = json.loads(request.content.decode("utf-8"))
            self.assertEqual("demo-model", payload["model"])
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"id": "emb-1", "embedding": [1, 0, 0]},
                        {"id": "emb-2", "embedding": [0, 1, 0]},
                    ]
                },
            )

        client = httpx.Client(transport=httpx.MockTransport(handler))
        embedder = OpenAICompatibleEmbedder(
            api_base="https://example.test/v1",
            api_key="test-key",
            model="demo-model",
            client=client,
        )

        vectors = embedder.embed(["alpha", "beta"])

        self.assertEqual(2, len(vectors))
        self.assertEqual("emb-1", vectors[0].embedding_id)
        self.assertEqual([1.0, 0.0, 0.0], vectors[0].vector)
        self.assertEqual(3, vectors[0].dimension)


class RagRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.db_path = str(Path(self.tmpdir.name) / "rag.db")

    def build_service(self, embedder=None) -> RagService:
        service = RagService(
            store=SQLiteBlobVectorStore(self.db_path),
            embedder=embedder or FakeEmbedder(),
        )
        self.addCleanup(service.close)
        return service

    def test_ingest_writes_chunks_and_vectors_then_semantic_searches(self) -> None:
        service = self.build_service()
        ingest = service.ingest_demo(
            texts=[
                "alpha memory about SQLite vector storage",
                "beta note about frontend shell",
                "unrelated deployment note",
            ]
        )

        self.assertTrue(ingest["ok"])
        self.assertEqual(3, ingest["ingested"])
        self.assertTrue(ingest["embedding"]["ok"])
        self.assertEqual(3, len(ingest["embedding"]["records"]))

        result = service.search(query="alpha sqlite", top_k=2)

        self.assertTrue(result["ok"])
        self.assertEqual("semantic", result["mode"])
        self.assertTrue(result["reranker"]["called"])
        self.assertEqual("passthrough_reranker", result["reranker"]["id"])
        self.assertIn("SQLite vector", result["results"][0]["content"])
        self.assertEqual("fake-0", result["results"][0]["embedding_id"])
        self.assertEqual(3, result["results"][0]["dimension"])
        self.assertEqual("fake-embedding", result["results"][0]["model_id"])

    def test_search_falls_back_to_keyword_when_embedding_fails(self) -> None:
        service = self.build_service(embedder=FailingEmbedder())
        service.ingest_demo(texts=["keyword fallback should find this chunk"])

        result = service.search(query="fallback", top_k=3)

        self.assertTrue(result["ok"])
        self.assertEqual("keyword_fallback", result["mode"])
        self.assertIn("embedding upstream unavailable", result["fallback_reason"])
        self.assertEqual(1, len(result["results"]))
        self.assertEqual("passthrough_reranker", result["results"][0]["reranker_id"])


class RagApiTests(unittest.TestCase):
    def test_console_api_exposes_rag_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "api.db")),
                embedder=FakeEmbedder(),
            )
            try:
                app = FastAPI()
                app.include_router(create_rag_router(lambda: service))
                client = TestClient(app)

                health = client.get("/api/rag/health")
                ingest = client.post(
                    "/api/ingest/demo",
                    json={"texts": ["alpha API memory", "beta API memory"]},
                )
                search = client.post(
                    "/api/search/test",
                    json={"query": "alpha", "top_k": 1},
                )

                self.assertEqual(200, health.status_code)
                self.assertEqual("ok", health.json()["status"])
                self.assertEqual(200, ingest.status_code)
                self.assertTrue(ingest.json()["embedding"]["ok"])
                self.assertEqual(200, search.status_code)
                self.assertEqual("semantic", search.json()["mode"])
            finally:
                service.close()


class McpServerTests(unittest.TestCase):
    def test_mcp_tools_call_rag_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "mcp.db")),
                embedder=FakeEmbedder(),
            )
            try:
                server = McpStdioServer(lambda: service)

                tools = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
                ingest = server.handle(
                    {
                        "jsonrpc": "2.0",
                        "id": 2,
                        "method": "tools/call",
                        "params": {
                            "name": "rag_ingest_message",
                            "arguments": {"text": "alpha MCP memory"},
                        },
                    }
                )
                search = server.handle(
                    {
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {
                            "name": "rag_search",
                            "arguments": {"query": "alpha", "top_k": 1},
                        },
                    }
                )

                self.assertEqual("rag_health", tools["result"]["tools"][0]["name"])
                self.assertFalse(ingest["result"]["isError"])
                self.assertFalse(search["result"]["isError"])
                payload = json.loads(search["result"]["content"][0]["text"])
                self.assertEqual("semantic", payload["mode"])
                self.assertEqual("passthrough_reranker", payload["reranker"]["id"])
            finally:
                service.close()


if __name__ == "__main__":
    unittest.main()
