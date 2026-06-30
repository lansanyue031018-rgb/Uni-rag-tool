"""Runtime services used by pipeline stage implementations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from veccore.graph_rag.service import GraphRagService, build_default_graph_rag_service
from veccore.rag.service import RagService
from veccore.console_api.rag import get_default_rag_service


@dataclass(frozen=True)
class PipelineExecutionContext:
    rag_service_factory: Callable[[], RagService] = get_default_rag_service
    graph_service_factory: Callable[[], GraphRagService] = build_default_graph_rag_service

    @property
    def rag_service(self) -> RagService:
        return self.rag_service_factory()

    @property
    def graph_service(self) -> GraphRagService:
        return self.graph_service_factory()
