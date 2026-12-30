# Python Scripts (26 scripts)

All scripts live in `plugins/chapterwise/scripts/`. Three interface patterns: stdin JSON (preferred for new scripts), CLI argparse, and library-only (imported). All output JSON to stdout, errors to stderr. Exit 0 on success.

## Recipe & Plan Management
- `recipe_manager.py` -- Create/load/list/validate/update recipe folders in `.chapterwise/<type>-recipe/`. Commands: create, load, list, validate, update.
- `recipe_validator.py` -- Validate recipe.yaml files and cross-recipe consistency. Output: `{valid, issues, cross_recipe_issues}`.
- `run_recipe.py` -- Execute a saved import recipe (re-run an import with saved settings).

## Validation & Integrity
- `codex_validator.py` -- Validate and auto-fix `.codex.yaml` and `.md` files. Checks parsing, UUIDs, references, orphans. Supports `fix: true` mode.
- `schema_validator.py` -- Library-only. JSON Schema validation against `schemas/` at repo root. Used by other scripts internally.
- `auto_fixer.py` -- On the command line it only reports what is broken and never writes a file. `CodexAutoFixer` works in memory, for documents a script has just made (`analysis_report.py`).
- `keep_copy.py` -- Every script that writes over an existing file goes through `Saver.save`: a true copy first, and a file with remarks is left as it is.
- `lite_helper.py` -- Validate and fix Markdown frontmatter (Codex Lite). Supports `--init` to add frontmatter to bare markdown.

## Analysis Pipeline
- `module_loader.py` -- Discover and load analysis modules. Commands: list, get, courses, recommend. Genre-aware module selection.
- `analysis_writer.py` -- Write analysis results to `.analysis.json` in Codex V1.3 format. Handles history (up to 3 entries per module).
- `staleness_checker.py` -- Compute SHA-256 sourceHash, detect if existing analysis is fresh or stale.

## Import & Format Detection
- `format_detector.py` -- Detect manuscript source format from file path. Returns format, confidence, details. Supports: pdf, docx, scrivener, ulysses, markdown, plaintext, html, rtf, epub, final_draft, fountain.
- `chapter_detector.py` -- Thin wrapper delegating to `patterns/common/chapter_detector.py`. Detects chapter boundaries in extracted text.
- `structure_analyzer.py` -- Thin wrapper delegating to `patterns/common/structure_analyzer.py`. Analyzes manuscript structure.

## Codex Operations
- `explode_codex.py` -- Give chapters files of their own. Options: `--types`, `--output-pattern`, `--yes`.
- `implode_codex.py` -- Put included files back into the book. Option: `--yes`.
- `move_chapters.py` -- Shared by both. Moves whole lines, never writes YAML out again, keeps a copy in `.chapterwise/backup/`, compares before the book is replaced.
- `convert_format.py` -- Two-way conversion between Codex YAML and Codex Lite (Markdown with frontmatter).
- `index_generator.py` -- Generate `index.codex.yaml` by scanning directory structure.

## Content & Metadata
- `tag_generator.py` -- Auto-generate tags from body fields using text analysis (TF-IDF). Supports `--count`, `--min-count`.
- `word_count.py` -- Recursively count words in body fields and update `word_count` attributes.
- `make_note.py` -- Make a note in a book from a file or the clipboard, word for word. `/insert` gives its id to the ChapterWise app.

## Interface Convention

Scripts invoked from commands use: `echo '{"key":"value"}' | python3 ${CLAUDE_PLUGIN_ROOT}/scripts/script.py [action]`
