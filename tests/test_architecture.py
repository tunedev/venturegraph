"""The core package must not depend on IO, vendor SDKs or adapters."""

import ast
from pathlib import Path

CORE = Path(__file__).resolve().parents[1] / "src" / "venturegraph" / "core"

FORBIDDEN = {
    "httpx",
    "requests",
    "psycopg",
    "sqlalchemy",
    "openai",
    "anthropic",
    "litellm",
    "google",
    "dagster",
    "splink",
    "duckdb",
}


def imported_modules(source: str) -> list[str]:
    modules = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.append(node.module)
    return modules


def is_forbidden(module: str) -> bool:
    return module.split(".")[0] in FORBIDDEN or module.startswith("venturegraph.adapters")


def violations(root: Path) -> list[str]:
    return [
        f"{path.relative_to(root)}: {module}"
        for path in sorted(root.rglob("*.py"))
        for module in imported_modules(path.read_text())
        if is_forbidden(module)
    ]


def test_core_imports_no_io_or_vendor_libraries():
    assert CORE.is_dir()
    assert violations(CORE) == []


def test_architecture_check_catches_violation(tmp_path):
    (tmp_path / "leaky.py").write_text("import httpx\nfrom venturegraph.adapters import x\n")
    assert violations(tmp_path) == [
        "leaky.py: httpx",
        "leaky.py: venturegraph.adapters",
    ]
