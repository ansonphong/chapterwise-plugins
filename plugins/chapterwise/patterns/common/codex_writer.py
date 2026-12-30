#!/usr/bin/env python3
"""
codex_writer.py — JSON-in/JSON-out script that writes Chapterwise project output files.

Input (stdin): JSON with output_dir, format, structure, chapters, metadata, special_sections
Output (stdout): JSON with files_created, index_path, total_words
"""

import json
import os
import re
import sys
import uuid

import yaml

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import careful_yaml
from keep_copy import Saver, Stop, one_name, short

saver = Saver("import")


def slugify(title: str) -> str:
    """Convert a title to a filename-safe slug."""
    # Strip special characters
    slug = re.sub(r"[()&,.\[\]+]", "", title)
    # A slash would mean a folder
    slug = re.sub(r"[/\\\x00-\x1f]", "-", slug)
    # Spaces to hyphens
    slug = slug.replace(" ", "-")
    # Collapse multiple hyphens
    slug = re.sub(r"-{2,}", "-", slug)
    # Lowercase
    slug = slug.lower()
    # Strip leading/trailing hyphens
    return short(slug.strip("-")).strip("-")


def short_uuid() -> str:
    """Generate a short 8-character UUID hex string."""
    return uuid.uuid4().hex[:8]


def markdown_text(item: dict) -> str:
    """A single Markdown file with YAML frontmatter in Codex Lite format."""
    frontmatter = {
        "type": item.get("type", "chapter"),
        "name": item.get("title", ""),
        "id": short_uuid(),
        "word_count": item.get("word_count", 0),
    }

    tags = item.get("tags", [])
    if tags:
        frontmatter["tags"] = tags

    # Fields that the chapter had before the import stay, and its id most of all.
    frontmatter.update(careful_yaml.load(item.get("fields") or "{}"))

    content = item.get("content", "")
    end = "\n" if content and not content.endswith("\n") else ""
    return careful_yaml.join_markdown(frontmatter, f"\n\n{content}{end}")


def index_text(metadata: dict, children: list) -> str:
    """The index.codex.yaml file."""
    index_data = {
        "type": "project",
        "name": metadata.get("title", ""),
    }

    author = metadata.get("author", "")
    if author:
        index_data["author"] = author

    index_data["children"] = children

    return yaml.dump(index_data, default_flow_style=False, allow_unicode=True, sort_keys=False)


def main():
    raw = sys.stdin.read()
    data = json.loads(raw)

    output_dir = data["output_dir"]
    structure = data.get("structure", "flat")
    chapters = data.get("chapters", [])
    special_sections = data.get("special_sections", [])
    metadata = data.get("metadata", {})

    # All items to write (special sections first, then chapters)
    all_items = list(special_sections) + list(chapters)
    if all("start" in item for item in all_items):
        all_items.sort(key=lambda item: item["start"])

    os.makedirs(output_dir, exist_ok=True)

    files_created = 0
    total_words = 0
    children = []
    writes = []
    taken = set()

    for item in all_items:
        title = item.get("title", "untitled")
        slug = slugify(title) or "untitled"

        # Determine directory for this file
        if structure == "folders_per_part" and "part" in item:
            part_value = item["part"]
            part_slug = slugify(str(part_value))
            part_dir = os.path.join(output_dir, f"part-{part_slug}")
            folder = f"part-{part_slug}/"
        else:
            folder = ""

        # Two chapters can have the same title. Each gets a file of its own.
        relative_file = f"{folder}{slug}.md"
        count = 1
        while one_name(relative_file) in taken:
            count += 1
            relative_file = f"{folder}{slug}-{count}.md"
        taken.add(one_name(relative_file))
        writes.append((os.path.join(output_dir, relative_file), item))
        files_created += 1
        total_words += item.get("word_count", 0)

        child_entry = {
            "file": relative_file,
            "type": item.get("type", "chapter"),
            "name": title,
        }
        children.append(child_entry)

    index_path = os.path.join(output_dir, "index.codex.yaml")
    texts = [(index_path, index_text(metadata, children))]
    texts += [(filepath, markdown_text(item)) for filepath, item in writes]
    try:
        # If one file of the writer has to stay, nothing is written.
        for filepath, text in texts:
            saver.check(filepath, text)
        for filepath, _ in texts:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
        for filepath, text in texts:
            saver.save(filepath, text)
    except (Stop, OSError) as reason:
        sys.stderr.write(f"{reason}\n")
        for folder in saver.copies():
            sys.stderr.write(f"Copies of the files as they were: {folder}\n")
        sys.exit(1)
    files_created += 1

    result = {
        "files_created": files_created,
        "index_path": "index.codex.yaml",
        "total_words": total_words,
    }
    if saver.copies():
        result["copies"] = saver.copies()

    print(json.dumps(result))


if __name__ == "__main__":
    main()
