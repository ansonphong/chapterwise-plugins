---
description: Merge separate codex files back into one document
allowed-tools: Read, Bash, AskUserQuestion
disable-model-invocation: true
argument-hint: "[file.codex.yaml]"
---

# Put chapters back into the book

Puts the text of every file that the book includes in the place of its `include:` line. That includes `include:` lines inside a part or a chapter, and in the files themselves. This is the way back from `/explode`.

The chapters are moved as whole lines. Words, ids, remarks and line ends stay. Only the spaces in front of a line can change, and empty lines beside an `include:` line. Nothing is fixed or renamed on the way.

## Steps

Follow them in this order. Never skip step 2.

1. Run it without `--yes`. This changes nothing. It says which files will be merged, and where the copies will go.

   ```bash
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/implode_codex.py story.codex.yaml
   ```

2. Tell the writer in plain words what will happen, and that the merged files move to the folder of the copies. If the output names chapters where the writer set AI NO TOUCH, name them too. Then ask with AskUserQuestion. A yes counts for this run only.

3. After a yes, run the same command with `--yes`.

4. Tell the writer which files were merged, which stayed, and the full path of the folder with the copies.

If the output starts with "Stopped", nothing was changed. Tell the writer the reason. Do not work around it, and do not merge the chapters by hand.

## Which files can be merged

`.codex.yaml`, `.codex.yml`, `.yaml` and `.yml` codex files, and Markdown. A Markdown chapter keeps all fields of its frontmatter, and its whole text becomes `body`, with its first heading. A JSON file has to be converted first.

`./` and `../` count from the folder of the file with the `include:` line. A path that starts with `/` counts from the project folder.

## What keeps the book safe

- A true copy of the book goes to `.chapterwise/backup/` in the project first, in a new folder each time. Git leaves that folder out, so the copy is on this computer only.
- The new text is compared with the book and all its files, field by field and line by line, before the book itself is changed.
- No file is deleted. The merged files move to the folder of the copies. A file stays where it is, and the output says why, when another file of the project still names it, when it is outside the project, or when it cannot be moved.
- It stops when a file is missing, when two chapters have the same id, when a link would break, or when anything does not come out the same.

## A copy to give away

```bash
cp story.codex.yaml story-in-one.codex.yaml
```

Then run the steps on `story-in-one.codex.yaml`. The files stay where they are, because the first book still names them.

## AI NO TOUCH

A book that says nothing about AI NO TOUCH counts as locked, so the writer is asked every time. The lock lines themselves move with the chapters.

This protects against mistakes. It cannot stop an AI that runs the script by itself with `--yes`.
