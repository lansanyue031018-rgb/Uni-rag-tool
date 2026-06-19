"""FastAPI routes for the RAG console."""

from .interface import create_interface_router
from .modules import create_modules_router
from .rag import create_rag_router
from .visualization import create_visualization_router

__all__ = [
    "create_interface_router",
    "create_modules_router",
    "create_rag_router",
    "create_visualization_router",
]
