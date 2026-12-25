---
description: "Insert your notes into your book, word for word, each with your yes in ChapterWise"
allowed-tools: mcp__chapterwise__placements, mcp__chapterwise__find_notes, mcp__chapterwise__book, mcp__chapterwise__read_chapter, mcp__chapterwise__place_note, Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/make_note.py:*)
triggers:
  - insert into codex
  - insert note
  - insert my notes
  - add to manuscript
  - insert scene
  - chapterwise insert
argument-hint: "[which notes, or where one goes] [--file notes.txt | --clipboard]"
---

# Insert

A note goes into the open book through ChapterWise itself. You find the place.
ChapterWise copies the writer's words, and the writer says yes there, on each one.
It works with AI NO TOUCH on.

Use only the `chapterwise` tools. Their server says how to look for a place: follow
that text. Never edit, write or patch a chapter file, and never change a lock.

## Which notes

| The writer says | Do |
|---|---|
| `/insert` | Every note that `placements` shows as `asked` or `no place` |
| `/insert after the whirlwind starts` | The same, with this as the writer's hint. More than one note asked: ask which one it is about |
| `/insert my notes tagged E02-B1`, "all my notes", a title | Find them with `find_notes` |
| `/insert --file notes.txt` | Make a note first, see below |
| `/insert --clipboard` | Make a note first, see below |

**A file or the clipboard** becomes a note first, so that nobody types the words
again. Take `book` from the `book` tool:

```bash
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/make_note.py --book "<book>" "<file>"
python3 ${CLAUDE_PLUGIN_ROOT}/scripts/make_note.py --book "<book>" --clipboard
```

It prints the id of the note. Use that id as `note` in `place_note`. A line with only
`---` in the file, with an empty line above it, starts another part, and each part has
its own place.

Then do the notes one after the other. At the end say how many wait for the writer in
ChapterWise, and which ones have no place and why.

## When it does not work

- **There are no `chapterwise` tools.** Say: "Open ChapterWise, then Settings, AI apps.
  Turn it on, and run the line for Claude Code in Terminal. Then start Claude again."
- **ChapterWise is not open**, or no book is open: say so, and stop. There is no other
  way to insert, and nothing was changed.
