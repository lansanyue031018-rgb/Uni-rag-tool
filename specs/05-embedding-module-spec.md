# 05-embedding-module-spec.md — Embedding 模块 Spec

## 目标

支持多种 embedding 实现，并允许后台切换。

## 初期模块

- `openai_compatible_embedding`：兼容 OpenAI embeddings API。
- `sentence_transformers_local`：本地 sentence-transformers + numpy。
- `fallback_hash_embedding`：降级用，效果差但可保持系统运行。
- `coming_soon_bge_m3`：占位。

## 接口

```python
class Embedder:
    id: str
    model_id: str
    dimension: int
    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...
    def health(self) -> dict: ...
```

## 维度变化规则

当用户切换 embedding 模型：

1. 新模型返回 dimension。
2. 系统检查当前 vector index dimension。
3. 若不一致：
   - UI 提醒：旧向量库不可直接复用。
   - 设置 `vector_index.status = incompatible`。
   - 如果 `auto_reembed_on_model_change=true`，自动创建全量 re-embedding 任务。
   - 如果为 false，只提示用户手动执行。

## 验收标准

- embedding health 可检查。
- 维度变化能被检测。
- 失败时可进入 fallback 模块。
