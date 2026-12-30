---
description: "Split a codex file into separate child files"
allowed-tools: Read, Bash, AskUserQuestion
disable-model-invocation: true
argument-hint: "[file.codex.yaml] [--types type1,type2]"
---

# Give chapters files of their own

Moves the chapters of one codex file into files of their own. The book keeps an `include:` line in the place of each chapter, in the same order.

The chapters are moved as whole lines. Words, ids, remarks and line ends stay. Only the spaces in front of a line can change, and empty lines beside an `include:` line. Nothing is fixed or renamed on the way.

## Steps

Follow them in this order. Never skip step 2.

1. Run it without `--yes`. This changes nothing. It says which files will be made, and where the copy of the book will go.

   ```bash
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/explode_codex.py story.codex.yaml --types character,location
   ```

2. Tell the writer in plain words what will happen and where the copy will be. If the output names chapters where the writer set AI NO TOUCH, name them too. Then ask with AskUserQuestion. A yes counts for this run only.

3. After a yes, run the same command with `--yes`.

4. Tell the writer which files were made, and the full path of the copy.

If the output starts with "Stopped", nothing was changed. Tell the writer the reason. Do not work around it, and do not move the chapters by hand.

## Options

| Option | What it does | Without it |
|------|-------------|---------|
| `--types` | Only chapters of these types, with commas | All children |
| `--output-pattern` | Where the files go: `{type}`, `{name}`, `{id}`, `{index}` | `./{type}s/{name}.codex.yaml` |
| `--yes` | Does it. Only after the writer's yes to this run | Only says what will happen |

With `--output-pattern "./{name}.codex.yaml"` the new files stay beside the book. Links to pictures and other files then keep working.

## Before and after

```yaml
children:
  # The hero of the story
  - id: char-001
    type: character
    name: "Hero"
    body: |
      The protagonist of our story...
  - id: chapter-001
    type: chapter
    name: "Chapter 1"
```

With `--types character`:

```yaml
children:
  # The hero of the story
  - include: "./characters/Hero.codex.yaml"
  - id: chapter-001
    type: chapter
    name: "Chapter 1"
```

## What keeps the book safe

- A true copy of the book goes to `.chapterwise/backup/` in the project first, in a new folder each time. Git leaves that folder out, so the copy is on this computer only.
- The new files are read back and compared with the book, field by field and line by line, before the book itself is changed.
- It stops, and names the chapter, when a chapter has no id, when two have the same id, when a link would break in the new folder, or when anything does not come out the same. It never writes over a file.

## AI NO TOUCH

A book that says nothing about AI NO TOUCH counts as locked, so the writer is asked every time. The lock lines themselves move with the chapters.

This protects against mistakes. It cannot stop an AI that runs the script by itself with `--yes`.

## To go back

Put the copy in the place of the book, without `.backup` at the end of its name, and remove the new files. Or use `/implode`.
