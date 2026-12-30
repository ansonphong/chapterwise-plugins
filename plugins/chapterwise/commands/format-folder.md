---
description: Say what is broken in the codex files of a folder
allowed-tools: Read, Bash
triggers:
  - check codex folder
  - check all codex files
  - chapterwise:format-folder
argument-hint: "[folder_path]"
---

# Check a folder

Says what is broken in the codex files of a folder. It changes nothing.

Before 3.0.1 this command repaired files by itself. It gave every chapter a new id, so links from other chapters led nowhere, and it dropped the writer's remarks. That is why it only reports now.

## Steps

1. Run it. Without a folder in the request, use the project folder.

   ```bash
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/auto_fixer.py <folder> --recursive --include-md
   ```

2. Tell the writer what was found, with the names of the chapters. Say that nothing was changed.

3. Stop there. Change a chapter only when the writer asks for that change. Then change only the lines in question, and never an id that other chapters point to.

## What it finds

- A file that cannot be read, with the line
- A section without an id, or two sections of one file with the same id
- A link by id that leads nowhere
- A field that is not as the format says

An id is good when it is there and is unique. It does not have to look like a UUID.
