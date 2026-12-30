# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [3.0.1] - 2026-12-30

Several commands changed more in your chapters than they said, and imports could leave text
out. Now nothing is changed without need, and a copy is kept first. Please update before you
use `/format`, `/format-folder`, `/format-regen-ids`, `/explode`, `/implode`, `/index`,
`/import` or the two converters again.

### If you used an older version

Most commands kept no copy. Look at your Git history if you ran one of these:

- **`/convert-to-markdown` or `/convert-to-codex` with `--delete-original`:** the original is
  deleted, and chapters inside a book are not in the new file. Without that option, a file
  with the name of the new one was written over.
- **`/format-folder`, `/format` on a chapter you had:** ids that were not UUIDs were replaced,
  and doubled ones too. `/format-regen-ids` replaced all. Links by id lead nowhere since then,
  also inside one file. Remarks (`#`) are gone, and a value such as `22:45` became `1365`. To
  see the broken links, run `/format-folder` with this version: it lists them and changes
  nothing. The commit before that day has the old ids and remarks.
- **`/explode`, `/implode`:** remarks, first headings and some fields can be missing, and ids
  can be new. The `.backup` file of `/explode` is not the original. The one of `/implode` is a
  true copy of the book, unless a later run wrote over it.
- **`/index`:** an index you made yourself was replaced, with its patterns, styles and order.
- **`/import`:** compare the new chapters with your original, or import again into a new folder.
  - When two chapters had the same title, only the last one is there.
  - From a PDF, pages 1 and 2, chapters under 500 words, the dedication, "About the Author" and
    lines that hold only a number were left out. From a web page, all text under a heading
    that did not start with "Chapter" and a number, when another one did, and all text before
    the first heading. From a text, PDF or Word file, the first line before the first chapter,
    and headings without text. From a Word file also links, footnotes and text boxes. From a
    Scrivener project all folders beside the draft.
  - From a Markdown folder, ids, most other fields and the first heading were left out.
  - Chapters and pictures that were there with the same name were written over.
- **`/update-word-count`, `/generate-tags`, `/markdown`:** remarks are gone, and values such as
  `01234567` or `22:45` were changed. `/markdown` gave a new id to a chapter whose id was not
  a UUID.

### Fixed

- `/format`, `/format-folder` and `/format-regen-ids` no longer change a chapter you have. They
  say what is broken. An id is good when it is there and is unique.
- `/explode` and `/implode` move chapters as whole lines. Words, ids, remarks and line ends
  stay. The result is compared with the book before the book is changed. If something would
  get lost or a link would break, they stop, and the book stays as it was.
- `/index` stops when there is an index.
- An import keeps the lines, chapters, links and notes that older versions left out, and an
  epilogue stays at the end. Every chapter and picture gets a file of its own. When something
  cannot be taken along, such as the comments of a Word file, the import names it.
- From Word and Scrivener, every paragraph stays a paragraph. In older versions the paragraphs of
  a chapter ran together when it was shown as Markdown.
- From Scrivener, folders beside the draft come along too, such as a second book. Only Research
  and Trash stay out. Bold, italics, list numbers, pictures, tables, comments and document notes
  do not come along, and the import says so.
- Two things to check after a PDF: numbers at the top or bottom of a page that count on with
  the pages are taken for page numbers, also when they were chapter numbers. A page with much
  text at the far right can be read as two columns, and then its lines change places.
- Markdown chapters keep their ids and fields when you import them. Remarks in the fields stay
  in your original only. If the fields of one file cannot be read, nothing is written, and the
  file is named.
- A Word file is divided where a paragraph is a main heading.
- A Scrivener import needs the Python package `striprtf`. Without it accents and quotes came out
  wrong. Now the import stops and says how to install it.
- `/update-word-count`, `/generate-tags`, `/markdown` and imports keep a true copy of every
  file they write over, in `.chapterwise/backup/` of its project. They leave a file alone when
  its remarks or a value would get lost, or when it cannot be read, and name it. Values such as
  `01234567`, `22:45` or `no` stay as you typed them. The words under the fields of a Markdown
  chapter are not touched. In a `.codex.yaml` file the words stay too, but its layout can change.
- `--dry-run` with `--follow-includes` changed the included files. Now it changes nothing.

