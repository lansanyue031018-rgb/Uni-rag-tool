"""Default pipeline profile definitions."""

from __future__ import annotations

from .stages import PipelineProfile, PipelineStage, StageModule


def _module(
    module_id: str,
    name: str,
    status: str,
    implementation_path: str,
    description: str,
    capabilities: tuple[str, ...] = (),
    disabled_reason: str | None = None,
) -> StageModule:
    return StageModule(
        module_id=module_id,
        name=name,
        status=status,  # type: ignore[arg-type]
        implementation_path=implementation_path,
        description=description,
        capabilities=capabilities,
        disabled_reason=disabled_reason,
    )


def build_vector_rag_profile() -> PipelineProfile:
    return PipelineProfile(
        profile_id="vector_rag",
        name="Vector RAG",
        description="文本进入后，依次经过分块、嵌入，再进行向量检索。",

        surfaces={
            "ingest": {
                "mode": "message_ingest",
                "primary_endpoint": "POST /api/ingest/message",
            },
            "management": {
                "mode": "chunk_management",
                "primary_endpoint": "GET /api/chunks",
            },
            "search": {
                "mode": "chunk_retrieval",
                "primary_endpoint": "POST /api/search/test",
            },
            "memory": {
                "mode": "chunk_lineage",
                "primary_endpoints": [
                    "GET /api/visualization/chunks",
                    "GET /api/visualization/graph",
                ],
            },
            "reindex": {
                "mode": "embedding_reindex",
                "primary_endpoint": "POST /api/reindex/embedding",
            },
            "eval": {
                "mode": "retrieval_eval",
                "primary_endpoint": "POST /api/eval/run",
            },
        },
        stages=(
            PipelineStage(
                "ingest",
                "Ingest",
                "raw_message_ingest",
                (
                    _module(
                        "raw_message_ingest",
                        "Raw Message Ingest",
                        "experimental",
                        "veccore.pipelines.vector_rag.ingest_message",
                        "Writes raw messages, documents, chunks, and daily markdown.",
                        ("text", "document", "raw_message"),
                    ),
                ),
                10,
            ),
            PipelineStage(
                "segmentation",
                "Segmentation / Chunking",
                "fixed_length_chunker",
                (
                    _module(
                        "fixed_length_chunker",
                        "Fixed Length Chunker",
                        "experimental",
                        "veccore.pipelines.vector_rag.fixed_length_chunk",
                        "Offline deterministic text chunking.",
                        ("chunk", "offline", "overlap"),
                    ),
                    _module(
                        "semantic_llm_chunker",
                        "Semantic LLM Chunker",
                        "coming_soon",
                        "veccore.pipelines.vector_rag.fixed_length_chunk",
                        "Future LLM-assisted semantic chunking.",
                        ("chunk", "semantic", "llm"),
                        "Not implemented yet.",
                    ),
                ),
                20,
            ),
            PipelineStage(
                "extraction",
                "Extraction",
                "no_extraction_passthrough",
                (
                    _module(
                        "no_extraction_passthrough",
                        "No Extraction Passthrough",
                        "stable",
                        "veccore.pipelines.vector_rag.no_extraction_passthrough",
                        "Vector RAG stores chunks directly without graph extraction.",
                        ("passthrough",),
                    ),
                ),
                30,
            ),
            PipelineStage(
                "embedding",
                "Embedding",
                "openai_compatible_embedding",
                (
                    _module(
                        "openai_compatible_embedding",
                        "OpenAI Compatible Embedding",
                        "experimental",
                        "veccore.pipelines.vector_rag.embed_chunks",
                        "Embeds text chunks through an OpenAI-compatible API.",
                        ("embed", "remote"),
                    ),
                ),
                40,
            ),
            PipelineStage(
                "store",
                "Store",
                "sqlite_blob_vectorstore",
                (
                    _module(
                        "sqlite_blob_vectorstore",
                        "SQLite BLOB Vector Store",
                        "experimental",
                        "veccore.pipelines.vector_rag.store_chunks",
                        "Stores chunks and vectors in the ordinary RAG SQLite database.",
                        ("sqlite", "vector", "chunks"),
                    ),
                ),
                50,
            ),
            PipelineStage(
                "retrieval",
                "Retrieval",
                "semantic_search",
                (
                    _module(
                        "semantic_search",
                        "Semantic Search",
                        "experimental",
                        "veccore.pipelines.vector_rag.search_chunks",
                        "Cosine search over embedded chunks.",
                        ("semantic",),
                    ),
                    _module(
                        "hybrid_search",
                        "Hybrid Search",
                        "experimental",
                        "veccore.pipelines.vector_rag.search_chunks",
                        "Semantic and keyword score fusion.",
                        ("semantic", "keyword"),
                    ),
                    _module(
                        "fallback_keyword_only",
                        "Fallback Keyword Only",
                        "experimental",
                        "veccore.pipelines.vector_rag.search_chunks",
                        "Keyword fallback when embeddings are unavailable.",
                        ("keyword", "fallback"),
                    ),
                ),
                60,
            ),
            PipelineStage(
                "rerank",
                "Rerank",
                "passthrough_reranker",
                (
                    _module(
                        "passthrough_reranker",
                        "Passthrough Reranker",
                        "experimental",
                        "veccore.pipelines.vector_rag.rerank_passthrough",
                        "Observable no-op reranker.",
                        ("passthrough", "rerank"),
                    ),
                ),
                70,
            ),
            PipelineStage(
                "visualization",
                "Visualization",
                "list_chunk_view",
                (
                    _module(
                        "list_chunk_view",
                        "Chunk Lineage View",
                        "experimental",
                        "veccore.pipelines.vector_rag.visualize_lineage",
                        "Shows raw message, document, chunk, and embedding lineage.",
                        ("lineage", "chunks"),
                    ),
                ),
                80,
            ),
            PipelineStage(
                "eval",
                "Eval",
                "basic_metric_eval",
                (
                    _module(
                        "basic_metric_eval",
                        "Basic Metric Eval",
                        "experimental",
                        "veccore.pipelines.vector_rag.run_basic_eval",
                        "Runs Recall@K, MRR, and nDCG over chunk retrieval.",
                        ("recall_at_k", "mrr", "ndcg"),
                    ),
                ),
                90,
            ),
        ),
    )


