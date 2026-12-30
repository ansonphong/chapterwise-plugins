---
description: "Say which ids are missing or doubled in a codex file"
allowed-tools: Read, Bash
triggers:
  - duplicate ids
  - check ids
  - chapterwise:format-regen-ids
argument-hint: "[file.codex.yaml]"
---

# Check the ids

Says which sections of a chapter have no id, or share one. It changes nothing.

Before 3.0.1 this command gave every section a new id. Other chapters point to the ids of today, so those links led nowhere afterwards. That is why it only reports now.

## Steps

1. Run it. If no file is named, ask which one.

   ```bash
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/auto_fixer.py <file.codex.yaml>
   ```

2. Tell the writer which sections have no id or share one. Say that nothing was changed.

3. If the writer asks for new ids, for example in a copy of a chapter, say first that links to the old ids will lead nowhere. Then change only the lines that the writer named.
