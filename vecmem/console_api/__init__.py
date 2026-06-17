"""FastAPI routes for the RAG console."""

from .modules import create_modules_router
from .rag import create_rag_router

__all__ = ["create_modules_router", "create_rag_router"]
