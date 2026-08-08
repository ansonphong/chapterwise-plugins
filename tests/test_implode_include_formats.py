"""The plugin imploder must accept every include format the schema permits.

This repo carries its own copy of the imploder, separate from chapterwise-core.
That duplication is how the gate drifted from the schema in the first place:
includes of .md (Codex Lite) and of bare .yaml/.json documents were rejected
even though codex-v1.3.schema.json explicitly allows them. These tests read the
pattern out of the schema itself, so the copy cannot drift again silently.
"""

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "plugins" / "chapterwise" / "scripts"
SCHEMA = REPO / "schemas" / "codex-v1.3.schema.json"


def load_imploder_module():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(
        "implode_codex", SCRIPTS / "implode_codex.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


implode_codex = load_imploder_module()


def schema_include_pattern():
    """The node-level include pattern, straight from the shipped schema."""
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    return re.compile(schema["$defs"]["node"]["properties"]["include"]["pattern"])


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class TestGateMatchesSchema:
    def test_gate_agrees_with_shipped_schema_pattern(self):
        pattern = schema_include_pattern()
        names = [
            "chapter.codex.yaml", "chapter.codex.yml", "chapter.codex.json",
            "chapter.yaml", "chapter.yml", "chapter.json", "chapter.md",
            "notes.txt", "cover.png", "script.py",
        ]
        for name in names:
            schema_ok = bool(pattern.match(f"./{name}"))
            gate_ok = implode_codex.is_includable_file(name)
            assert gate_ok == schema_ok, (
                f"{name}: gate={gate_ok} but schema={schema_ok}"
            )

    @pytest.mark.parametrize("name", ["a.md", "A.MD", "a.yaml", "a.json", "a.codex"])
    def test_accepts_permitted(self, name):
        assert implode_codex.is_includable_file(name)

    @pytest.mark.parametrize("name", ["a.txt", "a.png", "a.py"])
    def test_rejects_others(self, name):
        assert not implode_codex.is_includable_file(name)


class TestMarkdownInclude:
    def test_markdown_include_resolves_with_its_text(self, tmp_path):
        write(tmp_path / "tablets" / "01-key.md", (
            "---\ntitle: The Key of Wisdom\n---\n\n"
            "# Tablet III: The Key of Wisdom\n\n"
            "I, Thoth, the Atlantean, give of my wisdom.\n"
        ))
        book = write(tmp_path / "book.codex.yaml", yaml.dump({
            "metadata": {"formatVersion": "1.3"},
            "type": "book",
            "name": "Book",
            "children": [{"include": "./tablets/01-key.md"}],
        }))

        imploder = implode_codex.CodexImploder()
        imploder.implode(str(book), {"no_backup": True})

        merged = yaml.safe_load(book.read_text(encoding="utf-8"))
        child = merged["children"][0]
        assert "include" not in child
        assert child["title"] == "The Key of Wisdom"
        assert "give of my wisdom" in child["body"]

    def test_markdown_body_is_never_yaml_parsed(self, tmp_path):
        """A prose line like 'Note: this' must stay prose, not become a mapping."""
        write(tmp_path / "trap.md", (
            "---\ntitle: Trap\n---\n\n# Trap\n\nNote: this line is valid YAML.\n"
        ))
        book = write(tmp_path / "book.codex.yaml", yaml.dump({
            "metadata": {"formatVersion": "1.3"},
            "type": "book",
            "name": "Book",
            "children": [{"include": "./trap.md"}],
        }))

        imploder = implode_codex.CodexImploder()
        imploder.implode(str(book), {"no_backup": True})

        merged = yaml.safe_load(book.read_text(encoding="utf-8"))
        assert isinstance(merged["children"][0].get("body"), str)


class TestUnsupportedInclude:
    def test_text_file_still_errors(self, tmp_path):
        write(tmp_path / "notes.txt", "not a codex document")
        book = write(tmp_path / "book.codex.yaml", yaml.dump({
            "metadata": {"formatVersion": "1.3"},
            "type": "book",
            "name": "Book",
            "children": [{"include": "./notes.txt"}],
        }))

        imploder = implode_codex.CodexImploder()
        imploder.implode(str(book), {"dry_run": True})

        assert any("notes.txt" in e for e in imploder.errors)