### Changed

- `/explode` and `/implode` say what will happen and ask before they start. Only you can start
  them.
- `/implode` always puts in all included files, also those inside a part or in other included
  files. It moves them to the folder of the copy. A file that is still used somewhere else stays.
- `/convert-to-codex` and `/convert-to-markdown` never write over a file.

### Removed

- `/convert-to-codex` and `/convert-to-markdown`: `--delete-original`.
- `/explode`: `--format`, `--dry-run`, `--no-backup`, `--no-auto-fix` and `--force`.
- `/implode`: `--delete-sources`, `--delete-empty-folders`, `--recursive`, `--dry-run` and
  `--no-backup`.
- Four scripts for Scrivener that no command used. `/import` has its own.

## [3.0.0] - 2026-12-30

`/insert` works in a new way, and it needs the ChapterWise app for Mac, 0.2.3 or later.
That is why this is a new main version. All other commands stay as they were.

### Changed

- **`/insert` puts your note into your book word for word, and only after your click.**
  Claude reads the book and says where the note goes. ChapterWise shows the place with
  your own words around it. When you press **Put it here**, the app copies the note.
  Claude no longer writes in your chapters for this, so it works with AI NO TOUCH on.
- `/insert` alone takes the notes that you pressed **Insert** on in ChapterWise. You can
  also name notes, by title or tag, or say where one goes.
- `--file` and `--clipboard` first make a note in your book, with your words unchanged.
  A line with only `---` starts another part, and each part gets its own place.
- Without the app, or with an app older than 0.2.3, `/insert` says what is missing and
  changes nothing.

### Removed

- The older insert, which wrote into the chapter files with `INSERT` markers, and its
  options `--batch`, `--interactive`, `--dry-run`, `--accept`, `--accept-all`, `--undo`,
  `--target`, `--delimiter`, `--confidence` and `--no-backup`.
- **If your book still has `INSERT` markers from it, accept or undo them before you
  update.** This version can't do that. The words between the markers stay in your files
  either way, and you can take the marker lines out by hand.

### Fixed

- `/feedback-inbox` reads reports about Notes. Before, it refused them.

## [2.11.0] - 2026-08-08

### Fixed

- **`include:` rejected Markdown, contradicting the schema.** `codex-v1.3.schema.json`
  permits `.md` in every include pattern it defines, and Markdown with YAML
  frontmatter is Codex Lite — a first-class codex representation with a converter
  already shipping in `transform/markdown.py`. But include resolution gated on
  `is_codex_file()`, which only accepts `.codex.yaml/.yml/.json/.codex`. A schema-valid
  `include: ./chapter.md` failed with "Include is not a valid codex file", and so did a
  bare `include: ./chapter.yaml` — the schema makes the `.codex.` infix optional and the
  gate did not. Found when a book document could not include its own tablet Markdown.
- **Markdown was never loaded as Markdown.** Past the gate, `_resolve_include` ran
  `yaml.safe_load` on anything that was not `.json`. A prose line such as
  `Note: this line` parses as a valid YAML mapping, so body text would have become
  structure silently rather than erroring. Markdown now routes through the Markdown
  converter and never reaches the YAML parser.
- The same defect was present in four separate copies of the imploder —
  `chapterwise-core`, the vendored copy in `chapterwise-app`, `chapterwise-web`, and
  this repo's script. All four are fixed; `chapterwise-web` now imports the rules from
  `chapterwise_core` instead of carrying its own.

### Added

- `is_includable_file()` and `is_markdown_file()` in `transform/implode.py`, exported
  from `chapterwise_core.transform`. `is_codex_file()` keeps its narrower meaning —
  "named like a full codex document" — and is no longer the include gate.
- Regression tests in `chapterwise-core` and `chapterwise-plugins` that read the include
  pattern out of the shipped schema and assert the gate agrees with it, so the
  implementation cannot drift from the contract unnoticed again.

### Changed

- Include failures now name what was expected: "Include target is not a codex or
  Markdown document: … (expected one of: .codex.yaml, …, .md)".
- Schema descriptions and the `/format` and `/implode` command docs state that
  Markdown and bare `.yaml`/`.json` documents are valid include targets.

## [2.10.2] - 2026-08-05

### Fixed

