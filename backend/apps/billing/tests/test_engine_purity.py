import ast
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1] / "engine.py"


def test_engine_has_no_django_or_clock():
    tree = ast.parse(ENGINE.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    assert not any(m.startswith("django") for m in imported), imported
    src = ENGINE.read_text(encoding="utf-8")
    assert "datetime.now" not in src and "timezone.now" not in src
