"""In-memory active-module configuration for the Phase 1 registry."""

from __future__ import annotations

from types import MappingProxyType
from typing import Mapping

from .registry import COMING_SOON_RESULT, ModuleRegistry


class ModuleConfiguration:
    def __init__(
        self,
        registry: ModuleRegistry,
        active_modules: Mapping[str, str] | None = None,
    ) -> None:
        self._registry = registry
        self._active_modules = dict(active_modules or {})

    @property
    def active_modules(self) -> Mapping[str, str]:
        return MappingProxyType(self._active_modules)

    def activate(self, requested: Mapping[str, str]) -> dict[str, object]:
        next_active = dict(self._active_modules)
        for category, module_id in requested.items():
            info = self._registry.get(module_id)
            if info is None:
                return {
                    "ok": False,
                    "code": "MODULE_NOT_FOUND",
                    "message": f"未找到模块: {module_id}",
                    "module_id": module_id,
                }
            if info.category != category:
                return {
                    "ok": False,
                    "code": "CATEGORY_MISMATCH",
                    "message": f"模块 {module_id} 不属于分类 {category}",
                    "module_id": module_id,
                }
            if info.status == "coming_soon":
                return {**COMING_SOON_RESULT, "module_id": module_id}
            if info.status == "disabled":
                return {
                    "ok": False,
                    "code": "MODULE_DISABLED",
                    "message": "该模块当前已禁用",
                    "module_id": module_id,
                }
            next_active[category] = module_id

        self._active_modules = next_active
        return {
            "ok": True,
            "active_modules": dict(self._active_modules),
        }