- **Report filenames no longer carry runs of hyphens.** A manuscript called
  `Chrysalis - Dome Show Script.codex.yaml` produced
  `chrysalis---dome-show-script-immersive-design-2026-08-05.codex.yaml`. The report
  slug replaced each space with a hyphen and dropped the rest of the punctuation
  individually, so " - " became three. `analysis_writer.analysis_file_id` had the same
  bug and was fixed in 2.5.0; its sibling in `analysis_report.py` was not, and the two
  functions slug the same manuscript name for two different files. Both collapse runs
  now, and `report_slug` is a named function rather than two inline expressions so the
  rule has somewhere to live. Found by running `/analysis` end to end on a real dome
  script rather than by a test — the unit tests all used single-word fixture names.

## [2.10.1] - 2026-08-05

### Fixed

- **`.chapterwise/…` means the project's `.chapterwise/` in every section.**
  Analysis output is file-relative, so `"output_dir": ".chapterwise/reports"` —
  the same string that hides research or an atlas — would have created a second
  marker folder *beside the manuscript*. One pattern has to mean one place, so
  a path into `.chapterwise/` now resolves from the project root whatever the
  section's base. Plain relative paths are unchanged.

## [2.10.0] - 2026-08-05

### Changed

- **One pattern for every section.** v2.9.0 folded research into the settings
  file but left it a special case: it alone defaulted into `.chapterwise/`, on
  the argument that research is an input rather than a deliverable. That is a
  fine thing for a *writer* to choose and a bad thing for the tool to decide —
  it gave one section a shape the others did not have.

  Every section that writes output now has an `output_dir`, resolved by the
  same rules, and **nothing is hidden by default**:

  | Section | `output_dir` | Relative to |
  |---|---|---|
  | `analysis` | `analysis` | the analyzed file |
  | `atlas` | `atlas` | the project root |
  | `reader` | `reader` | the project root |
  | `research` | `research` | the project root |

  Visible or hidden is a value, per section: set
  `"output_dir": ".chapterwise/research"` and it is out of the way.

- **`analysis.report_dir` is now `analysis.output_dir`**, so the key is the
  same everywhere. A settings file written by 2.6–2.9 is migrated on read and
  normalised on the next write — the old key is never silently ignored. The
  flag is `--output-dir`.
- `research` output defaults to a visible `research/` folder at the project
  root rather than `.chapterwise/research/`.

### Note

The only remaining difference between sections is what "relative" means, and
that follows from what the artifact belongs to rather than from taste: an
analysis report describes one manuscript and sits beside it; an atlas, a reader
and a research file belong to the project.

## [2.9.0] - 2026-08-05

### Changed

- **One configuration surface.** `/research` kept its preferences in
  `.claude/chapterwise.local.md` — a second config file, in a different format
  (markdown frontmatter), with its own key vocabulary, for one command. It is
  retired. Research is a section in `.chapterwise/settings.json` like
  everything else:

  ```json
  { "research": { "output_dir": ".chapterwise/research",
                  "format": "codex-md", "depth": "standard" } }
  ```

- **Key names are consistent across sections.** `default_depth` → `depth`
  (matching `analysis.depth`), `output_path` → `output_dir` (matching atlas and
  reader), and the null-means-default sentinel is replaced by a real default.
- `research.format` and `research.depth` are validated at write time, like the
  reader's.
- `references/principles.md` now documents the preference cascade in terms of
  `settings.json` and `settings.py`. The cascade itself is unchanged: plugin
  defaults → settings → command variant → prompt language, and prompt language
  still wins for one run without changing what is saved.

### Added

- A guard asserting no command or doc still points at the retired file, and one
  asserting the sections documented in `principles.md` match `DEFAULTS` in code.

### Note

Research output stays under `.chapterwise/` deliberately. It is reference
material consulted *while* writing; atlases, readers and analysis reports are
derived *from* the manuscript, which is why those sit in visible folders.

## [2.8.0] - 2026-08-05

### Added

- **`/atlas` and `/reader` have settings too.** One file, one section per
  command, so a project has one place to look rather than one per command:

  ```json
  {
    "atlas":  { "output_dir": "atlas", "sections": ["characters", "..."] },
    "reader": { "output_dir": "reader", "template": "minimal", "theme": "light" }
  }
  ```

  Both read settings before asking and skip the question when a value is
  already configured — `/atlas` skips its structure question, `/reader` skips
  template selection — and both offer once to save after a first successful
  build.
