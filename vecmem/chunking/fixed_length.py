"""Fixed length offline chunking module."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChunkDraft:
    content: str
    chunk_index: int
    start_char: int
    end_char: int
    metadata: dict[str, object]


class FixedLengthChunker:
    """Split text by character count with optional overlap.

    This module is intentionally offline and deterministic. It gives the local
    tool a real chunking node now, while leaving semantic LLM chunking for a
    later module.
    """

    chunker_id = "fixed_length_chunker"

    def __init__(self, *, chunk_size: int = 1200, overlap: int = 120) -> None:
        self.chunk_size = max(1, int(chunk_size))
        self.overlap = max(0, min(int(overlap), self.chunk_size - 1))

    def chunk_text(self, content: str) -> list[ChunkDraft]:
        clean_content = content.strip()
        if not clean_content:
            return []
        if len(clean_content) <= self.chunk_size:
            return [
                ChunkDraft(
                    content=clean_content,
                    chunk_index=0,
                    start_char=0,
                    end_char=len(clean_content),
                    metadata={"chunker_id": self.chunker_id},
                )
            ]

        drafts: list[ChunkDraft] = []
        start = 0
        index = 0
        step = self.chunk_size - self.overlap
        while start < len(clean_content):
            end = min(start + self.chunk_size, len(clean_content))
            text = clean_content[start:end].strip()
            if text:
                drafts.append(
                    ChunkDraft(
                        content=text,
                        chunk_index=index,
                        start_char=start,
                        end_char=end,
                        metadata={
                            "chunker_id": self.chunker_id,
                            "start_char": start,
                            "end_char": end,
                        },
                    )
                )
                index += 1
            if end >= len(clean_content):
                break
            start += step
        return drafts
