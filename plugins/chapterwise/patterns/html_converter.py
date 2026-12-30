#!/usr/bin/env python3
"""
html_converter.py — Convert HTML files or web page exports into Chapterwise projects.

JSON-in/JSON-out pattern script.

Input (stdin):
    {"source": "/path/to/file.html", "output_dir": "/path/to/output/"}

    source may also be a directory of .html files.

Optional fields:
    "config": {
        "chapter_pattern": "^Chapter\\s+\\d+",
        "heading_level": "h1",
        "strip_navigation": true,
        "strip_ads": true,
        "extract_images": true,
        "output_format": "markdown",
        "structure": "flat"
    }

Output (stdout):
    {"event": "complete", "files": 3, "total_words": 150, "output_dir": "/path/to/output/"}

CLI usage:
    python3 html_converter.py source.html output/
    python3 html_converter.py /path/to/html/folder/ output/

Library dependency:
    BeautifulSoup 4  (pip install beautifulsoup4)
"""

import json
import os
import re
import subprocess
import sys

from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# Default configuration
# ---------------------------------------------------------------------------

CONFIG = {
    "chapter_pattern": "",
    "heading_level": "h1",
    "strip_navigation": True,
    # Words of the book can look like an ad, for example in class="chapter-ad".
    "strip_ads": False,
    "extract_images": True,
    "output_format": "markdown",
    "structure": "flat",
}

# ---------------------------------------------------------------------------
# Script directory — used to locate common/ utilities
# ---------------------------------------------------------------------------

script_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(script_dir, "common"))
from chapter_text import by_number, left_out, missing, read_text  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def emit(event: dict) -> None:
    """Write a JSON progress event to stdout."""
    print(json.dumps(event, ensure_ascii=False), flush=True)


def word_count(text: str) -> int:
    """Return a rough word count for the given text."""
    return len(text.split())


def slugify(title: str) -> str:
    """Convert a title to a filename-safe slug."""
    slug = re.sub(r"[()&,.\[\]+]", "", title)
    slug = slug.replace(" ", "-")
    slug = re.sub(r"-{2,}", "-", slug)
    slug = slug.lower().strip("-")
    return slug or "untitled"


def run_common(script_name: str, input_data: dict) -> dict:
    """
    Call one of the common/ utility scripts via subprocess.

    Args:
        script_name: filename inside common/, e.g. "codex_writer.py"
        input_data:  dict to serialise as JSON and pipe to the script's stdin

    Returns:
        Parsed JSON dict from the script's stdout.

    Raises:
        RuntimeError if the subprocess exits non-zero or stdout is not valid JSON.
    """
    script_path = os.path.join(script_dir, "common", script_name)
    result = subprocess.run(
        ["python3", script_path],
        input=json.dumps(input_data),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        stderr = result.stderr.strip()
        raise RuntimeError(
            f"{script_name} exited with code {result.returncode}: {stderr}"
        )
    stdout = result.stdout.strip()
    if not stdout:
        raise RuntimeError(f"{script_name} produced no output")
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"{script_name} output is not valid JSON: {exc}\nRaw: {stdout[:300]}"
        ) from exc


# ---------------------------------------------------------------------------
# HTML noise stripping (heuristic)
# ---------------------------------------------------------------------------

# CSS selectors / tag+attribute patterns for elements to remove
# A <header> or <footer> can hold the title or the last words of a chapter, so they stay.
NAV_SELECTORS = ["nav", "[role='navigation']"]

AD_SELECTORS = [
    ".ad", ".ads", ".advert", ".advertisement", ".advertising",
    ".banner", ".sponsored", ".promo", ".promotion",
    "[class*='ad-']", "[id*='ad-']", "[class*='-ad']", "[id*='-ad']",
    "[class*='advert']", "[id*='advert']",
    ".sidebar", "#sidebar",
]


def strip_noise(soup: BeautifulSoup, strip_navigation: bool, strip_ads: bool) -> None:
    """
    Remove navigational and advertising elements from the parsed document in-place.
    """
    selectors = []
    if strip_navigation:
        selectors.extend(NAV_SELECTORS)
    if strip_ads:
        selectors.extend(AD_SELECTORS)

    for selector in selectors:
        for el in soup.select(selector):
            el.decompose()

    # Also strip <script> and <style> blocks regardless of settings
    for tag in soup(["script", "style", "iframe"]):
        tag.decompose()


# ---------------------------------------------------------------------------
# HTML → Markdown conversion
# ---------------------------------------------------------------------------