- **`settings.py resolve` takes a `section`** — `analysis` (default), `atlas`,
  or `reader` — and returns that section's values with paths already resolved,
  plus a `sources` map and `configured` list scoped to it. Configuring one
  section leaves the others still asking.
- **Output paths know what they belong to.** An analysis report is resolved
  relative to the manuscript it describes; an atlas and a reader are resolved
  relative to the project root, because they are built once for the project.
  All three accept the same forms: bare and `./` relative, leading `/` from the
  project root, `~` literal.
- `reader.template` and `reader.theme` are validated against their real option
  sets, so a typo is refused at write time rather than surfacing as a broken
  build.

### Fixed

- **Reader and atlas choices from older versions are honoured.**
  `design.template` and `design.theme` in a `reader-recipe`, and `sections` in
  an `atlas-recipe`, are read until a settings file exists and folded in when
  one is written — the same treatment analysis already had.

## [2.7.0] - 2026-08-05

### Fixed

- **Settings now apply to every `/analysis` route, not just single-file runs.**
  v2.6.0 wired the settings layer into Section 2 only. The course picker,
  `--plan`, and the `--all` / `--glob` batches never exported a report at all,
  so `report_format` was universal in the script and ignored by three of the
  four routes — configured in name, absent in behaviour.

### Added

- **Section 0: Preflight** in `commands/analysis.md` — one place that states
  how settings are resolved (0a), what may be asked (0b), that every route
  exports reports (0c), and that the save offer happens once per project rather
  than once per file (0d). Sections 1, 2, 5 and 6 all defer to it.
- **Course runs, plan runs, and batches export reports.** One per module per
  file, honouring `report_format` and `report_dir`. The volume is stated before
  starting — a 3-module course over 28 chapters says "84 reports" up front —
  and `--no-report` or `"report": false` turns it off for good.
- Doc guards in `tests/test_settings.py` assert every route section references
  the preflight steps, and that the settings block documented in the command
  matches `DEFAULTS` in code.

## [2.6.0] - 2026-08-05

### Added

- **`.chapterwise/settings.json` — declared project configuration.** What this
  project does by default, read before anything is asked and written only when
  the user says so:

  ```json
  {
    "version": 1,
    "analysis": {
      "report": true,
      "report_format": "codex",
      "report_dir": "analysis",
      "depth": "auto"
    }
  }
  ```

  Resolution, lowest to highest: **plugin defaults → `settings.json` → flags.**
  A flag wins for that run and is never written back — one `--report=markdown`
  is not a decision about the project.
- **The first run offers to save; later runs do not ask.** `settings.py get`
  returns a `sources` map marking each value `default`, `recipe`, or
  `settings`. `/analysis` asks only about `default` values, so a configured
  project is never re-interviewed.
- **`--report-dir`,** and `analysis.report_dir` behind it. Paths resolve the
  way codex `include` paths do: `analysis` and `./analysis` sit beside the
  analyzed file, `/reports` is from the **project root**, `~/…` is literal.
- **`settings.py`** — `get`, `set`, `resolve`, `defaults` over stdin JSON.
  `analysis_report.build()` reads settings itself, so calling the script
  directly gets the same answer the command does.

### Changed

- **The default report format is now `codex`, not `markdown`.** Structured
  output is the better default for a format-native tool — it re-imports,
  renders in the web app, and can be analyzed further. `--report=markdown` or
  `report_format` in settings changes it.

### Fixed

- **A choice saved by an earlier version is not lost.** `report_format`,
  `report_enabled`, and `depth` left in an older `analysis-recipe` are honoured
  until a settings file exists, and folded in when one is written. Settings are
  intent; recipes are run history, and they had been conflated.

## [2.5.0] - 2026-08-05

### Added

- **The report format is a question, not an assumption.** `/analysis` now asks
  depth *and* report format in one prompt — Markdown, Codex, Both, or none —
  with the proposal pre-selected so accepting is a keystroke. v2.4.0 shipped
  both renderers and a `--report=` flag but only ever *stated* the format in
  prose; choosing Codex meant knowing the flag existed.
