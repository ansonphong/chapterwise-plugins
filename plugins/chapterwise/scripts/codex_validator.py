#!/usr/bin/env python3
"""
Codex Validator — Validate and auto-fix .codex.yaml and .md files.

Usage:
  echo '{"path": "./my-novel/", "fix": true}' | python3 codex_validator.py

Output:
  {"valid": true, "issues": [], "fixes_applied": []}

Validation checks:
- All .md files have valid YAML frontmatter with type and name fields
- All .codex.yaml files parse as valid YAML
- Ids are present and unique in the .md files
- index.codex.yaml children reference files that exist on disk
- Word counts are there and not 0

Auto-fix actions (when fix: true), in .md files only, after a true copy:
- Add a missing type or name field
- Add a missing id, and give the second of two equal ones a new id
- Set a word count that is missing or 0

All input via stdin JSON, all output via stdout JSON.
"""
import json
import sys
import os
import re
import uuid

try:
    import yaml
except ImportError:
    sys.stderr.write("PyYAML required: pip3 install pyyaml\n")
    sys.exit(1)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import careful_yaml
from keep_copy import Saver, Stop

saver = Saver("check")


def generate_id():
    """Generate a short UUID for codex nodes."""
    return str(uuid.uuid4())[:8]


def count_words(text):
    """Count words in text, stripping markdown formatting."""
    clean = re.sub(r"^---.*?---\s*", "", text, count=1, flags=re.DOTALL)
    clean = re.sub(r"[#*_`\[\]()>]", " ", clean)
    return len(clean.split())


def validate_project(path, fix=False):
    """Validate a Chapterwise project directory."""
    issues = []
    fixes_applied = []
    seen_ids = {}

    if not os.path.isdir(path):
        return {"valid": False, "issues": [f"Path is not a directory: {path}"], "fixes_applied": []}

    # Collect all relevant files
    md_files = []
    codex_files = []
    index_file = None

    for root, dirs, files in os.walk(path):
        # Skip hidden directories except .chapterwise
        dirs[:] = [d for d in dirs if not d.startswith(".") or d == ".chapterwise"]
        for fname in files:
            fpath = os.path.join(root, fname)
            rel = os.path.relpath(fpath, path)
            if fname == "index.codex.yaml":
                index_file = fpath
                codex_files.append((fpath, rel))
            elif fname.endswith(".codex.yaml"):
                codex_files.append((fpath, rel))
            elif fname.endswith(".md") and not fname.startswith("_"):
                md_files.append((fpath, rel))

    # Validate .codex.yaml files
    for fpath, rel in codex_files:
        try:
            with open(fpath, encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if not isinstance(data, dict):
                issues.append({"file": rel, "severity": "high", "issue": "YAML does not parse to a mapping"})
        except (yaml.YAMLError, UnicodeDecodeError) as e:
            issues.append({"file": rel, "severity": "high", "issue": f"Invalid YAML: {e}"})

    # Validate .md files with frontmatter
    for fpath, rel in md_files:
        try:
            with open(fpath, encoding="utf-8", newline="") as f:
                raw = f.read()
            fm, body = careful_yaml.split_markdown(raw)
        except (Stop, UnicodeDecodeError) as reason:
            issues.append({"file": rel, "severity": "medium", "issue": f"Cannot be read, and was left as it is. {reason}"})
            continue

        if fm is None:
            issues.append({"file": rel, "severity": "medium", "issue": "Missing or invalid YAML frontmatter"})
            if fix:
                name = os.path.splitext(os.path.basename(fpath))[0].replace("-", " ").replace("_", " ").title()
                new_fm = {"type": "chapter", "name": name, "id": generate_id()}
                wc = count_words(raw)
                if wc > 0:
                    new_fm["word_count"] = wc
                start = "\r\n\r\n" if "\r\n" in raw else "\n\n"
                if _saved(fpath, careful_yaml.join_markdown(new_fm, start + raw.removeprefix("\ufeff")), rel, issues):
                    fixes_applied.append(f"Added frontmatter to {rel}")
            continue

        file_fixes = []

        # Check required fields
        if "type" not in fm:
            issues.append({"file": rel, "severity": "medium", "issue": "Missing required field: type"})
            if fix:
                fm["type"] = "chapter"
                file_fixes.append(f"Added type='chapter' to {rel}")

        if "name" not in fm:
            issues.append({"file": rel, "severity": "medium", "issue": "Missing required field: name"})
            if fix:
                name = os.path.splitext(os.path.basename(fpath))[0].replace("-", " ").replace("_", " ").title()
                fm["name"] = name
                file_fixes.append(f"Added name='{name}' to {rel}")

        # Check ID
        file_id = str(fm.get("id") or "")
        if not file_id:
            issues.append({"file": rel, "severity": "low", "issue": "Missing id field"})
            if fix:
                fm["id"] = generate_id()
                file_fixes.append(f"Generated id for {rel}")
        else:
            if file_id in seen_ids:
                issues.append({"file": rel, "severity": "high", "issue": f"Duplicate id '{file_id}' (also in {seen_ids[file_id]})"})
                if fix:
                    fm["id"] = generate_id()
                    file_fixes.append(f"Regenerated duplicate id in {rel}")
            else:
                seen_ids[file_id] = rel

        # Check word count
        wc = fm.get("word_count")
        if wc is None or wc == 0:
            actual_wc = count_words(body)
            if actual_wc > 0:
                issues.append({"file": rel, "severity": "low", "issue": f"Missing/zero word_count (actual: {actual_wc})"})
                if fix:
                    fm["word_count"] = actual_wc
                    file_fixes.append(f"Set word_count={actual_wc} in {rel}")

        if file_fixes and _saved(fpath, careful_yaml.join_markdown(fm, body), rel, issues):
            fixes_applied.extend(file_fixes)

    # Validate index references
    if index_file and os.path.isfile(index_file):
        try:
            with open(index_file, encoding="utf-8") as f:
                index_data = yaml.safe_load(f)
            if isinstance(index_data, dict) and "children" in index_data:
                _validate_children(index_data["children"], path, issues, md_files, fixes_applied)
        except (yaml.YAMLError, UnicodeDecodeError):
            pass  # Already caught above

    valid = all(i.get("severity") != "high" for i in issues)
    return {"valid": valid, "issues": issues, "fixes_applied": fixes_applied}


def _saved(fpath, text, rel, issues):
    """Write a file after a true copy, or say why it was left as it is."""
    try:
        saver.save(fpath, text)
        return True
    except Stop as reason:
        issues.append({"file": rel, "severity": "low", "issue": str(reason)})
        return False


def _validate_children(children, base_path, issues, md_files, fixes_applied):
    """Validate index children references."""
    if not isinstance(children, list):
        return
    md_rel_set = {rel for _, rel in md_files}
    for child in children:
        if isinstance(child, dict) and "file" in child:
            child_path = os.path.join(base_path, child["file"])
            if not os.path.exists(child_path):
                issues.append({
                    "file": "index.codex.yaml",
                    "severity": "high",
                    "issue": f"Phantom reference: {child['file']} not found on disk"
                })
        if isinstance(child, dict) and "children" in child:
            _validate_children(child["children"], base_path, issues, md_files, fixes_applied)


if __name__ == "__main__":
    data = json.load(sys.stdin)
    result = validate_project(data["path"], fix=data.get("fix", False))
    if saver.copies():
        result["copies"] = saver.copies()
    print(json.dumps(result, indent=2))
