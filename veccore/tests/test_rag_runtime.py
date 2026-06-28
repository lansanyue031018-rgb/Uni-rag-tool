from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

from veccore.chunking import FixedLengthChunker
from veccore.console_api.rag import create_rag_router
from veccore.console_api.visualization import create_visualization_router
from veccore.embedding.openai_compatible import OpenAICompatibleEmbedder
from veccore.interface_gateway.mcp_stdio_server import McpStdioServer
from veccore.rag.service import RagService
from veccore.vectorstores.sqlite_blob import SQLiteBlobVectorStore


class FakeEmbedder:
    model = "fake-embedding"

    def __init__(self) -> None:
        self._counter = 0

    def health(self) -> dict[str, object]:
        return {"ok": True, "adapter": "fake", "model": self.model}

    def embed(self, texts: list[str]):
        vectors = []
        for text in texts:
            lower = text.lower()
            index = self._counter
            self._counter += 1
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


class OtherModelEmbedder(FakeEmbedder):
    model = "other-embedding"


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
            raw_md_dir=str(Path(self.tmpdir.name) / "raw-md"),
        )
        self.addCleanup(service.close)
        return service

    def wait_for_reindex_job(
        self,
        service: RagService,
        job_id: str,
        *,
        timeout_seconds: float = 3.0,
    ) -> dict[str, object]:
        deadline = time.time() + timeout_seconds
        job: dict[str, object] | None = None
        while time.time() < deadline:
            jobs = service.list_reindex_jobs()["jobs"]
            job = next(
                (
                    candidate
                    for candidate in jobs
                    if candidate["job_id"] == job_id
                ),
                None,
            )
            if job and job["status"] in {"completed", "failed", "partial_failed"}:
                return job
            time.sleep(0.02)
        self.fail(f"reindex job did not finish: {job_id}; latest={job}")

    def test_formal_ingest_writes_traceable_rows_and_daily_markdown(self) -> None:
        service = self.build_service()
        ingest = service.ingest_message(
            content="alpha formal ingest memory",
            source="mcp",
            role="assistant",
            metadata={"thread": "phase-03"},
            created_at="2026-06-19T10:30:00+00:00",
        )

        self.assertTrue(ingest["ok"])
        self.assertFalse(ingest["duplicate"])
        self.assertEqual(1, ingest["ingested"])
        self.assertTrue(Path(str(ingest["raw_md_path"])).exists())
        self.assertIn(
            "alpha formal ingest memory",
            Path(str(ingest["raw_md_path"])).read_text(encoding="utf-8"),
        )

        raw_row = service.store._conn.execute(
            "SELECT source, role, content_hash, metadata_json FROM raw_messages WHERE id = ?",
            (ingest["raw_message_id"],),
        ).fetchone()
        document_row = service.store._conn.execute(
            "SELECT raw_message_id, md_path, content_hash FROM documents WHERE id = ?",
            (ingest["document_id"],),
        ).fetchone()
        chunk_row = service.store._conn.execute(
            "SELECT raw_message_id, status, metadata_json, content_hash FROM chunks WHERE id = ?",
            (ingest["chunk_id"],),
        ).fetchone()

        self.assertEqual("mcp", raw_row["source"])
        self.assertEqual("assistant", raw_row["role"])
        self.assertEqual(raw_row["content_hash"], document_row["content_hash"])
        self.assertEqual(raw_row["content_hash"], chunk_row["content_hash"])
        self.assertEqual(ingest["raw_message_id"], document_row["raw_message_id"])
        self.assertEqual(ingest["raw_message_id"], chunk_row["raw_message_id"])
        self.assertEqual(str(ingest["raw_md_path"]), document_row["md_path"])
        self.assertEqual("embedded", chunk_row["status"])
        self.assertEqual("phase-03", json.loads(raw_row["metadata_json"])["thread"])
        self.assertEqual(
            ingest["raw_message_id"],
            json.loads(chunk_row["metadata_json"])["raw_message_id"],
        )

    def test_duplicate_ingest_records_raw_message_without_new_chunk(self) -> None:
        service = self.build_service()
        first = service.ingest_message(
            content="alpha duplicate memory",
            source="mcp",
            created_at="2026-06-19T11:00:00+00:00",
        )
        second = service.ingest_message(
            content="alpha duplicate memory",
            source="mcp",
            created_at="2026-06-19T11:01:00+00:00",
        )

        self.assertTrue(second["ok"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(0, second["ingested"])
        self.assertEqual(first["chunk_id"], second["chunk_id"])
        self.assertEqual(1, service.list_chunks()["count"])
        raw_count = service.store._conn.execute(
            "SELECT COUNT(*) FROM raw_messages"
        ).fetchone()[0]
        chunk_count = service.store._conn.execute(
            "SELECT COUNT(*) FROM chunks"
        ).fetchone()[0]
        archive_text = Path(str(second["raw_md_path"])).read_text(encoding="utf-8")

        self.assertEqual(2, raw_count)
        self.assertEqual(1, chunk_count)
        self.assertIn(str(first["raw_message_id"]), archive_text)
        self.assertIn(str(second["raw_message_id"]), archive_text)

    def test_fixed_length_chunker_splits_long_messages(self) -> None:
        service = RagService(
            store=SQLiteBlobVectorStore(self.db_path),
            embedder=FakeEmbedder(),
            raw_md_dir=str(Path(self.tmpdir.name) / "raw-md"),
            chunker=FixedLengthChunker(chunk_size=20, overlap=5),
        )
        self.addCleanup(service.close)
        content = "alpha " * 12

        ingest = service.ingest_message(content=content, source="chunk-test")
        chunks = service.list_chunks(limit=20)["chunks"]

        self.assertTrue(ingest["ok"])
        self.assertGreater(ingest["ingested"], 1)
        self.assertEqual("fixed_length_chunker", ingest["chunking"]["chunker_id"])
        self.assertEqual(20, ingest["chunking"]["chunk_size"])
        self.assertEqual(5, ingest["chunking"]["overlap"])
        self.assertEqual(ingest["ingested"], len(chunks))
        self.assertTrue(all(chunk["chunker_id"] == "fixed_length_chunker" for chunk in chunks))
        self.assertTrue(all(chunk["char_count"] <= 20 for chunk in chunks))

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

    def test_health_reports_runtime_modules_and_dimension_compatibility(self) -> None:
        service = self.build_service()
        service.ingest_demo(texts=["alpha memory about SQLite vector storage"])

        health = service.health()

        self.assertEqual("openai_compatible_embedding", health["modules"]["embedding"]["id"])
        self.assertEqual("sqlite_blob_vectorstore", health["modules"]["vectorstore"]["id"])
        self.assertEqual("semantic_search", health["modules"]["retrieval"]["active"])
        self.assertEqual("passthrough_reranker", health["modules"]["rerank"]["id"])
        self.assertEqual("compatible", health["embedding_index"]["status"])
        self.assertFalse(health["embedding_index"]["requires_reembedding"])
        self.assertEqual("fake-embedding", health["embedding_index"]["current_model_id"])
        self.assertEqual([3], health["embedding_index"]["current_model_dimensions"])

    def test_health_flags_embedding_model_mismatch_for_reembedding(self) -> None:
        service = self.build_service()
        service.ingest_demo(texts=["alpha memory about SQLite vector storage"])
        service.close()

        next_service = self.build_service(embedder=OtherModelEmbedder())

        health = next_service.health()

        self.assertEqual("model_mismatch", health["embedding_index"]["status"])
        self.assertTrue(health["embedding_index"]["requires_reembedding"])
        self.assertEqual("other-embedding", health["embedding_index"]["current_model_id"])

    def test_reindex_model_mismatch_builds_current_model_embeddings(self) -> None:
        service = self.build_service()
        service.ingest_demo(texts=["alpha memory about SQLite vector storage"])
        service.close()

        next_service = self.build_service(embedder=OtherModelEmbedder())

        before = next_service.health()
        self.assertTrue(before["embedding_index"]["requires_reembedding"])
        self.assertEqual(1, before["pending_reembedding_count"])

        reindex = next_service.reindex_embeddings(scope="model_mismatch")
        self.assertTrue(reindex["ok"])
        self.assertIn(reindex["job"]["status"], {"pending", "running", "completed"})
        finished_job = self.wait_for_reindex_job(
            next_service,
            reindex["job"]["job_id"],
        )
        self.assertEqual("completed", finished_job["status"])
        self.assertEqual(1, finished_job["succeeded_chunks"])

        after = next_service.health()
        self.assertEqual("compatible", after["embedding_index"]["status"])
        self.assertFalse(after["embedding_index"]["requires_reembedding"])
        self.assertEqual(0, after["pending_reembedding_count"])
        self.assertEqual("completed", after["latest_reindex_job"]["status"])

    def test_reindex_stale_scope_reembeds_edited_chunks(self) -> None:
        service = self.build_service()
        ingest = service.ingest_demo(texts=["alpha stale reindex memory"])
        chunk_id = ingest["chunk_ids"][0]
        service.update_chunk(chunk_id=chunk_id, content="beta stale reindex memory")

        before = service.health()
        self.assertEqual(1, before["pending_reembedding_count"])

        reindex = service.reindex_embeddings(scope="stale")

        self.assertTrue(reindex["ok"])
        finished_job = self.wait_for_reindex_job(service, reindex["job"]["job_id"])
        self.assertEqual("completed", finished_job["status"])
        self.assertEqual(1, finished_job["succeeded_chunks"])
        chunk = service.get_chunk(chunk_id=chunk_id)["chunk"]
        self.assertEqual("embedded", chunk["status"])
        self.assertEqual("embedded", chunk["embeddings"][0]["status"])

    def test_search_falls_back_to_keyword_when_embedding_fails(self) -> None:
        service = self.build_service(embedder=FailingEmbedder())
        service.ingest_demo(texts=["keyword fallback should find this chunk"])

        result = service.search(query="fallback", top_k=3)

        self.assertTrue(result["ok"])
        self.assertEqual("keyword_fallback", result["mode"])
        self.assertIn("embedding upstream unavailable", result["fallback_reason"])
        self.assertEqual(1, len(result["results"]))
        self.assertEqual("passthrough_reranker", result["results"][0]["reranker_id"])

    def test_search_records_retrieval_logs_with_caller(self) -> None:
        service = self.build_service()
        service.ingest_demo(texts=["alpha retrieval log memory"])

        service.search(query="alpha", top_k=2, caller="webui_debug", debug=True)
        logs = service.list_retrieval_logs()

        self.assertEqual(1, logs["count"])
        self.assertEqual("webui_debug", logs["logs"][0]["caller"])
        self.assertEqual("semantic", logs["logs"][0]["mode"])
        self.assertEqual("semantic_search", logs["logs"][0]["retriever_id"])
        self.assertIn("scores", logs["logs"][0]["debug"])
        self.assertEqual("alpha", logs["logs"][0]["query"])

    def test_hybrid_search_combines_semantic_and_keyword_scores(self) -> None:
        service = self.build_service()
        service.ingest_demo(
            texts=[
                "alpha memory about SQLite vector storage",
                "beta memory about frontend shell",
            ]
        )

        result = service.search(
            query="beta shell",
            top_k=2,
            caller="webui_debug",
            retriever_id="hybrid_search",
            debug=True,
        )
        logs = service.list_retrieval_logs()

        self.assertTrue(result["ok"])
        self.assertEqual("hybrid", result["mode"])
        self.assertEqual("hybrid_search", result["retriever_id"])
        self.assertIn("frontend shell", result["results"][0]["content"])
        self.assertIn("semantic_score", result["results"][0])
        self.assertIn("keyword_score", result["results"][0])
        self.assertEqual("hybrid_search", logs["logs"][0]["retriever_id"])
        self.assertIn("scores", logs["logs"][0]["debug"])

    def test_agent_search_omits_webui_debug_scores(self) -> None:
        service = self.build_service()
        service.ingest_demo(texts=["alpha agent search memory"])

        result = service.search(query="alpha", top_k=1)

        self.assertTrue(result["ok"])
        self.assertNotIn("debug", result)
        self.assertNotIn("semantic_score", result["results"][0])

    def test_eval_seed_and_run_records_recall_metrics(self) -> None:
        service = self.build_service()
        ingest = service.ingest_demo(texts=["alpha eval memory about sqlite"])
        chunk_id = ingest["chunk_ids"][0]

        seed = service.seed_eval_query(
            query="alpha sqlite",
            expected_chunk_ids=[chunk_id],
            tags=["phase-06"],
        )
        run = service.run_eval(
            eval_query_id=seed["eval_query"]["eval_query_id"],
            retriever_id="hybrid_search",
            top_k=1,
        )

        self.assertTrue(seed["ok"])
        self.assertTrue(run["ok"])
        self.assertEqual(1.0, run["run"]["recall_at_k"])
        self.assertEqual(1.0, run["run"]["mrr"])
        self.assertEqual("hybrid_search", run["run"]["retriever"])
        self.assertEqual(1, service.list_eval_queries()["count"])
        self.assertEqual(1, service.list_eval_runs()["count"])

    def test_chunk_edit_marks_embeddings_stale_and_reembed_restores_status(self) -> None:
        service = self.build_service()
        ingest = service.ingest_demo(texts=["alpha memory about SQLite vector storage"])
        chunk_id = ingest["chunk_ids"][0]

        listed = service.list_chunks()
        self.assertEqual(1, listed["count"])
        self.assertEqual("embedded", listed["chunks"][0]["status"])
        self.assertEqual(1, listed["chunks"][0]["embedded_count"])

        updated = service.update_chunk(
            chunk_id=chunk_id,
            content="beta edited memory about chunk management",
        )
        self.assertTrue(updated["ok"])
        self.assertEqual("needs_embedding", updated["chunk"]["status"])
        self.assertEqual("stale", updated["chunk"]["embeddings"][0]["status"])

        search = service.search(query="beta chunk", top_k=1)
        self.assertEqual("keyword_fallback", search["mode"])
        self.assertIn("chunk management", search["results"][0]["content"])

        reembedded = service.reembed_chunk(chunk_id=chunk_id)
        self.assertTrue(reembedded["ok"])
        self.assertEqual("embedded", reembedded["chunk"]["status"])
        self.assertEqual("embedded", reembedded["chunk"]["embeddings"][0]["status"])

    def test_soft_deleted_chunk_is_hidden_from_search_and_lists(self) -> None:
        service = self.build_service()
        ingest = service.ingest_demo(texts=["alpha removable memory"])
        chunk_id = ingest["chunk_ids"][0]

        deleted = service.delete_chunk(chunk_id=chunk_id)
        self.assertTrue(deleted["ok"])
        self.assertEqual("deleted", deleted["chunk"]["status"])

        listed = service.list_chunks()
        self.assertEqual(0, listed["count"])
        search = service.search(query="removable", top_k=1)
        self.assertEqual([], search["results"])

    def test_chunk_admin_can_list_paginate_and_restore_deleted_chunks(self) -> None:
        service = self.build_service()
        first = service.ingest_demo(texts=["alpha admin deleted memory"])
        second = service.ingest_demo(texts=["beta admin active memory"])
        deleted_chunk_id = first["chunk_ids"][0]
        active_chunk_id = second["chunk_ids"][0]

        service.delete_chunk(chunk_id=deleted_chunk_id)

        active = service.list_chunks(status="active", limit=1, offset=0)
        all_first_page = service.list_chunks(status="all", limit=1, offset=0)
        all_second_page = service.list_chunks(status="all", limit=1, offset=1)
        deleted = service.list_chunks(status="deleted")
        detail = service.get_chunk(chunk_id=deleted_chunk_id, include_deleted=True)
        restored = service.restore_chunk(chunk_id=deleted_chunk_id)

        self.assertEqual(1, active["count"])
        self.assertEqual(active_chunk_id, active["chunks"][0]["chunk_id"])
        self.assertEqual(1, all_first_page["count"])
        self.assertTrue(all_first_page["has_more"])
        self.assertEqual(1, all_second_page["offset"])
        self.assertEqual(1, deleted["count"])
        self.assertEqual(deleted_chunk_id, deleted["chunks"][0]["chunk_id"])
        self.assertTrue(detail["ok"])
        self.assertEqual("deleted", detail["chunk"]["status"])
        self.assertTrue(restored["ok"])
        self.assertEqual("needs_embedding", restored["chunk"]["status"])
        self.assertIsNone(restored["chunk"]["deleted_at"])
        self.assertEqual(2, service.list_chunks(status="active")["count"])

    def test_hard_deleted_chunk_removes_chunk_and_embeddings(self) -> None:
        service = self.build_service()
        ingest = service.ingest_demo(texts=["alpha permanent delete memory"])
        chunk_id = ingest["chunk_ids"][0]

        deleted = service.hard_delete_chunk(chunk_id=chunk_id)

        self.assertTrue(deleted["ok"])
        self.assertTrue(deleted["hard_deleted"])
        self.assertEqual(1, deleted["chunk"]["deleted_embedding_count"])
        self.assertEqual(0, service.list_chunks()["count"])
        self.assertEqual(0, service.visualization_chunks()["count"])
        self.assertEqual([], service.search(query="permanent", top_k=1)["results"])
        chunk_count = service.store._conn.execute(
            "SELECT COUNT(*) FROM chunks WHERE id = ?",
            (chunk_id,),
        ).fetchone()[0]
        embedding_count = service.store._conn.execute(
            "SELECT COUNT(*) FROM embeddings WHERE chunk_id = ?",
            (chunk_id,),
        ).fetchone()[0]
        self.assertEqual(0, chunk_count)
        self.assertEqual(0, embedding_count)

    def test_visualization_views_show_lineage_and_deleted_status(self) -> None:
        service = self.build_service()
        ingest = service.ingest_message(
            content="alpha visualization lineage memory",
            source="manual",
            role="user",
        )
        chunk_id = ingest["chunk_id"]
        service.delete_chunk(chunk_id=chunk_id)

        chunks = service.visualization_chunks()
        graph = service.visualization_graph()

        self.assertTrue(chunks["ok"])
        self.assertEqual("list_chunk_view", chunks["view_id"])
        self.assertEqual(1, chunks["count"])
        item = chunks["items"][0]
        self.assertEqual(chunk_id, item["chunk_id"])
        self.assertTrue(item["embedding_status"]["deleted"])
        self.assertEqual("manual", item["raw_message"]["source"])
        self.assertIn(ingest["raw_message_id"], item["lineage"])
        self.assertTrue(graph["ok"])
        self.assertEqual("graph_knowledge_view", graph["view_id"])
        self.assertGreaterEqual(graph["count"]["nodes"], 3)
        self.assertIn("full knowledge graph remains coming_soon", graph["message"])

    def test_visualization_views_support_offset_pagination(self) -> None:
        service = self.build_service()
        first = service.ingest_demo(texts=["alpha first pagination memory"])
        second = service.ingest_demo(texts=["beta second pagination memory"])

        first_page = service.visualization_chunks(limit=1, offset=0)
        second_page = service.visualization_chunks(limit=1, offset=1)
        second_graph = service.visualization_graph(limit=1, offset=1)

        self.assertEqual(1, first_page["count"])
        self.assertTrue(first_page["has_more"])
        self.assertEqual(0, first_page["offset"])
        self.assertEqual(1, second_page["count"])
        self.assertEqual(1, second_page["offset"])
        self.assertNotEqual(
            first_page["items"][0]["chunk_id"],
            second_page["items"][0]["chunk_id"],
        )
        self.assertIn(
            second_page["items"][0]["chunk_id"],
            {first["chunk_ids"][0], second["chunk_ids"][0]},
        )
        self.assertEqual(1, second_graph["count"]["chunks"])
        self.assertEqual(1, second_graph["offset"])


class RagApiTests(unittest.TestCase):
    def test_message_ingest_rejects_invalid_created_at_with_400(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "api.db")),
                embedder=FakeEmbedder(),
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
            )
            try:
                app = FastAPI()
                app.include_router(create_rag_router(lambda: service))
                client = TestClient(app, raise_server_exceptions=False)

                response = client.post(
                    "/api/ingest/message",
                    json={
                        "content": "invalid created_at should be rejected",
                        "created_at": "not-a-date",
                    },
                )

                self.assertEqual(400, response.status_code)
                self.assertEqual("INVALID_CREATED_AT", response.json()["detail"]["code"])
                raw_count = service.store._conn.execute(
                    "SELECT COUNT(*) FROM raw_messages"
                ).fetchone()[0]
                self.assertEqual(0, raw_count)
            finally:
                service.close()

    def test_chunk_admin_api_lists_deleted_chunks_and_restores_them(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "api.db")),
                embedder=FakeEmbedder(),
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
            )
            try:
                app = FastAPI()
                app.include_router(create_rag_router(lambda: service))
                client = TestClient(app)

                ingest = client.post(
                    "/api/ingest/demo",
                    json={"texts": ["alpha admin API deleted memory"]},
                )
                chunk_id = ingest.json()["chunk_ids"][0]
                soft_delete = client.delete(f"/api/chunks/{chunk_id}")
                active = client.get("/api/chunks?status=active")
                deleted = client.get("/api/chunks?status=deleted")
                deleted_detail = client.get(
                    f"/api/chunks/{chunk_id}?include_deleted=true"
                )
                restore = client.post(f"/api/chunks/{chunk_id}/restore")

                self.assertEqual(200, soft_delete.status_code)
                self.assertEqual(200, active.status_code)
                self.assertEqual(0, active.json()["count"])
                self.assertEqual(200, deleted.status_code)
                self.assertEqual(1, deleted.json()["count"])
                self.assertEqual(0, deleted.json()["offset"])
                self.assertEqual("deleted", deleted.json()["status"])
                self.assertEqual(200, deleted_detail.status_code)
                self.assertEqual("deleted", deleted_detail.json()["chunk"]["status"])
                self.assertEqual(200, restore.status_code)
                self.assertEqual("needs_embedding", restore.json()["chunk"]["status"])
            finally:
                service.close()

    def test_console_api_exposes_rag_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "api.db")),
                embedder=FakeEmbedder(),
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
            )
            try:
                app = FastAPI()
                app.include_router(create_rag_router(lambda: service))
                app.include_router(create_visualization_router(lambda: service))
                client = TestClient(app)

                health = client.get("/api/rag/health")
                ingest = client.post(
                    "/api/ingest/demo",
                    json={"texts": ["alpha API memory", "beta API memory"]},
                )
                formal_ingest = client.post(
                    "/api/ingest/message",
                    json={
                        "content": "gamma API memory",
                        "source": "api-test",
                        "role": "user",
                        "metadata": {"case": "formal"},
                    },
                )
                search = client.post(
                    "/api/search/test",
                    json={
                        "query": "alpha",
                        "top_k": 1,
                        "retriever_id": "hybrid_search",
                    },
                )
                retrieval_logs = client.get("/api/retrieval-logs")
                chunks = client.get("/api/chunks")
                chunk_id = ingest.json()["chunk_ids"][0]
                eval_seed = client.post(
                    "/api/eval/seed",
                    json={
                        "query": "alpha",
                        "expected_chunk_ids": [chunk_id],
                        "tags": ["api"],
                    },
                )
                eval_queries = client.get("/api/eval/queries")
                eval_run = client.post(
                    "/api/eval/run",
                    json={
                        "eval_query_id": eval_seed.json()["eval_query"]["eval_query_id"],
                        "retriever_id": "hybrid_search",
                        "top_k": 1,
                    },
                )
                eval_runs = client.get("/api/eval/runs")
                eval_run_detail = client.get(
                    f"/api/eval/runs/{eval_run.json()['run']['eval_run_id']}"
                )
                chunk = client.get(f"/api/chunks/{chunk_id}")
                update = client.patch(
                    f"/api/chunks/{chunk_id}",
                    json={"content": "alpha API memory edited"},
                )
                reembed = client.post(f"/api/chunks/{chunk_id}/re-embedding")
                reindex = client.post(
                    "/api/reindex/embedding",
                    json={"scope": "all"},
                )
                reindex_job_id = reindex.json()["job"]["job_id"]
                deadline = time.time() + 3.0
                while time.time() < deadline:
                    current_job = next(
                        (
                            job
                            for job in service.list_reindex_jobs()["jobs"]
                            if job["job_id"] == reindex_job_id
                        ),
                        None,
                    )
                    if current_job and current_job["status"] in {
                        "completed",
                        "failed",
                        "partial_failed",
                    }:
                        break
                    time.sleep(0.02)
                reindex_jobs = client.get("/api/reindex/jobs")
                audit_logs = client.get("/api/audit/logs")
                visualization_chunks = client.get("/api/visualization/chunks")
                visualization_graph = client.get("/api/visualization/graph")
                hard_delete = client.delete(f"/api/chunks/{chunk_id}/hard")

                self.assertEqual(200, health.status_code)
                self.assertEqual("ok", health.json()["status"])
                self.assertEqual(200, ingest.status_code)
                self.assertTrue(ingest.json()["embedding"]["ok"])
                self.assertEqual(200, formal_ingest.status_code)
                self.assertFalse(formal_ingest.json()["duplicate"])
                self.assertEqual(200, search.status_code)
                self.assertEqual("hybrid", search.json()["mode"])
                self.assertEqual("webui_debug", search.json()["caller"])
                self.assertEqual("hybrid_search", search.json()["retriever_id"])
                self.assertEqual(200, retrieval_logs.status_code)
                self.assertEqual("webui_debug", retrieval_logs.json()["logs"][0]["caller"])
                self.assertEqual(
                    "hybrid_search",
                    retrieval_logs.json()["logs"][0]["retriever_id"],
                )
                self.assertEqual(200, eval_seed.status_code)
                self.assertTrue(eval_seed.json()["ok"])
                self.assertEqual(200, eval_queries.status_code)
                self.assertEqual(1, eval_queries.json()["count"])
                self.assertEqual(200, eval_run.status_code)
                self.assertEqual(1.0, eval_run.json()["run"]["recall_at_k"])
                self.assertEqual(200, eval_runs.status_code)
                self.assertEqual(1, eval_runs.json()["count"])
                self.assertEqual(200, eval_run_detail.status_code)
                self.assertEqual(200, chunks.status_code)
                self.assertEqual(3, chunks.json()["count"])
                self.assertEqual(200, chunk.status_code)
                self.assertEqual(chunk_id, chunk.json()["chunk"]["chunk_id"])
                self.assertEqual(200, update.status_code)
                self.assertEqual("needs_embedding", update.json()["chunk"]["status"])
                self.assertEqual(200, reembed.status_code)
                self.assertTrue(reembed.json()["ok"])
                self.assertEqual(200, reindex.status_code)
                self.assertIn(
                    reindex.json()["job"]["status"],
                    {"pending", "running", "completed"},
                )
                self.assertEqual(200, reindex_jobs.status_code)
                self.assertGreaterEqual(reindex_jobs.json()["count"], 1)
                self.assertEqual(200, audit_logs.status_code)
                self.assertGreaterEqual(audit_logs.json()["count"], 1)
                self.assertEqual(200, visualization_chunks.status_code)
                self.assertEqual("list_chunk_view", visualization_chunks.json()["view_id"])
                self.assertGreaterEqual(visualization_chunks.json()["count"], 3)
                self.assertEqual(200, visualization_graph.status_code)
                self.assertEqual("graph_knowledge_view", visualization_graph.json()["view_id"])
                self.assertGreaterEqual(visualization_graph.json()["count"]["nodes"], 3)
                self.assertEqual(200, hard_delete.status_code)
                self.assertTrue(hard_delete.json()["hard_deleted"])
            finally:
                service.close()


class McpServerTests(unittest.TestCase):
    def test_mcp_tools_call_rag_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            service = RagService(
                store=SQLiteBlobVectorStore(str(Path(tmpdir) / "mcp.db")),
                embedder=FakeEmbedder(),
                raw_md_dir=str(Path(tmpdir) / "raw-md"),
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
