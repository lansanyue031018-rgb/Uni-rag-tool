"""Default Phase 1 module registrations."""

from __future__ import annotations

from .registry import ModuleInfo, ModuleRegistry


def _placeholder(
    module_id: str,
    name: str,
    category: str,
    description: str,
    capabilities: list[str],
) -> ModuleInfo:
    return ModuleInfo(
        id=module_id,
        name=name,
        category=category,
        status="coming_soon",
        description=description,
        config_schema={"type": "object", "properties": {}},
        capabilities=capabilities,
    )


def _implemented(
    module_id: str,
    name: str,
    category: str,
    description: str,
    capabilities: list[str],
) -> ModuleInfo:
    return ModuleInfo(
        id=module_id,
        name=name,
        category=category,
        status="experimental",
        description=description,
        config_schema={"type": "object", "properties": {}},
        capabilities=capabilities,
    )


def build_default_registry() -> ModuleRegistry:
    registry = ModuleRegistry()
    modules = [
        _implemented(
            "fixed_length_chunker",
            "Fixed Length Chunker",
            "chunking",
            "Offline deterministic chunker with configurable size and overlap.",
            ["chunk", "offline", "overlap"],
        ),
        _placeholder(
            "markdown_heading_chunker",
            "Markdown Heading Chunker",
            "chunking",
            "Future markdown heading based chunker.",
            ["chunk", "markdown"],
        ),
        _placeholder(
            "semantic_llm_chunker",
            "Semantic LLM Chunker",
            "chunking",
            "Future LLM-assisted semantic chunking module.",
            ["chunk", "semantic", "llm"],
        ),
        _implemented(
            "openai_compatible_embedding",
            "OpenAI Compatible Embedding",
            "embedding",
            "OpenAI-compatible remote embedding adapter.",
            ["embed", "dimension_probe"],
        ),
        _placeholder(
            "sentence_transformers",
            "Sentence Transformers",
            "embedding",
            "Local sentence-transformers embedding adapter.",
            ["embed", "local"],
        ),
        _implemented(
            "sqlite_blob_vectorstore",
            "SQLite BLOB Vector Store",
            "vectorstore",
            "Portable SQLite BLOB vector storage adapter.",
            ["write", "delete", "search", "health"],
        ),
        _placeholder(
            "sqlite_vec",
            "sqlite-vec Vector Store",
            "vectorstore",
            "sqlite-vec backed vector storage adapter.",
            ["write", "delete", "search", "health"],
        ),
        _placeholder(
            "pgvector",
            "pgvector",
            "vectorstore",
            "PostgreSQL pgvector storage adapter.",
            ["write", "delete", "search", "health"],
        ),
        _implemented(
            "keyword_search",
            "Keyword Search",
            "retrieval",
            "FTS and keyword retrieval strategy.",
            ["keyword", "fts"],
        ),
        _implemented(
            "semantic_search",
            "Semantic Search",
            "retrieval",
            "Vector semantic retrieval strategy.",
            ["semantic"],
        ),
        _implemented(
            "fallback_keyword_only",
            "Fallback Keyword Only",
            "retrieval",
            "Keyword-only fallback when embedding or vector search is unavailable.",
            ["keyword", "fallback"],
        ),
        _implemented(
            "passthrough_reranker",
            "Passthrough Reranker",
            "rerank",
            "Observable no-op reranker for retrieve -> rerank -> response.",
            ["rerank", "passthrough"],
        ),
        _implemented(
            "hybrid_search",
            "Hybrid Search",
            "retrieval",
            "Combined semantic and keyword retrieval strategy.",
            ["semantic", "keyword", "bm25"],
        ),
        _implemented(
            "basic_metric_eval",
            "Basic Metric Eval",
            "evaluation",
            "Recall@K, MRR and nDCG evaluation module.",
            ["recall_at_k", "mrr", "ndcg"],
        ),
        _placeholder(
            "coming_soon_llm_judge_eval",
            "LLM Judge Eval",
            "evaluation",
            "LLM-based retrieval quality evaluation.",
            ["llm_judge"],
        ),
        _implemented(
            "list_chunk_view",
            "Chunk List View",
            "visualization",
            "Read-only chunk, raw message, document, and embedding status view.",
            ["list", "lineage", "embedding_status"],
        ),
        _placeholder(
            "graph_knowledge_view",
            "Knowledge Graph View",
            "visualization",
            "Graph-based knowledge visualization.",
            ["graph"],
        ),
        _implemented(
            "generic_mcp_connector",
            "Generic MCP Connector",
            "agent_connector",
            "Stable MCP stdio connector exposing rag_health, rag_ingest_message, and rag_search.",
            ["mcp", "stdio", "agent_safe"],
        ),
        _implemented(
            "codex_desktop_mcp_connector",
            "Codex Desktop MCP Connector",
            "agent_connector",
            "Codex Desktop config wrapper for the local MCP stdio service.",
            ["mcp", "codex_desktop", "agent_safe"],
        ),
        _implemented(
            "rest_api_connector",
            "REST API Connector",
            "agent_connector",
            "HTTP connector for scripts and backend clients.",
            ["rest", "http", "agent_safe"],
        ),
        _placeholder(
            "openclaw_mcp_connector",
            "OpenClaw MCP Connector",
            "agent_connector",
            "Future OpenClaw-style MCP connector.",
            ["mcp", "openclaw"],
        ),
        _implemented(
            "mcp_stdio_transport",
            "MCP stdio Transport",
            "transport_adapter",
            "Local stdio transport used by the current MCP server.",
            ["stdio", "local_process"],
        ),
        _implemented(
            "rest_http_transport",
            "REST HTTP Transport",
            "transport_adapter",
            "FastAPI REST transport for local console and script integration.",
            ["http", "rest"],
        ),
        _placeholder(
            "websocket_transport",
            "WebSocket Transport",
            "transport_adapter",
            "Future real-time event transport.",
            ["websocket", "streaming"],
        ),
    ]
    for info in modules:
        registry.register(info)
    return registry