def build_graph_rag_profile() -> PipelineProfile:
    return PipelineProfile(
        profile_id="graph_rag",
        name="Graph RAG",
        description="结构化图导入后，依次完成节点/边嵌入，再执行图检索。",

        surfaces={
            "ingest": {
                "mode": "graph_structured_import",
                "primary_endpoints": [
                    "POST /api/graph-rag/import/csv",
                    "POST /api/graph-rag/import/structured",
                    "POST /api/graph-rag/import/wordbook-json",
                ],
            },
            "management": {
                "mode": "node_edge_management",
                "primary_endpoints": [
                    "GET /api/graph-rag/nodes",
                    "GET /api/graph-rag/edges",
                ],
            },
            "search": {
                "mode": "graph_vector_retrieval",
                "primary_endpoint": "POST /api/graph-rag/search",
            },
            "memory": {
                "mode": "graph_knowledge_view",
                "primary_endpoint": "GET /api/graph-rag/nodes/{node_id}/neighbors",
            },
            "reindex": {
                "mode": "graph_embedding_reindex",
                "primary_endpoint": "POST /api/graph-rag/embeddings/reindex",
            },
            "eval": {
                "mode": "graph_eval_placeholder",
                "primary_endpoint": None,
            },
        },
        stages=(
            PipelineStage(
                "ingest",
                "Ingest",
                "csv_graph_importer",
                (
                    _module(
                        "csv_graph_importer",
                        "CSV Graph Importer",
                        "experimental",
                        "veccore.pipelines.graph_rag.import_csv",
                        "Imports node and edge tables from CSV text.",
                        ("csv", "nodes", "edges"),
                    ),
                    _module(
                        "structured_graph_importer",
                        "Structured Graph Importer",
                        "experimental",
                        "veccore.pipelines.graph_rag.import_structured",
                        "Imports structured JSON nodes and edges.",
                        ("json", "nodes", "edges"),
                    ),
                    _module(
                        "wordbook_json_parser",
                        "Wordbook JSON Parser",
                        "experimental",
                        "veccore.pipelines.graph_rag.import_wordbook_json",
                        "Parses wordbook JSON into generic Graph RAG nodes and edges.",
                        ("json", "wordbook", "nodes", "edges", "virtual_path"),
                    ),
                ),
                10,
            ),
            PipelineStage(
                "segmentation",
                "Segmentation",
                "structured_table_no_segmentation",
                (
                    _module(
                        "structured_table_no_segmentation",
                        "Structured Table Passthrough",
                        "stable",
                        "veccore.pipelines.graph_rag.structured_table_no_segmentation",
                        "Structured node/edge tables do not need fixed text chunking.",
                        ("structured", "passthrough"),
                    ),
                    _module(
                        "wordbook_json_parser",
                        "Wordbook JSON Parser",
                        "experimental",
                        "veccore.pipelines.graph_rag.import_wordbook_json",
                        "Structured wordbook JSON is parsed into graph nodes and edges before embedding.",
                        ("json", "wordbook", "virtual_path"),
                    ),
                    _module(
                        "graph_semantic_segmenter",
                        "Graph Semantic Segmenter",
                        "coming_soon",
                        "veccore.pipelines.graph_rag.extract_graph_later_placeholder",
                        "Future semantic segmentation before LLM graph extraction.",
                        ("semantic", "llm"),
                        "Not implemented yet.",
                    ),
                ),
                20,
            ),
            PipelineStage(
                "extraction",
                "Extraction",
                "structured_graph_importer",
                (
                    _module(
                        "structured_graph_importer",
                        "Structured Graph Importer",
                        "experimental",
                        "veccore.pipelines.graph_rag.import_structured",
                        "Uses already structured nodes and edges as extraction output.",
                        ("structured", "nodes", "edges"),
                    ),
                    _module(
                        "graph_extractor_llm",
                        "Graph Extractor LLM",
                        "coming_soon",
                        "veccore.pipelines.graph_rag.extract_graph_later_placeholder",
                        "Future subject, predicate, object, evidence extractor.",
                        ("llm", "triple"),
                        "Not implemented yet.",
                    ),
                ),
                30,
            ),
            PipelineStage(
                "embedding",
                "Embedding",
                "graph_node_edge_embedding",
                (
                    _module(
                        "graph_node_edge_embedding",
                        "Graph Node/Edge Embedding",
                        "experimental",
                        "veccore.pipelines.graph_rag.embed_graph_nodes_edges",
                        "Embeds graph nodes and edges into the independent Graph RAG SQLite index.",
                        ("graph", "embed"),
                    ),
                ),
                40,
            ),
            PipelineStage(
                "store",
                "Store",
                "graph_rag_store_sqlite",
                (
                    _module(
                        "graph_rag_store_sqlite",
                        "Graph RAG SQLite Store",
                        "experimental",
                        "veccore.pipelines.graph_rag.store_graph",
                        "Stores graph nodes and edges in the independent Graph RAG database.",
                        ("sqlite", "nodes", "edges"),
                    ),
                ),
                50,
            ),
            PipelineStage(
                "retrieval",
                "Retrieval",
                "graph_node_edge_browser",
                (
                    _module(
                        "graph_node_edge_browser",
                        "Graph Node/Edge Browser",
                        "experimental",
                        "veccore.pipelines.graph_rag.browse_graph",
                        "Browse node detail and one-hop neighbors before graph vector search exists.",
                        ("browse", "one_hop"),
                    ),
                    _module(
                        "graph_vector_retriever",
                        "Graph Vector Retriever",
                        "experimental",
                        "veccore.pipelines.graph_rag.search_graph",
                        "Retrieves graph nodes and edges by embedding similarity and expands one-hop subgraphs.",
                        ("graph_vector", "retrieve"),
                    ),
                ),
                60,
            ),
            PipelineStage(
                "rerank",
                "Rerank",
                "graph_passthrough_reranker",
                (
                    _module(
                        "graph_passthrough_reranker",
                        "Graph Passthrough Reranker",
                        "experimental",
                        "veccore.pipelines.graph_rag.rerank_graph_passthrough",
                        "Passes graph browse/retrieval output through unchanged.",
                        ("passthrough",),
                    ),
                ),
                70,
            ),
            PipelineStage(
                "visualization",
                "Visualization",
                "graph_knowledge_view",
                (
                    _module(
                        "graph_knowledge_view",
                        "Graph Knowledge View",
                        "experimental",
                        "veccore.pipelines.graph_rag.visualize_graph",
                        "Shows graph nodes, edges, and one-hop neighbors in Memory Map.",
                        ("graph", "nodes", "edges"),
                    ),
                ),
                80,
            ),
            PipelineStage(
                "eval",
                "Eval",
                "graph_basic_eval",
                (
                    _module(
                        "graph_basic_eval",
                        "Graph Basic Eval",
                        "coming_soon",
                        "veccore.pipelines.graph_rag.graph_eval_later_placeholder",
                        "Future graph retrieval evaluation.",
                        ("eval", "graph"),
                        "Not implemented yet.",
                    ),
                ),
                90,
            ),
        ),
    )
