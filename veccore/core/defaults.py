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
            "离线定长分块器，支持块大小与重叠范围配置。",
            ["chunk", "offline", "overlap"],
        ),
        _placeholder(
            "markdown_heading_chunker",
            "Markdown Heading Chunker",
            "chunking",
            "按 Markdown 标题层级切分的预留分块器。",
            ["chunk", "markdown"],
        ),
        _placeholder(
            "semantic_llm_chunker",
            "Semantic LLM Chunker",
            "chunking",
            "基于 LLM 语义理解的预留分块模块。",
            ["chunk", "semantic", "llm"],
        ),
        _implemented(
            "openai_compatible_embedding",
            "OpenAI Compatible Embedding",
            "embedding",
            "兼容 OpenAI 接口的远程嵌入适配器。",
            ["embed", "dimension_probe"],
        ),
        _placeholder(
            "sentence_transformers",
            "Sentence Transformers",
            "embedding",
            "本地 sentence-transformers 嵌入适配器。",
            ["embed", "local"],
        ),
        _implemented(
            "sqlite_blob_vectorstore",
            "SQLite BLOB Vector Store",
            "vectorstore",
            "便携式 SQLite BLOB 向量存储适配器。",
            ["write", "delete", "search", "health"],
        ),
        _placeholder(
            "sqlite_vec",
            "sqlite-vec Vector Store",
            "vectorstore",
            "基于 sqlite-vec 的向量存储适配器。",
            ["write", "delete", "search", "health"],
        ),
        _placeholder(
            "pgvector",
            "pgvector",
            "vectorstore",
            "PostgreSQL pgvector 向量存储适配器。",
            ["write", "delete", "search", "health"],
        ),
        _implemented(
            "keyword_search",
            "Keyword Search",
            "retrieval",
            "基于 FTS 与关键词匹配的召回策略。",
            ["keyword", "fts"],
        ),
        _implemented(
            "semantic_search",
            "Semantic Search",
            "retrieval",
            "基于向量语义相似度的召回策略。",
            ["semantic"],
        ),
        _implemented(
            "fallback_keyword_only",
            "Fallback Keyword Only",
            "retrieval",
            "当嵌入或向量检索不可用时的关键词降级策略。",
            ["keyword", "fallback"],
        ),
        _implemented(
            "passthrough_reranker",
            "Passthrough Reranker",
            "rerank",
            "可观测的空操作重排器，用于串联 retrieve -> rerank -> response。",
            ["rerank", "passthrough"],
        ),
        _implemented(
            "hybrid_search",
            "Hybrid Search",
            "retrieval",
            "融合语义分数与关键词分数的混合召回策略。",
            ["semantic", "keyword", "bm25"],
        ),
        _implemented(
            "basic_metric_eval",
            "Basic Metric Eval",
            "evaluation",
            "执行 Recall@K、MRR 与 nDCG 的基础评估模块。",
            ["recall_at_k", "mrr", "ndcg"],
        ),
        _placeholder(
            "coming_soon_llm_judge_eval",
            "LLM Judge Eval",
            "evaluation",
            "基于 LLM 评判检索质量的预留评估模块。",
            ["llm_judge"],
        ),
        _implemented(
            "list_chunk_view",
            "Chunk List View",
            "visualization",
            "只读展示 chunk、原始消息、文档与嵌入状态的列表视图。",
            ["list", "lineage", "embedding_status"],
        ),
        _placeholder(
            "lineage_graph_view",
            "Lineage Graph View",
            "visualization",
            "最小化展示 raw_message -> document -> chunk -> embedding 的血缘图视图。",
            ["lineage", "graph"],
        ),
        _implemented(
            "graph_rag_store_sqlite",
            "Graph RAG SQLite Store",
            "vectorstore",
            "独立保存图节点、图边与后续图嵌入的 SQLite 存储。",
            ["graph_store", "nodes", "edges", "health"],
        ),
        _placeholder(
            "graph_semantic_segmenter",
            "Graph Semantic Segmenter",
            "chunking",
            "面向 Graph RAG 抽取输入的预留语义分段模块。",
            ["segment", "semantic", "coming_soon"],
        ),
        _placeholder(
            "graph_extractor_llm",
            "Graph Extractor LLM",
            "extraction",
            "基于 LLM 抽取主语、宾语、关系与证据句的预留模块。",
            ["extract", "llm", "coming_soon"],
        ),
        _implemented(
            "structured_graph_importer",
            "Structured Graph Importer",
            "extraction",
            "为首个 Graph RAG 闭环导入结构化节点与边。",
            ["import", "nodes", "edges"],
        ),
        _implemented(
            "wordbook_json_parser",
            "Wordbook JSON Parser",
            "chunking",
            "Parses structured wordbook JSON into generic Graph RAG nodes, edges, and virtual paths.",
            ["wordbook", "json", "graph", "virtual_path"],
        ),
        _implemented(
            "graph_vector_retriever",
            "Graph Vector Retriever",
            "retrieval",
            "执行图节点与图边嵌入检索，并扩展一跳子图。",
            ["retrieve", "graph_vector", "nodes", "edges"],
        ),
        _implemented(
            "graph_knowledge_view",
            "Graph Knowledge View",
            "visualization",
            "基于 Graph RAG 节点、边与检索子图的交互式图视图。",
            ["graph_view", "nodes", "edges"],
        ),
        _implemented(
            "generic_mcp_connector",
            "Generic MCP Connector",
            "agent_connector",
            "稳定的 MCP stdio 连接器，对外暴露 rag_health、rag_ingest_message 与 rag_search。",
            ["mcp", "stdio", "agent_safe"],
        ),
        _implemented(
            "codex_desktop_mcp_connector",
            "Codex Desktop MCP Connector",
            "agent_connector",
            "为本地 MCP stdio 服务准备的 Codex Desktop 配置包装层。",
            ["mcp", "codex_desktop", "agent_safe"],
        ),
        _implemented(
            "rest_api_connector",
            "REST API Connector",
            "agent_connector",
            "供脚本与后端客户端使用的 HTTP 连接器。",
            ["rest", "http", "agent_safe"],
        ),
        _placeholder(
            "openclaw_mcp_connector",
            "OpenClaw MCP Connector",
            "agent_connector",
            "面向 OpenClaw 风格工具协议的预留 MCP 连接器。",
            ["mcp", "openclaw"],
        ),
        _implemented(
            "mcp_stdio_transport",
            "MCP stdio Transport",
            "transport_adapter",
            "当前 MCP 服务使用的本地 stdio 传输适配器。",
            ["stdio", "local_process"],
        ),
        _implemented(
            "rest_http_transport",
            "REST HTTP Transport",
            "transport_adapter",
            "供本地控制台与脚本集成使用的 FastAPI REST 传输层。",
            ["http", "rest"],
        ),
        _placeholder(
            "websocket_transport",
            "WebSocket Transport",
            "transport_adapter",
            "面向实时事件流的预留 WebSocket 传输层。",
            ["websocket", "streaming"],
        ),
    ]
    for info in modules:
        registry.register(info)
    return registry
