"""Keeps the module boundaries honest (see ARCHITECTURE.md): leaf modules never import each other,
and only the server layer knows about transport."""
import ast
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[2] / "engine"
LEAVES = {"knowledge", "ai", "speech", "attachments", "capture", "skills", "meeting"}
SHARED = {"config", "events", "errors", "logs"}


def imported_engine_modules(path):
    """Top-level engine module names imported by a file (handles `from ..x import`, `from engine.x import`)."""
    rel = path.relative_to(ENGINE).parts
    out = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom):
            if node.level:  # relative: resolve against the file's package
                base = list(rel[:-1])[: max(0, len(rel) - 1 - (node.level - 1))]
                parts = base + (node.module.split(".") if node.module else [])
                names = [parts[0]] if parts else [a.name for a in node.names]
                out.update(names)
            elif node.module and node.module.split(".")[0] == "engine":
                out.add(node.module.split(".")[1] if "." in node.module else node.names[0].name)
    return out


def test_leaf_modules_are_independent():
    bad = []
    for leaf in LEAVES:
        for f in (ENGINE / leaf).rglob("*.py"):
            for m in imported_engine_modules(f) - {leaf} - SHARED:
                if m in LEAVES | {"session", "engine", "server"}:
                    bad.append(f"{f.relative_to(ENGINE)} imports {m}")
    assert not bad, bad


def test_nothing_imports_the_server_layer():
    bad = [str(f.relative_to(ENGINE)) for f in ENGINE.rglob("*.py")
           if "server" not in f.relative_to(ENGINE).parts[:1] and f.name != "__main__.py"
           and "server" in imported_engine_modules(f)]
    assert not bad, bad


def test_session_does_not_know_about_transport():
    for f in (ENGINE / "session").rglob("*.py"):
        assert not ({"server"} & imported_engine_modules(f)), f


def test_server_only_talks_to_the_engine_facade():
    for f in (ENGINE / "server").rglob("*.py"):
        assert imported_engine_modules(f) <= {"server", "engine", "events", "errors", "logs", "config"}, (f, imported_engine_modules(f))