def node_to_markdown(node, extract_images: bool = True) -> str:
    """
    Recursively convert a BeautifulSoup node tree to Markdown text.

    Handles: headings, paragraphs, bold, italic, links, images, lists, tables,
    code blocks, blockquotes, horizontal rules.
    """
    from bs4 import NavigableString, Tag

    if isinstance(node, NavigableString):
        return str(node)

    if not isinstance(node, Tag):
        return ""

    tag = node.name.lower() if node.name else ""
    children_md = "".join(node_to_markdown(c, extract_images) for c in node.children)

    if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
        level = int(tag[1])
        return f"\n\n{'#' * level} {children_md.strip()}\n\n"

    if tag == "p":
        stripped = children_md.strip()
        return f"\n\n{stripped}\n\n" if stripped else ""

    if tag in ("strong", "b"):
        stripped = children_md.strip()
        return f"**{stripped}**" if stripped else ""

    if tag in ("em", "i"):
        stripped = children_md.strip()
        return f"_{stripped}_" if stripped else ""

    if tag == "a":
        href = node.get("href", "").strip()
        text = children_md.strip() or href
        if href:
            return f"[{text}]({href})"
        return text

    if tag == "img":
        if not extract_images:
            return ""
        src = node.get("src", "").strip()
        alt = node.get("alt", "").strip()
        if src:
            return f"![{alt}]({src})"
        return ""

    if tag in ("ul", "ol"):
        items = []
        ordered = tag == "ol"
        for item in node.children:
            if getattr(item, "name", None) == "li":
                text = "".join(node_to_markdown(c, extract_images) for c in item.children).strip()
            else:
                text = node_to_markdown(item, extract_images).strip()
            if not text:
                continue
            # Old editors put a list inside a list straight between its lines.
            if getattr(item, "name", None) in ("ul", "ol"):
                items.append("\n".join("  " + line for line in text.splitlines()))
            else:
                items.append(f"{sum(line[0] != ' ' for line in items) + 1}. {text}" if ordered else f"- {text}")
        return "\n\n" + "\n".join(items) + "\n\n" if items else ""

    if tag == "li":
        return f"- {children_md.strip()}\n"

    if tag in ("code", "tt"):
        return f"`{children_md}`"

    if tag == "pre":
        inner = node.get_text()
        return f"\n\n```\n{inner}\n```\n\n"

    if tag == "blockquote":
        lines = children_md.strip().splitlines()
        quoted = "\n".join(f"> {line}" for line in lines)
        return f"\n\n{quoted}\n\n"

    if tag == "hr":
        return "\n\n---\n\n"

    if tag in ("br",):
        return "  \n"

    if tag == "table":
        return _table_to_markdown(node)

    if tag in (
        "div", "section", "article", "main", "aside",
        "span", "body", "html", "head", "title",
        "figure", "figcaption", "caption",
        "thead", "tbody", "tfoot", "tr", "td", "th",
    ):
        return children_md

    # Unknown/structural tags — pass through children
    return children_md


def _table_to_markdown(table_node) -> str:
    """Convert an HTML <table> to a Markdown table."""
    rows = table_node.find_all("tr")
    if not rows:
        return ""

    md_rows = []
    for row in rows:
        cells = row.find_all(["th", "td"])
        cell_texts = [c.get_text(separator=" ").strip().replace("|", "\\|") for c in cells]
        md_rows.append("| " + " | ".join(cell_texts) + " |")

    if not md_rows:
        return ""

    # Insert separator after header row
    header = md_rows[0]
    col_count = header.count("|") - 1
    separator = "| " + " | ".join(["---"] * col_count) + " |"
    if len(md_rows) == 1:
        return f"\n\n{header}\n{separator}\n\n"
    return f"\n\n{md_rows[0]}\n{separator}\n" + "\n".join(md_rows[1:]) + "\n\n"


def html_to_markdown(html: str, extract_images: bool = True) -> str:
    """Parse an HTML string and convert its body to Markdown."""
    soup = BeautifulSoup(html, "html.parser")
    body = soup.body or soup
    md = node_to_markdown(body, extract_images)
    # Collapse excessive blank lines
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip()


# ---------------------------------------------------------------------------
# Structure detection and chapter splitting
# ---------------------------------------------------------------------------

def detect_heading_level(soup: BeautifulSoup, preferred: str) -> str:
    """
    Confirm which heading level is actually present in the document.

    Falls back through h1→h2→h3 if the preferred level has no headings.
    """
    for level in (preferred, "h1", "h2", "h3"):
        if soup.find(level):
            return level
    return preferred


