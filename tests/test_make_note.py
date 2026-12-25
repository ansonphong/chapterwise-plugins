"""A file or the clipboard becomes a note in the book, word for word."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "plugins/chapterwise/scripts/make_note.py"
sys.path.insert(0, str(SCRIPT.parent))

from make_note import make_note  # noqa: E402

WORDS = "  Déjà vu — “quotes”\ttab, spaces at the end  \n\n---\n\nSecond part: *x* 🌀"


def run(*args: object) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)


def test_a_file_becomes_a_note_with_the_same_words(tmp_path: Path) -> None:
    source = tmp_path / "storm.notes.txt"
    source.write_text(WORDS, encoding="utf-8")
    book = tmp_path / "book"
    book.mkdir()
    done = run("--book", book, source)
    assert (done.returncode, done.stderr) == (0, "")
    own, name = done.stdout.strip().split("::")
    fields, words = (book / name).read_text(encoding="utf-8").removeprefix("---\n").split("\n---\n", 1)
    assert words == WORDS
    assert name == f"notes/{own}.codex.md"
    assert f"cw_note_id: {own}" in fields and 'title: "storm"' in fields
    assert source.read_text(encoding="utf-8") == WORDS


def test_windows_line_ends_and_a_mark_at_the_start_are_no_words(tmp_path: Path) -> None:
    _, name = make_note(tmp_path, 'He said "no": yes', b"\xef\xbb\xbfOne\r\ntwo").split("::")
    text = (tmp_path / name).read_bytes().decode()
    assert text.endswith("\n---\nOne\ntwo")
    assert 'title: "He said \\"no\\": yes"' in text


@pytest.mark.parametrize("words", [b"", b" \n\n", b"\xff\xfe\x00"])
def test_nothing_is_made_without_words(tmp_path: Path, words: bytes) -> None:
    with pytest.raises(ValueError):
        make_note(tmp_path, "", words)
    assert list(tmp_path.iterdir()) == []


def test_it_says_what_is_wrong(tmp_path: Path) -> None:
    gone = run("--book", tmp_path / "gone", SCRIPT)
    assert gone.returncode == 1 and "There is no book at" in gone.stderr
    assert run("--book", tmp_path).returncode == 2


def test_the_command_can_only_use_the_app_and_this_script() -> None:
    text = (SCRIPT.parent.parent / "commands/insert.md").read_text(encoding="utf-8")
    allowed = text.split("allowed-tools: ", 1)[1].split("\n", 1)[0].split(", ")
    assert all(tool.startswith("mcp__chapterwise__") or "make_note.py" in tool for tool in allowed)