- **`--report=both`** writes Markdown and Codex from one run. They share a
  stem, and a collision in either format blocks the write.

### Fixed

- **Codex reports are built through `/chapterwise:format`, not beside it.**
  The renderer hand-rolled its YAML and imitated the format command. It now
  hands the assembled document to `CodexAutoFixer` — the engine behind that
  command — and validates the result against the Codex V1.3 schema.
- **Codex reports were invalid, and nothing noticed.** `sourceFile`,
  `entryCount`, and `scopePath` break the schema's attribute-key rule
  (`^[a-z][a-z0-9_-]*$`). They are now `source_file`, `entry_count`, and
  `scope_path`. Reports written by v2.4.0 should be regenerated with
  `--report-only`.
- **No nested codex document could ever validate.** The V1.3 schema recursed
  into children with `$ref: "#"`, which carries the root's
  `required: [metadata]` — so every child node failed for lacking metadata it
  is not supposed to have. Children now reference a `node` definition where
  metadata is optional. This is why generators never validated their own
  output: it would have failed on everything.
- **YAML timestamps no longer fail validation.** PyYAML resolves an unquoted
  `created: 2025-01-26` into a date object; the spec calls the field a string.
  The validator normalizes dates before checking, so a well-formed document no
  longer fails on how it was written.
- **Validation errors name the node that broke.** A `oneOf` failure used to
  report an entire subtree as "not valid under any of the given schemas". It
  now descends to the deepest cause: `children.2.children.0.images.4: 'url' is
  a required property`.
- **Analysis files had an invalid root id.** It was `<filename>-analysis` with
  the filename verbatim, so any manuscript with a space in its name — most of
  them — produced an id the analysis schema rejects. The stem is now
  slugified, and a legacy invalid id is repaired on the next write.
- **Report ids survive the formatter.** They were `uuid5`, which is
  deterministic but not v4-shaped, so the auto-fixer would have replaced every
  one of them on sight. They are now derived deterministically *and* v4-shaped,
  and a regenerated codex report is byte-identical.

## [2.4.0] - 2026-08-04

### Added

- **Analysis resolution.** Granularity is now depth in the codex tree rather than one
  pass per file. `--depth` takes `root`, an integer, `leaf`, `auto`, `all`, or a comma
  list — `--depth root,leaf` gives a whole-work synthesis *and* a pass over every leaf.
  A dome script holding 9 acts and 36 beats yields 37 analyses instead of 1.
- **Scoped entries.** Results carry a `scope` (`root` or `node:<id>`) plus `scopeName`,
  `scopePath`, `scopeDepth` and `scopeIndex`, and all live in the same `.analysis.json`
  sibling. No new file paths, so `chapterwise-web`, `chapterwise-app` and
  `staleness_checker` need no changes. An entry with no `scope` reads as `root`.
- **`scripts/codex_scan.py`** — structural scan (`scan`) and node resolution (`nodes`).
  `/analysis` now reads a manuscript's shape *before* asking anything, and proposes with
  the numbers that justify it. Structure only, so it stays cheap on long manuscripts.
- **`scripts/analysis_report.py`** — exports readable reports to `<source_dir>/analysis/`
  in markdown or Codex V1.3. A formatter, not an analyst: it never calls a model, so
  regenerating is free and the report cannot drift from the stored results. It walks the
  source tree to emit in document order. `--report-only` re-renders or switches format
  without re-analyzing.
- Report and depth choices persist to `analysis-recipe` — asked once, not every run.

### Changed

- `/analysis` proposes rather than interrogates. One question with the recommendation
  preselected, and any flag suppresses its own question so the command stays scriptable.
- Analysis history is kept **per scope**.
- Entry ids gained a scope suffix; the analysis schema already permitted one.
- `analysis/` documented as a deliverable folder alongside `atlas/` and `reader/`, as
  against `.chapterwise/` for machine state and reference inputs.

### Fixed

- **Analysis history no longer destroys scoped results.** `add_analysis_result()` marked
  every entry in a module stale and trimmed the list to three. That was correct when a
  module held one analysis per file, but writing 37 scoped entries through it kept 3 and
  deleted 34 — it treated other nodes' analyses as older versions of the one being
  written. Staling and trimming now partition by scope.