def split_by_headings(soup: BeautifulSoup, heading_level: str, cfg: dict) -> list:
    """
    Split the parsed HTML into chapters by the specified heading level.

    With a chapter_pattern, only headings that match begin a chapter. The others stay
    in the text. Text before the first chapter gets a chapter of its own.

    Returns a list of dicts with keys: title, markdown
    """
    pattern = cfg.get("chapter_pattern") or ""
    titles = []
    for heading in soup.find_all(heading_level):
        title = " ".join(heading.get_text(separator=" ").split())
        if title and (not pattern or re.search(pattern, title, re.IGNORECASE)):
            heading.replace_with(soup.new_string(f"\n\nCHAPTERWISECUTSHERE{len(titles)}.\n\n"))
            titles.append(title)

    front, *texts = re.split(r"CHAPTERWISECUTSHERE\d+\.", _body_to_markdown(soup, cfg))
    chapters = [{"title": title, "markdown": text} for title, text in zip(titles, texts)]
    if front.strip() or not chapters:
        name = "(preamble)" if chapters else "Document"
        chapters.insert(0, {"title": name, "markdown": front, "type": "section" if titles else "chapter"})
    return chapters


def _body_to_markdown(soup: BeautifulSoup, cfg: dict) -> str:
    # Browsers also show what stands after </body>, so all but the head counts.
    for head in soup.find_all(["head", "title"]):
        head.decompose()
    return node_to_markdown(soup, cfg.get("extract_images", True))


def split_single_html(html: str, cfg: dict) -> list:
    """
    Parse a single HTML file and split it into chapter dicts.

    Returns a list of dicts: {title, markdown}
    """
    soup = BeautifulSoup(html, "html.parser")
    strip_noise(soup, cfg.get("strip_navigation", True), cfg.get("strip_ads", False))

    preferred_level = cfg.get("heading_level", "h1")
    actual_level = detect_heading_level(soup, preferred_level)

    chapters = split_by_headings(soup, actual_level, cfg)
    return chapters


# ---------------------------------------------------------------------------
# Source handling — single file vs. folder
# ---------------------------------------------------------------------------

def collect_html_files(source: str) -> list:
    """
    If source is a single file, return [source].
    If source is a directory, return sorted list of .html/.htm files inside.
    """
    if os.path.isfile(source):
        return [source]
    if os.path.isdir(source):
        files = [os.path.join(folder, name) for folder, _, names in os.walk(source) for name in names
                 if name.lower().endswith((".html", ".htm", ".xhtml"))]
        return sorted(files, key=lambda path: by_number(os.path.relpath(path, source)))
    raise FileNotFoundError(f"Source not found: {source}")


# ---------------------------------------------------------------------------
# HTML chapter dict → codex_writer chapter dict
# ---------------------------------------------------------------------------

def html_chapter_to_codex(html_chapter: dict, cfg: dict) -> dict:
    """Convert an HTML chapter dict to a codex_writer-compatible chapter dict."""
    title = html_chapter.get("title", "Untitled")
    md = re.sub(r"\n{3,}", "\n\n", html_chapter["markdown"]).strip()

    # Infer type from title
    title_lower = title.lower()
    if "prologue" in title_lower:
        doc_type = "prologue"
    elif "epilogue" in title_lower:
        doc_type = "epilogue"
    else:
        doc_type = html_chapter.get("type", "chapter")

    return {
        "title": title,
        "content": md,
        "word_count": word_count(md),
        "type": doc_type,
        "tags": [],
    }


# ---------------------------------------------------------------------------
# Main conversion pipeline
# ---------------------------------------------------------------------------

