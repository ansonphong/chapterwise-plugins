"""Give each detected chapter its text. Every word of the source goes somewhere."""

import re

FRONT = "(preamble)"


def with_text(text: str, chapters: list, min_words: int = 1) -> list:
    """
    Add 'title', 'content' and 'word_count' to chapters that have 'start' and 'end'.

    A heading without text, such as a line in a table of contents, is no chapter. It
    stays as a line at the end of the chapter before it. So does a chapter with fewer
    words than min_words.
    """
    found = []
    for chapter in chapters:
        raw = text[chapter.get("start", 0):chapter.get("end", len(text))].strip()
        title, content = re.sub(r"^#+\s*", "", chapter.get("title", "").strip()), raw
        if title != FRONT:
            first, _, rest = raw.partition("\n")
            first = re.sub(r"^#+\s*", "", first.strip())
            # The detector may have only the beginning of the line.
            if title and first.startswith(title):
                title, content = first, rest.strip("\r\n").rstrip()
        words = len(content.split())
        if not raw:
            continue
        if words < max(min_words, 1):
            if found:
                last = found[-1]
                last["content"] = f"{last['content']}\n\n{raw}"
                last["word_count"] = len(last["content"].split())
                continue
            chapter, title, content = {**chapter, "type": "section"}, FRONT, raw
            words = len(raw.split())
        found.append({**chapter, "title": title, "content": content, "word_count": words})
    return found


def read_text(path: str) -> str:
    """The text of a file, also from an old Windows program."""
    with open(path, "rb") as file:
        raw = file.read()
    codes = ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252")
    for code in codes:
        try:
            return raw.decode(code).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1").replace("\r\n", "\n").replace("\r", "\n")


def by_number(name: str) -> list:
    """Sort key that puts chapter 2 before chapter 10."""
    return [(0, int(part), "") if part.isdigit() else (1, 0, part.casefold())
            for part in re.split(r"([0-9]+)", name) if part]


def missing(pieces, chapters: list) -> list:
    """Pieces of the source text that are in no chapter. Signs and spaces do not count."""
    def bare(text):
        return "".join(letter for letter in text if letter.isalnum())

    all_text = bare("".join(f"{chapter['title']}{chapter['content']}" for chapter in chapters))
    return [" ".join(piece.split()) for piece in pieces if bare(piece) not in all_text]


def left_out(names: list) -> dict:
    """The event that tells what an import could not take along."""
    shown = "; ".join(name[:80] for name in names[:20])
    more = f"; and {len(names) - 20} more" if len(names) > 20 else ""
    return {"event": "warning", "message": f"Not imported: {shown}{more}"}
