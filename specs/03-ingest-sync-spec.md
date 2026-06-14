# 03-ingest-sync-spec.md — 原始对话写入与增量同步 Spec

## 功能

每次 Agent 发送原始对话给记忆系统时：

1. 先写入 `raw_messages`。
2. 追加到当天 Markdown：`data/raw-md/YYYY-MM-DD.md`。
3. 生成或更新 `documents`。
4. 进入 chunk pipeline。
5. 根据 content_hash 判断是否需要 embedding。

## 每日 Markdown 格式

```md
# 2026-06-13

## rawmsg_xxx
- time: 2026-06-13T10:00:00
- session_id: xxx
- role: user
- source: mcp

```text
原始对话内容
```
```

## API

```txt
POST /api/ingest/message
POST /api/ingest/batch
GET  /api/ingest/daily-md?date=YYYY-MM-DD
```

## 增量规则

- raw_text hash 未变：不重新 chunk。
- chunk content_hash 未变：不重新 embedding。
- chunk content_hash 变化：旧 embedding stale，新建 re_embedding job。

## 验收标准

- 同一天消息追加到同一个 md。
- 重复提交同内容不会重复 embedding。
- 修改内容后仅修改对应 chunk。
