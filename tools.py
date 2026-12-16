from __future__ import annotations

import importlib.util
import inspect
import json
from pathlib import Path
from typing import Any

from department import Department


class Tools:
    """Tools klasöründeki alt klasörlerden tool'ları dinamik yükleyen ve yöneten sınıf."""

    ENTRY_FILENAMES = ("tool.py", "main.py")
    FUNC_NAMES = ("run", "execute", "main")
    SCHEMA_NAMES = ("SCHEMA", "TOOL_SCHEMA", "schema")

    def __init__(
        self,
        department_manager: Department | None = None,
        tools_dir: str = "Tools",
    ):
        self.dept = department_manager
        self.tools_dir = Path(tools_dir)
        # {tool_name: {"func": callable, "schema": dict, "path": Path}}
        self.registry: dict[str, dict[str, Any]] = {}
        self.load_tools()

    def _find_entry_file(self, tool_folder: Path) -> Path | None:
        """Tool klasörü içindeki çalıştırılabilir Python dosyasını bulur."""
        for name in self.ENTRY_FILENAMES:
            candidate = tool_folder / name
            if candidate.is_file():
                return candidate

        same_name = tool_folder / f"{tool_folder.name}.py"
        if same_name.is_file():
            return same_name

        py_files = sorted(
            f for f in tool_folder.iterdir() if f.is_file() and f.suffix == ".py"
        )
        return py_files[0] if py_files else None

    def _default_schema(self, tool_name: str, func: Any, doc: str = "") -> dict[str, Any]:
        """Şema tanımlanmamışsa fonksiyon imzasından temel bir tool şeması üretir."""
        sig = inspect.signature(func)
        properties: dict[str, Any] = {}
        required: list[str] = []

        for param_name, param in sig.parameters.items():
            if param_name in ("department_manager", "dept", "ctx", "context"):
                continue

            py_type = param.annotation
            json_type = "string"
            if py_type is int:
                json_type = "integer"
            elif py_type is float:
                json_type = "number"
            elif py_type is bool:
                json_type = "boolean"
            elif py_type in (list, dict):
                json_type = "object" if py_type is dict else "array"

            properties[param_name] = {
                "type": json_type,
                "description": f"{param_name} parametresi",
            }
            if param.default is inspect.Parameter.empty:
                required.append(param_name)

        return {
            "type": "function",
            "function": {
                "name": tool_name,
                "description": doc.strip() or f"{tool_name} aracını çalıştırır.",
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }

    def load_tools(self) -> list[str]:
        """Tools klasöründeki alt klasörleri tarayıp tüm tool'ları yükler."""
        self.registry.clear()

        if not self.tools_dir.exists() or not self.tools_dir.is_dir():
            return []

        for item in sorted(self.tools_dir.iterdir()):
            if not item.is_dir() or item.name.startswith((".", "__")):
                continue

            entry_file = self._find_entry_file(item)
            if not entry_file:
                continue

            module_name = f"dynamic_tool_{item.name}"
            spec = importlib.util.spec_from_file_location(module_name, entry_file)
            if not spec or not spec.loader:
                continue

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            func = None
            for fn_name in self.FUNC_NAMES:
                candidate_fn = getattr(module, fn_name, None)
                if callable(candidate_fn):
                    func = candidate_fn
                    break

            if func is None:
                continue

            schema = None
            for sc_name in self.SCHEMA_NAMES:
                candidate_sc = getattr(module, sc_name, None)
                if isinstance(candidate_sc, dict):
                    schema = candidate_sc
                    break

            if schema is None:
                schema_json = item / "schema.json"
                if schema_json.is_file():
                    schema = json.loads(schema_json.read_text(encoding="utf-8"))

            tool_name = item.name
            if schema is None:
                schema = self._default_schema(
                    tool_name=tool_name,
                    func=func,
                    doc=func.__doc__ or module.__doc__ or "",
                )
            else:
                # Klasör adıyla fonksiyon şeması adını tutarlı tut
                fn_block = schema.setdefault("function", {})
                fn_block.setdefault("name", tool_name)

            self.registry[tool_name] = {
                "func": func,
                "schema": schema,
                "path": item,
            }

        return list(self.registry.keys())

    def list_tools(self) -> list[str]:
        """Yüklü tool isimlerini döndürür."""
        return list(self.registry.keys())

    def get_schemas(self) -> list[dict[str, Any]]:
        """Yüklü tüm tool'ların Ollama / OpenAI uyumlu şemalarını döndürür."""
        return [entry["schema"] for entry in self.registry.values()]

    def execute(self, tool_name: str, arguments: dict[str, Any] | None = None) -> str:
        """İlgili tool klasöründeki fonksiyonu çalıştırır ve sonucu string döndürür."""
        args = arguments or {}
        entry = self.registry.get(tool_name)

        if not entry:
            return json.dumps(
                {"error": f"'{tool_name}' adında yüklü bir tool bulunamadı."},
                ensure_ascii=False,
            )

        func = entry["func"]
        sig = inspect.signature(func)

        call_kwargs: dict[str, Any] = {}
        # Fonksiyon department_manager parametresi kabul ediyorsa otomatik ver
        if "department_manager" in sig.parameters and self.dept is not None:
            call_kwargs["department_manager"] = self.dept

        # Parametre tek bir dict/args bekliyorsa (örn. def run(arguments: dict))
        params = [
            p for p in sig.parameters.values()
            if p.name not in ("department_manager", "dept", "ctx", "context")
        ]
        if len(params) == 1 and params[0].name in ("arguments", "args", "payload"):
            result = func(args, **call_kwargs)
        else:
            # Sadece fonksiyonun kabul ettiği argümanları geçir
            accepted = {
                k: v for k, v in args.items() if k in sig.parameters
            }
            result = func(**accepted, **call_kwargs)

        if isinstance(result, str):
            return result
        return json.dumps(result, ensure_ascii=False)