- **`immersive_design`'s scene-level output shape is reachable.** It shipped in v2.1.0
  defining two shapes, whole-show and scene, but the runner only ever analyzed whole
  files — so for a dome script, which is one file containing its scenes, the scene shape
  could not be produced. Modules with multiple shapes now select by scope.
- **Analysis entries record the model that actually ran.** `analysis_writer.py` defaulted
  to `claude-sonnet-4` and its CLI could not pass anything else, so every `.analysis.json`
  the plugin had written carried that stamp regardless of what produced it. Resolution is
  now `--model` → payload `model` key → `CHAPTERWISE_ANALYSIS_MODEL` → `unknown`. No
  concrete model name is a fallback: an unreported model writes `unknown`, which is
  honest, where a plausible wrong name is not.
- Entry ids collided when many entries were written inside the same second — timestamps
  are second-resolution and a scoped run writes dozens.

## [2.3.0] - 2026-08-04

### Fixed

- **The `immersive` course is reachable again.** It was added to
  `module_loader.py` in v2.1.0 but never wired into `/analysis`, which offered
  four courses and described itself as having four. The course existed in code
  and could not be selected from the picker; `immersive_design` was only
  reachable by naming it directly or through `--all` / `--plan`. It now appears
  in the picker, the `analysis list` output, the `--plan` summary, and the
  progress-language table.
- **`/analysis` claimed 31 modules.** There are 33.
- **`/pipeline` hid `--skip-analysis`.** The flag was described in the body but
  missing from `argument-hint`, so it never surfaced in the command's own help.
- **`/index` documented a `--scan` flag that does not exist.**
  `index_generator.py` has no such argument and the generator always scans. The
  use-case table now describes what actually happens.
- **Three commands were missing their namespaced triggers.**
  `chapterwise:spreadsheet`, `chapterwise:convert-to-markdown`, and
  `chapterwise:format-regen-ids` now exist, matching every sibling command.
- **`/research-deep` could not be invoked by its own filename.** Its only
  triggers were `research:deep` and `chapterwise:research:deep`, so
  `research-deep` (the name the file and the skill actually carry) did not
  resolve. Both forms now work.

### Changed

- **`plugins/chapterwise/README.md` is now a full command reference.** It was a
  40-line stub listing 20 of the 24 commands with one-line descriptions. It now
  documents every command with arguments, workflow, inputs and outputs, worked
  examples, and caveats, plus the Codex V1.3 format, project layout, the
  staleness model, all 33 analysis modules grouped by course, the
  `.analysis.json` shape, and how to author a custom module.
- **Root `README.md`** carries working install instructions (add the
  marketplace, then install from it) and links to the reference rather than
  duplicating it.

### Removed

- **Redundant root `.claude-plugin/plugin.json`.** This repo is a marketplace;
  the stub declared the whole repo an empty plugin with no `commands/` beside
  it, and had drifted to 2.1.0 while the real manifest read 2.2.0.

## [2.2.0] - 2026-08-04

### Added

- **Codex V1.3 support** across schemas, scripts, and commands. The plugin had been
  emitting V1.2 while the published spec moved to V1.3.
- **Content array documentation in `/format`** — the command that formats arbitrary
  documents now knows the V1.3 content array: item fields, the `text` / `blockquote` /
  `diagram` / `spreadsheet` types, `width` layout, and the extended include resolver.
  Previously `width` and the new content types were documented only inside `/diagram`
  and `/spreadsheet`, so `/format` never emitted them.
- **`scripts/codex_version.py`** — single source of truth for `CURRENT_FORMAT_VERSION`
  and `SUPPORTED_FORMAT_VERSIONS`. Every script that stamps a `formatVersion` now
  imports it instead of hardcoding a literal.
- **`tests/test_codex_version.py`** — 26 tests covering version constants, V1.3 schema
  acceptance (content arrays, widths, include extensions), auto-fixer version handling,
  and a drift guard that fails the build if any script hardcodes a version stamp again.

### Fixed

- **Auto-fixer silently downgraded V1.3 documents.** `_ensure_v1_metadata` rewrote any
  `formatVersion` outside `['1.0','1.1','1.2']` to `'1.2'`, so a valid V1.3 file was
  quietly reverted on every run. It now recognizes 1.3, and never rewrites a document
  that already declares a supported version — the fixer repairs integrity, it does not
  migrate between versions.
