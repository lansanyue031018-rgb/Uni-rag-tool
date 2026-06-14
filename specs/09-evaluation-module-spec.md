# 09-evaluation-module-spec.md — Evaluation 模块 Spec

## 目标

评估 RAG 召回效果，支持 Recall@K、MRR、nDCG，后续扩展 LLM Judge。

## 数据表

```sql
CREATE TABLE eval_queries (
  id TEXT PRIMARY KEY,
  query TEXT NOT NULL,
  expected_chunk_ids_json TEXT NOT NULL,
  tags_json TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE eval_runs (
  id TEXT PRIMARY KEY,
  eval_query_id TEXT NOT NULL,
  top_k INTEGER NOT NULL,
  retrieved_chunk_ids_json TEXT NOT NULL,
  recall_at_k REAL,
  mrr REAL,
  ndcg REAL,
  vector_store TEXT,
  embedding_model TEXT,
  retriever TEXT,
  created_at TEXT NOT NULL
);
```

## 指标

- Recall@K：前 K 个结果命中相关 chunk 的比例。
- MRR：第一个相关结果排名的倒数。
- nDCG：考虑排序位置的归一化折损累计增益。

## 模块

- `basic_metric_eval`
- `coming_soon_llm_judge_eval`
- `coming_soon_pairwise_eval`

## 验收标准

- 可创建 eval query。
- 可运行指定 retriever 的评估。
- 可比较不同检索策略结果。
