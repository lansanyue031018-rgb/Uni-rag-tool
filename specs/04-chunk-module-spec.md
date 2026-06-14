# 04-chunk-module-spec.md — Chunk 模块 Spec

## 模块目标

把 raw message / document 切成可检索、可编辑、可追溯的 chunk。

## 模块实现

第一阶段实现：

- `simple_message_chunker`：一条 message 一个 chunk。
- `markdown_heading_chunker`：按 Markdown 标题切块。
- `coming_soon_semantic_chunker`：语义切块占位。

## 接口

```python
class Chunker:
    id: str
    def chunk_document(self, document: Document) -> list[ChunkDraft]: ...
    def chunk_message(self, message: RawMessage) -> list[ChunkDraft]: ...
```

## Chunk 状态

- `active`
- `needs_embedding`
- `embedded`
- `stale`
- `deleted`

## 验收标准

- chunk 可查看。
- chunk 可编辑。
- 编辑后自动标记 `needs_embedding`。
- 保留 raw_message_id / document_id 来源。
