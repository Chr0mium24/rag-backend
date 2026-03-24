from __future__ import annotations

import importlib
import os
import sys
import threading
import types
from pathlib import Path
from typing import Any

from adapters.common import AdapterConfigError, ensure_vendor_on_path

_XHS_INIT_LOCK = threading.Lock()
_XHS_INITIALIZED = False


def _load_xhs_util_module(vendor_dir: Path) -> None:
    module_name = "xhs_utils.xhs_util"
    if module_name in sys.modules:
        return

    module_path = vendor_dir / "xhs_utils" / "xhs_util.py"
    if not module_path.exists():
        raise AdapterConfigError(
            message="xhs util module file not found",
            provider="xhs",
            operation="load_runtime",
            details={"path": str(module_path)},
        )

    xs_path = (vendor_dir / "static" / "xhs_xs_xsc_56.js").as_posix()
    xray_path = (vendor_dir / "static" / "xhs_xray.js").as_posix()
    crypto_js_path = (vendor_dir / "node_modules" / "crypto-js").as_posix()
    pack1_path = (vendor_dir / "static" / "xhs_xray_pack1.js").as_posix()
    pack2_path = (vendor_dir / "static" / "xhs_xray_pack2.js").as_posix()
    source = module_path.read_text(encoding="utf-8")
    xs_replacement = (
        f"open(r'{xs_path}', 'r', encoding='utf-8').read()"
        f".replace('require(\"crypto-js\")', 'require(\"{crypto_js_path}\")')"
    )
    xray_replacement = (
        f"open(r'{xray_path}', 'r', encoding='utf-8').read()"
        f".replace(\"require('../static/xhs_xray_pack1.js');\", \"require('{pack1_path}');\")"
        f".replace(\"require('./static/xhs_xray_pack1.js');\", \"require('{pack1_path}');\")"
        f".replace(\"require('../static/xhs_xray_pack2.js');\", \"require('{pack2_path}');\")"
        f".replace(\"require('./static/xhs_xray_pack2.js');\", \"require('{pack2_path}');\")"
    )
    source = source.replace(
        "open(r'../static/xhs_xs_xsc_56.js', 'r', encoding='utf-8').read()",
        xs_replacement,
    )
    source = source.replace(
        "open(r'static/xhs_xs_xsc_56.js', 'r', encoding='utf-8').read()",
        xs_replacement,
    )
    source = source.replace(
        "open(r'../static/xhs_xray.js', 'r', encoding='utf-8').read()",
        xray_replacement,
    )
    source = source.replace(
        "open(r'static/xhs_xray.js', 'r', encoding='utf-8').read()",
        xray_replacement,
    )

    module = types.ModuleType(module_name)
    module.__file__ = str(module_path)
    module.__package__ = "xhs_utils"
    sys.modules[module_name] = module
    exec(compile(source, str(module_path), "exec"), module.__dict__)


def init_xhs_runtime(vendor_dir: Path | None = None) -> Path:
    global _XHS_INITIALIZED
    resolved_vendor_dir = vendor_dir or ensure_vendor_on_path("xhs")
    if _XHS_INITIALIZED:
        return resolved_vendor_dir

    with _XHS_INIT_LOCK:
        if _XHS_INITIALIZED:
            return resolved_vendor_dir
        node_modules = resolved_vendor_dir / "node_modules"
        if not node_modules.exists():
            raise AdapterConfigError(
                message="xhs node_modules not found, run npm install in vendors/xhs",
                provider="xhs",
                operation="init_runtime",
                details={"node_modules": str(node_modules)},
            )
        existing_node_path = os.getenv("NODE_PATH", "")
        node_path_items = [item for item in existing_node_path.split(os.pathsep) if item]
        node_modules_str = str(node_modules)
        if node_modules_str not in node_path_items:
            node_path_items.insert(0, node_modules_str)
            os.environ["NODE_PATH"] = os.pathsep.join(node_path_items)
        try:
            importlib.import_module("xhs_utils")
            _load_xhs_util_module(resolved_vendor_dir)
            importlib.import_module("apis.xhs_pc_apis")
        except Exception as exc:  # noqa: BLE001
            raise AdapterConfigError(
                message="Failed to initialize xhs vendor runtime",
                provider="xhs",
                operation="init_runtime",
                details={"vendor_dir": str(resolved_vendor_dir), "error": str(exc)},
            ) from exc
        _XHS_INITIALIZED = True

    return resolved_vendor_dir


def get_xhs_apis() -> Any:
    init_xhs_runtime()
    from apis.xhs_pc_apis import XHS_Apis

    return XHS_Apis()
