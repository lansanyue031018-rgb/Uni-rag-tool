"""Module metadata and registry primitives."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Literal, Mapping

ModuleStatus = Literal["stable", "experimental", "coming_soon", "disabled"]
ModuleFactory = Callable[[dict[str, Any]], Any]

COMING_SOON_RESULT = {
    "ok": False,
    "code": "COMING_SOON",
    "message": "该模块敬请期待",
}


@dataclass(frozen=True)
class ModuleInfo:
    id: str
    name: str
    category: str
    status: ModuleStatus
    description: str
    config_schema: Mapping[str, Any] = field(default_factory=dict)
    capabilities: tuple[str, ...] | list[str] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("module id is required")
        if not self.name.strip():
            raise ValueError("module name is required")
        if not self.category.strip():
            raise ValueError("module category is required")
        if self.status not in {"stable", "experimental", "coming_soon", "disabled"}:
            raise ValueError(f"unsupported module status: {self.status}")

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["config_schema"] = dict(self.config_schema)
        data["capabilities"] = list(self.capabilities)
        return data


@dataclass(frozen=True)
class _RegisteredModule:
    info: ModuleInfo
    factory: ModuleFactory | None


class ModuleRegistry:
    def __init__(self) -> None:
        self._modules: dict[str, _RegisteredModule] = {}

    def register(
        self,
        info: ModuleInfo,
        factory: ModuleFactory | None = None,
    ) -> None:
        if info.id in self._modules:
            raise ValueError(f"module id already registered: {info.id}")
        self._modules[info.id] = _RegisteredModule(info=info, factory=factory)

    def get(self, module_id: str) -> ModuleInfo | None:
        registered = self._modules.get(module_id)
        return registered.info if registered else None

    def list(self, category: str | None = None) -> list[ModuleInfo]:
        modules = [
            registered.info
            for registered in self._modules.values()
            if category is None or registered.info.category == category
        ]
        return sorted(modules, key=lambda info: (info.category, info.id))

    def create(self, module_id: str, config: dict[str, Any]) -> Any:
        registered = self._modules.get(module_id)
        if registered is None:
            return {
                "ok": False,
                "code": "MODULE_NOT_FOUND",
                "message": f"未找到模块: {module_id}",
                "module_id": module_id,
            }
        if registered.info.status == "coming_soon":
            return {**COMING_SOON_RESULT, "module_id": module_id}
        if registered.info.status == "disabled":
            return {
                "ok": False,
                "code": "MODULE_DISABLED",
                "message": "该模块当前已禁用",
                "module_id": module_id,
            }
        if registered.factory is None:
            return {
                "ok": False,
                "code": "MODULE_UNAVAILABLE",
                "message": "该模块尚未提供实现工厂",
                "module_id": module_id,
            }
        return registered.factory(dict(config))