def convert(source: str, output_dir: str, config: dict) -> dict:
    """
    Full HTML conversion pipeline:
      1. Detect single-file vs multi-file HTML
      2. Parse HTML with BeautifulSoup
      3. Strip navigation, ads, footers (heuristic)
      4. Detect structure from heading hierarchy
      5. Convert HTML to clean Markdown
      6. Write output via codex_writer

    Returns the final result dict.
    """
    cfg = {**CONFIG, **config}

    emit({"event": "start", "source": source, "output_dir": output_dir})

    # --- Step 1: Collect HTML files ---
    emit({"event": "progress", "step": 1, "message": "Detecting source structure"})
    html_files = collect_html_files(source)
    if not html_files:
        raise ValueError(f"No HTML files found at: {source}")
    is_multi_file = len(html_files) > 1
    emit({
        "event": "progress",
        "step": 1,
        "message": f"Found {len(html_files)} HTML file(s) ({'multi-file' if is_multi_file else 'single-file'})",
    })

    # --- Steps 2–5: Parse and convert ---
    emit({"event": "progress", "step": 2, "message": "Parsing HTML and detecting structure"})

    all_html_chapters, pieces = [], []

    if is_multi_file:
        # Multi-file: each file is treated as one chapter (named by its <title> or filename)
        for html_file in html_files:
            html = read_text(html_file)
            soup = BeautifulSoup(html, "html.parser")
            strip_noise(soup, cfg.get("strip_navigation", True), cfg.get("strip_ads", False))
            pieces += [str(piece) for piece in (soup.body or soup).strings]

            # Use <title> tag or filename as chapter title
            title_tag = soup.find("title")
            file_stem = os.path.splitext(os.path.basename(html_file))[0]
            title = title_tag.get_text().strip() if title_tag else file_stem

            all_html_chapters.append({"title": title, "markdown": _body_to_markdown(soup, cfg)})
    else:
        # Single file: split by heading hierarchy
        html = read_text(html_files[0])
        all_html_chapters = split_single_html(html, cfg)
        soup = BeautifulSoup(html, "html.parser")
        strip_noise(soup, cfg.get("strip_navigation", True), cfg.get("strip_ads", False))
        for head in soup.find_all(["head", "title"]):
            head.decompose()
        pieces = [str(piece) for piece in soup.strings]

    emit({
        "event": "progress",
        "step": 2,
        "message": f"Detected {len(all_html_chapters)} chapter(s)",
    })

    emit({"event": "progress", "step": 3, "message": "Converting HTML to Markdown"})
    chapters = []
    special_sections = []
    special_types = {"prologue", "epilogue"}

    for position, html_ch in enumerate(all_html_chapters):
        codex_ch = {**html_chapter_to_codex(html_ch, cfg), "start": position}
        if codex_ch["type"] in special_types:
            special_sections.append(codex_ch)
        else:
            chapters.append(codex_ch)

    emit({
        "event": "progress",
        "step": 3,
        "message": f"Converted {len(chapters)} chapter(s) and {len(special_sections)} special section(s)",
    })

    lost = missing(pieces, chapters + special_sections)
    if lost:
        emit(left_out(lost))

    # Derive project title
    if os.path.isfile(source):
        project_title = os.path.splitext(os.path.basename(source))[0]
    else:
        project_title = os.path.basename(source.rstrip("/\\")) or "HTML Import"

    # --- Step 6: Write output via codex_writer ---
    emit({"event": "progress", "step": 4, "message": "Writing output files"})
    writer_input = {
        "output_dir": output_dir,
        "format": cfg.get("output_format", "markdown"),
        "structure": cfg.get("structure", "flat"),
        "chapters": chapters,
        "special_sections": special_sections,
        "metadata": {
            "title": project_title,
            "author": "",
            "source_file": source,
            "detection_method": "html_converter",
            "word_count": sum(c.get("word_count", 0) for c in chapters + special_sections),
        },
    }
    writer_result = run_common("codex_writer.py", writer_input)

    files_created = writer_result.get("files_created", 0)
    total_words = writer_result.get("total_words", 0)

    emit({"event": "progress", "step": 4, "message": f"Wrote {files_created} files"})

    result = {
        "event": "complete",
        "files": files_created,
        "total_words": total_words,
        "output_dir": output_dir,
    }
    if writer_result.get("copies"):
        result["copies"] = writer_result["copies"]
    emit(result)
    return result


# ---------------------------------------------------------------------------
# Entry point — supports both stdin JSON mode and CLI mode
# ---------------------------------------------------------------------------

def main() -> int:
    # --- CLI mode: python3 html_converter.py source.html output/ ---
    if len(sys.argv) >= 3:
        source = sys.argv[1]
        output_dir = sys.argv[2]
        config = {}
        if len(sys.argv) >= 4:
            try:
                config = json.loads(sys.argv[3])
            except json.JSONDecodeError:
                print(
                    json.dumps({"event": "error", "message": "Third argument is not valid JSON config"}),
                    flush=True,
                )
                return 1
        try:
            convert(source, output_dir, config)
            return 0
        except Exception as exc:
            print(json.dumps({"event": "error", "message": str(exc)}), flush=True)
            return 1

    # --- Stdin JSON mode ---
    raw = sys.stdin.read()
    if not raw.strip():
        print(
            json.dumps({"event": "error", "message": "No input received on stdin"}),
            flush=True,
        )
        return 1

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(json.dumps({"event": "error", "message": f"Invalid JSON input: {exc}"}), flush=True)
        return 1

    source = payload.get("source", "")
    output_dir = payload.get("output_dir", "")
    config = payload.get("config", {})

    if not source:
        print(json.dumps({"event": "error", "message": "Missing 'source' field"}), flush=True)
        return 1
    if not output_dir:
        print(json.dumps({"event": "error", "message": "Missing 'output_dir' field"}), flush=True)
        return 1

    try:
        convert(source, output_dir, config)
        return 0
    except Exception as exc:
        print(json.dumps({"event": "error", "message": str(exc)}), flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
