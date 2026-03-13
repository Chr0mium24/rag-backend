from __future__ import annotations

import ast
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ADAPTERS_DIR = PROJECT_ROOT / "adapters"
PROVIDER_DIR_NAMES = {"bili", "xhs", "wechat", "ocr", "jina"}
BLOCKED_TOP_LEVEL_FUNCS = {"ocr_text", "route", "router", "dispatch"}
BLOCKED_RAISE_EXCEPTIONS = {"RuntimeError", "ValueError"}


def _iter_provider_files() -> list[Path]:
    files: list[Path] = []
    for provider in PROVIDER_DIR_NAMES:
        provider_dir = ADAPTERS_DIR / provider
        if not provider_dir.exists():
            continue
        files.extend(sorted(provider_dir.glob("*.py")))
    return files


def _is_name(node: ast.AST, expected: str) -> bool:
    return isinstance(node, ast.Name) and node.id == expected


def _is_attr_base_name(node: ast.AST, base: str) -> bool:
    return isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == base


def _import_violations(tree: ast.AST, path: Path) -> list[str]:
    violations: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "requests":
                    violations.append(f"{path}: 禁止直接 import requests，请使用 adapters.common.http")
        elif isinstance(node, ast.ImportFrom):
            if node.module == "requests":
                violations.append(f"{path}: 禁止 from requests import ...，请使用 adapters.common.http")
        elif isinstance(node, ast.Call):
            if _is_attr_base_name(node.func, "requests"):
                violations.append(f"{path}:{node.lineno}: 禁止 requests.* 调用，请使用 adapters.common.http")
    return violations


def _env_usage_violations(tree: ast.AST, path: Path) -> list[str]:
    violations: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not _is_name(node.func, "get_env"):
            continue
        if not node.args:
            continue
        first_arg = node.args[0]
        if isinstance(first_arg, ast.Constant) and isinstance(first_arg.value, str):
            key_name = first_arg.value
            if key_name.endswith("_BASE_URL"):
                violations.append(
                    f"{path}:{node.lineno}: 非敏感 base_url 配置应在 config/adapters.json，不应放在 .env"
                )
    return violations


def _raise_violations(tree: ast.AST, path: Path) -> list[str]:
    violations: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Raise) or node.exc is None:
            continue
        exc = node.exc
        if isinstance(exc, ast.Call) and isinstance(exc.func, ast.Name):
            if exc.func.id in BLOCKED_RAISE_EXCEPTIONS:
                violations.append(
                    f"{path}:{node.lineno}: 禁止在 adapter 抛 {exc.func.id}，请使用 adapters.common.errors"
                )
        elif isinstance(exc, ast.Name) and exc.id in BLOCKED_RAISE_EXCEPTIONS:
            violations.append(
                f"{path}:{node.lineno}: 禁止在 adapter 抛 {exc.id}，请使用 adapters.common.errors"
            )
    return violations


def _routing_violations(tree: ast.AST, path: Path) -> list[str]:
    violations: list[str] = []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        if node.name in BLOCKED_TOP_LEVEL_FUNCS:
            violations.append(
                f"{path}:{node.lineno}: adapter 层禁止总路由函数 `{node.name}`，应放在 app/router 层"
            )
    return violations


def _lint_file(path: Path) -> list[str]:
    try:
        source = path.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        return [f"{path}: 读取失败: {exc}"]

    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as exc:
        return [f"{path}:{exc.lineno}: 语法错误: {exc.msg}"]

    violations: list[str] = []
    violations.extend(_import_violations(tree, path))
    violations.extend(_env_usage_violations(tree, path))
    violations.extend(_raise_violations(tree, path))
    violations.extend(_routing_violations(tree, path))
    return violations


def main() -> int:
    files = _iter_provider_files()
    violations: list[str] = []
    for path in files:
        violations.extend(_lint_file(path))

    if violations:
        print("Adapter 规则检查失败:")
        for item in violations:
            print(f"- {item}")
        return 1

    print(f"Adapter 规则检查通过，共检查 {len(files)} 个文件。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
