"""Keep both package surfaces standalone and their attribution intact."""

import ast
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = tomllib.loads((ROOT / "pyproject.toml").read_text())
NODE = json.loads((ROOT / "package.json").read_text())
DISCLAIMER = "Unofficial. Not affiliated with or endorsed by the FrameNet project at ICSI Berkeley."


def _sources():
    for path in ROOT.rglob("*"):
        if any(
            part.startswith(".") or part in {"node_modules", "dist", "build"}
            for part in path.relative_to(ROOT).parts
        ):
            continue
        if path.is_file():
            yield path


def test_standalone_imports():
    """Check Python, JavaScript and TypeScript imports including build and test files."""
    allowed = sys.stdlib_module_names | {"framenet_schemas", "extract", "pydantic"}
    imports = re.compile(
        r"""(?:\b(?:require(?:\.resolve)?|import)\s*\(\s*|\b(?:from|import)\s+)['"]([^'"]+)['"]"""
    )
    for path in _sources():
        if path.suffix == ".py":
            permitted = allowed | (
                {"pytest", "jsonschema"} if "tests" in path.parts else set()
            )
            for node in ast.walk(ast.parse(path.read_bytes())):
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    if node.level:
                        assert (
                            path.parent.name == "framenet_schemas" and node.level == 1
                        )
                        continue
                    modules = [node.module]
                else:
                    continue
                assert {m.split(".")[0] for m in modules} <= permitted, path
        elif path.suffix in {".js", ".cjs", ".mjs", ".ts"}:
            for name in imports.findall(path.read_text()):
                if name.startswith("."):
                    assert (path.parent / name).resolve().is_relative_to(ROOT), path
                else:
                    assert name.startswith("node:") or name in {
                        "framenet-schemas",
                        "typescript/bin/tsc",
                    }, (path, name)


def test_distribution_metadata():
    """Check declared dependencies, version parity, and disclaimer coverage."""
    project = PYTHON["project"]
    assert project["dependencies"] == ["pydantic>=2.11,<3"]
    assert project["optional-dependencies"] == {
        "test": ["pytest>=8", "jsonschema>=4.22"]
    }
    assert PYTHON["build-system"]["requires"] == ["hatchling>=1.27,<2"]
    for key in ("dependencies", "optionalDependencies", "peerDependencies"):
        assert not NODE.get(key)
    assert set(NODE["devDependencies"]) == {"typescript"}
    assert project["name"] == NODE["name"] == "framenet-schemas"
    assert project["version"] == NODE["version"]
    assert project["license"] == NODE["license"].strip("()")
    for descriptor in (project, NODE):
        assert DISCLAIMER in descriptor["description"]
    for path in _sources():
        if path.name == "README.md":
            assert DISCLAIMER in path.read_text(), path
