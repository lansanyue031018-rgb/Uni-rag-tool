from __future__ import annotations

import unittest

from veccore.core.config import ModuleConfiguration
from veccore.core.defaults import build_default_registry
from veccore.core.registry import ModuleInfo, ModuleRegistry


class ModuleRegistryTests(unittest.TestCase):
    def test_register_and_list_by_category(self) -> None:
        registry = ModuleRegistry()
        registry.register(
            ModuleInfo(
                id="demo_embedding",
                name="Demo embedding",
                category="embedding",
                status="experimental",
                description="Test module",
                config_schema={"type": "object"},
                capabilities=["embed"],
            ),
            factory=lambda config: {"config": config},
        )

        modules = registry.list(category="embedding")

        self.assertEqual(["demo_embedding"], [module.id for module in modules])
        self.assertEqual([], registry.list(category="retrieval"))

    def test_duplicate_module_id_is_rejected(self) -> None:
        registry = ModuleRegistry()
        info = ModuleInfo(
            id="duplicate",
            name="Duplicate",
            category="embedding",
            status="coming_soon",
            description="Test module",
            config_schema={},
            capabilities=[],
        )
        registry.register(info)

        with self.assertRaisesRegex(ValueError, "already registered"):
            registry.register(info)

    def test_coming_soon_create_returns_friendly_result(self) -> None:
        registry = build_default_registry()

        result = registry.create("pgvector", {})

        self.assertFalse(result["ok"])
        self.assertEqual("COMING_SOON", result["code"])
        self.assertEqual("pgvector", result["module_id"])
        self.assertTrue(result["message"])

    def test_default_registry_contains_all_phase_one_categories(self) -> None:
        registry = build_default_registry()

        categories = {module.category for module in registry.list()}

        self.assertEqual(
            {
                "embedding",
                "chunking",
                "vectorstore",
                "retrieval",
                "rerank",
                "evaluation",
                "visualization",
                "extraction",
                "agent_connector",
                "transport_adapter",
            },
            categories,
        )
        implemented = {
            module.id: module.status
            for module in registry.list()
            if module.id
            in {
                "openai_compatible_embedding",
                "fixed_length_chunker",
                "sqlite_blob_vectorstore",
                "keyword_search",
                "semantic_search",
                "fallback_keyword_only",
                "passthrough_reranker",
                "generic_mcp_connector",
                "mcp_stdio_transport",
                "list_chunk_view",
                "graph_rag_store_sqlite",
                "structured_graph_importer",
                "wordbook_json_parser",
            }
        }
        self.assertEqual(
            {
                "openai_compatible_embedding",
                "fixed_length_chunker",
                "sqlite_blob_vectorstore",
                "keyword_search",
                "semantic_search",
                "fallback_keyword_only",
                "passthrough_reranker",
                "generic_mcp_connector",
                "mcp_stdio_transport",
                "list_chunk_view",
                "graph_rag_store_sqlite",
                "structured_graph_importer",
                "wordbook_json_parser",
            },
            set(implemented),
        )
        self.assertTrue(all(status == "experimental" for status in implemented.values()))


class ModuleConfigurationTests(unittest.TestCase):
    def test_stable_module_can_be_activated(self) -> None:
        registry = ModuleRegistry()
        registry.register(
            ModuleInfo(
                id="stable_retrieval",
                name="Stable retrieval",
                category="retrieval",
                status="stable",
                description="Test module",
                config_schema={},
                capabilities=["search"],
            ),
            factory=lambda config: config,
        )
        configuration = ModuleConfiguration(registry)

        result = configuration.activate({"retrieval": "stable_retrieval"})

        self.assertTrue(result["ok"])
        self.assertEqual(
            {"retrieval": "stable_retrieval"},
            dict(configuration.active_modules),
        )

    def test_coming_soon_module_cannot_be_activated(self) -> None:
        registry = build_default_registry()
        configuration = ModuleConfiguration(registry)

        result = configuration.activate({"vectorstore": "pgvector"})

        self.assertEqual(False, result["ok"])
        self.assertEqual("COMING_SOON", result["code"])
        self.assertEqual({}, configuration.active_modules)


if __name__ == "__main__":
    unittest.main()
