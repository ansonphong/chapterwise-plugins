#!/usr/bin/env python3
"""Make a note in a ChapterWise book from a file or the clipboard, word for word.

    make_note.py --book /path/to/book notes.txt
    make_note.py --book /path/to/book --clipboard

Prints the id of the note. `/insert` gives that id to ChapterWise, so no AI types
the words again. The file itself is not changed.
"""

import argparse
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path


def make_note(book: Path, title: str, words: bytes) -> str:
    """Write the note as ChapterWise writes one, and return its id."""
    if not book.is_dir():
        raise ValueError(f"There is no book at {book}.")
    try:
        text = words.decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError:
        raise ValueError("This is not a text file, so there are no words to take from it.") from None
    if not text.strip():
        raise ValueError("There are no words in it.")
    own = str(uuid.uuid4())
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    name = f"notes/{own}.codex.md"
    fields = [
        "type: note",
        "cw_note_schema: 1",
        f"cw_note_id: {own}",
        f"title: {json.dumps(title, ensure_ascii=False)}",
        f"cw_note_created_at: {now}",
        f"cw_note_updated_at: {now}",
    ]
    (book / "notes").mkdir(exist_ok=True)
    with open(book / name, "x", encoding="utf-8", newline="") as file:
        file.write("---\n" + "\n".join(fields) + "\n---\n" + text)
    return f"{own}::{name}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--book", type=Path, required=True, help="the open book, as the `book` tool gives it")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("file", type=Path, nargs="?")
    source.add_argument("--clipboard", action="store_true")
    asked = parser.parse_args()
    try:
        if asked.clipboard:
            words, title = subprocess.run(["pbpaste"], capture_output=True, check=True, env={"LC_CTYPE": "UTF-8"}).stdout, ""
        else:
            words, title = asked.file.read_bytes(), asked.file.name.split(".")[0]
        print(make_note(asked.book, title, words))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