- **Codex schema rejected valid V1.3 files.** The `formatVersion` enum capped at `1.2`.
- **`scrivener_file_writer.py` stamped `formatVersion: "2.1"`** on generated
  `.index.codex.yaml` files — the plugin's own version number, not a codex format
  version, and not a valid value under any spec revision.

### Changed

- Schemas renamed to track the spec they implement: `codex-v1.3.schema.json`,
  `analysis-v1.3.schema.json`, `research-v1.3.schema.json`. `schema_validator.py` and
  all docs updated. Analysis and research schemas accept `1.2` and `1.3` so existing
  `.analysis.json` files keep validating.
- Codex schema gained `metadata.iconset`, top-level `key` / `display` / `animation_url`,
  and V1.3 content-section fields (`width` enum, `include` with diagram and spreadsheet
  extensions).
- New documents are stamped `1.3`. Documents declaring `1.0`–`1.2` remain valid and are
  left as they are.

### Note

`.spreadsheet.yaml` files carry their own independent `formatVersion: "1.0"`, matching
`chapterwise-web`'s generator. That value is unrelated to the codex spec version and was
deliberately left alone.

## [2.1.0] - 2026-08-04

### Added

- **immersive_design** module — immersive experience design for dome shows, planetarium
  pieces, and projection installations. Identifies and proposes immersive effects,
  maps crescendo/lull rhythm, and flags vestibular comfort risk. Runs at whole-show
  level (arc, motion budget, breath coverage, the landing) and scene level (effects in
  play, proposed effects, rhythm, local comfort load).
- **references/immersive-effects.md** — catalog of 59 named effects across nine
  categories. Each carries mechanic, target reaction, arc position, comfort risk,
  caveats, and a sourcing confidence tag. Expanded from the previous 19-name list;
  all 19 legacy names preserved.
- **references/immersive-comfort.md** — vestibular thresholds (~20°/s rotation,
  multi-axis rotation as the robust risk finding, earth-fixed horizon as the primary
  mitigation), fulldome pacing numbers, attention-cue hierarchy, and arc models.
  Marks every claim as measured / guideline / consensus rather than presenting
  practitioner consensus as settled fact.
- **immersive** course grouping.
- Test suite covering module discovery, catalog field integrity, closed vocabularies,
  and standing guards against reintroducing retired vocabulary.

### Changed

- **gag_analysis renamed to comedy_analysis.** The module analyzes comedy; the name
  came from an unrelated meaning of "gag" used in immersive design. Category moved
  from `Specialized Analysis` to `Writing Craft`. Prompt content unchanged.
- The word "gag" no longer appears anywhere in the plugin. Immersive techniques are
  called **effects**.
- `/atlas` no longer uses billing vocabulary. Passes were previously annotated
  `(free)` and `(paid)`, with a "cost estimate" in credits and a "Free entity preview"
  option — all inherited from the web app's billing model. Plugin users bring their own
  compute, so passes now describe scale of work and the preview option is a scope
  choice rather than a tier.

### Fixed

- `immersive_design` declares `category: Immersive Design`, matching chapterwise-core
  exactly, where the plugin previously diverged.

## [1.0.0] - 2026-01-25

### Added

- Initial release as Claude Code plugin
- **format** skill - Convert content to Chapterwise Codex V1.2 format
  - Auto-fixer for common integrity issues
  - UUID generation and validation
  - Timecode auto-calculation
  - YAML/JSON recovery
- **explode** skill - Extract children into separate files
  - Type-based filtering
  - Custom output patterns
  - Auto-fix on extracted files
- **implode** skill - Merge included files back into parent
  - Recursive include resolution
  - Source file cleanup
  - Empty folder deletion
- **index** skill - Generate project index files
  - Auto-discovery of content
  - Pattern-based include/exclude
  - Display configuration
- **lite** skill - Codex Lite (Markdown with frontmatter)
  - Frontmatter validation
  - Word count calculation
  - Title extraction from H1

### Notes

- Packaged from project-scoped skills at `.claude/skills/chapterwise-codex:*`
- Compatible with Claude Code 1.0.33+
- Requires Python 3.8+ for helper scripts
