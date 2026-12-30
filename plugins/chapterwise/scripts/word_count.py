#!/usr/bin/env python3
"""
Word Count - Update word_count attributes in Codex files

Recursively traverses a codex file and its children, counts words in body
fields, and updates the word_count attribute on each entity.

Usage:
    python word_count.py <file_or_directory> [options]

Examples:
    python word_count.py story.codex.yaml
    python word_count.py chapter.md
    python word_count.py /path/to/codex --recursive
    python word_count.py story.codex.yaml --follow-includes
"""

import os
import sys
import argparse
import logging
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))
import careful_yaml
from keep_copy import Saver, Stop

# One for the whole run, so that all copies are in one folder.
saver = Saver('update-word-count')

logger = logging.getLogger(__name__)


def is_codex_file(file_path: str) -> bool:
    """Check if file is a codex file."""
    lower = file_path.lower()
    return any(lower.endswith(ext) for ext in ['.codex.yaml', '.codex.yml', '.codex.json', '.codex'])


def is_markdown_file(file_path: str) -> bool:
    """Check if file is a markdown file."""
    return file_path.lower().endswith('.md')


def is_codex_like_file(file_path: str) -> bool:
    """Check if file is either a codex or markdown file."""
    return is_codex_file(file_path) or is_markdown_file(file_path)


class WordCounter:
    """Update word counts in codex files."""

    def __init__(self):
        self.entities_updated = 0
        self.total_words = 0
        self.files_modified: List[str] = []
        self.errors: List[str] = []
        self.processed_files: Set[str] = set()
        self.dry_run = False
        self.left = False  # A file was left as it is, because it could not be done.

    def _count_words(self, text: str) -> int:
        """Count words in a text string (split on whitespace)."""
        if not text or not isinstance(text, str):
            return 0
        return len([w for w in text.split() if w])

    def _find_or_create_word_count_attribute(self, attributes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Find an existing word_count attribute or create a new one."""
        # Find existing attribute
        for attr in attributes:
            if attr.get('key') == 'word_count':
                return attr

        # Create new attribute
        new_attr = {
            'key': 'word_count',
            'name': 'Word Count',
            'value': 0,
            'dataType': 'int'
        }
        attributes.append(new_attr)
        return new_attr

    def _update_word_count_in_object(
        self,
        obj: Dict[str, Any],
        parent_dir: str,
        follow_includes: bool
    ) -> bool:
        """Update word count in an object and its children recursively."""
        was_modified = False

        # Check if this object has a body field
        body = obj.get('body')
        if body and isinstance(body, str):
            word_count = self._count_words(body)
            self.total_words += word_count

            # Ensure attributes array exists
            attributes = obj.get('attributes') or []
            if not isinstance(attributes, list) or not all(isinstance(a, dict) for a in attributes):
                raise Stop(f'The attributes of "{obj.get("name") or obj.get("id")}" are not a list of fields. '
                           'The file was left as it is.')
            if not obj.get('attributes'):
                obj['attributes'] = []
                was_modified = True

            # Find or create word_count attribute
            attr = self._find_or_create_word_count_attribute(obj['attributes'])

            # Update if different
            if attr.get('value') != word_count:
                attr['value'] = word_count
                attr['name'] = 'Word Count'
                attr['dataType'] = 'int'
                was_modified = True
                self.entities_updated += 1

        # Process children recursively
        children = obj.get('children', [])
        if children and isinstance(children, list):
            for child in children:
                if child and isinstance(child, dict):
                    # Check if this is an include directive
                    if 'include' in child and isinstance(child['include'], str) and follow_includes:
                        include_path = child['include']
                        if include_path.startswith('/'):
                            full_path = os.path.join(parent_dir, include_path)
                        else:
                            full_path = os.path.normpath(os.path.join(parent_dir, include_path))

                        # Process the included file if not already processed
                        if full_path not in self.processed_files:
                            self._process_included_file(full_path, follow_includes)
                    else:
                        # Regular child - recurse
                        child_modified = self._update_word_count_in_object(child, parent_dir, follow_includes)
                        was_modified = was_modified or child_modified

        return was_modified

    def _process_included_file(self, file_path: str, follow_includes: bool):
        """Process an included file."""
        # Mark as processed to avoid infinite loops
        self.processed_files.add(file_path)

        if not os.path.exists(file_path):
            self.errors.append(f"Include file not found: {file_path}")
            return

        if not is_codex_file(file_path):
            # Skip markdown files in includes for now
            if is_markdown_file(file_path):
                return
            self.errors.append(f"Include is not a valid codex file: {file_path}")
            return

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            is_json = file_path.lower().endswith('.json')

            if is_json:
                data = careful_yaml.load_json(content)
            else:
                data = careful_yaml.load(content)

            parent_dir = os.path.dirname(file_path)
            was_modified = self._update_word_count_in_object(data, parent_dir, follow_includes)

            if was_modified:
                self._write_codex_file(file_path, data, 'json' if is_json else 'yaml')

        except Exception as e:
            self.left = True
            self.errors.append(f"{file_path}: {e}")

    def _write_codex_file(self, file_path: str, data: Dict[str, Any], fmt: str):
        """Write codex data to file, after a true copy."""
        if fmt == 'json':
            import json
            saver.save(file_path, json.dumps(data, indent=2, ensure_ascii=False))
        else:
            saver.save(file_path, careful_yaml.dump(data))
        if not self.dry_run:
            self.files_modified.append(file_path)

    def _update_word_count_in_markdown(self, file_path: str, dry_run: bool = False) -> bool:
        """Update word count in a markdown file."""
        with open(file_path, 'r', encoding='utf-8', newline='') as f:
            frontmatter, body = careful_yaml.split_markdown(f.read())

        # If no frontmatter, can't update
        if not frontmatter:
            self.errors.append(f"No frontmatter found in: {file_path}")
            return False

        word_count = self._count_words(body)
        self.total_words += word_count
        if frontmatter.get('word_count') == word_count:
            return False  # No change needed

        frontmatter['word_count'] = word_count
        saver.save(file_path, careful_yaml.join_markdown(frontmatter, body))
        self.entities_updated += 1
        return True

    def update_word_counts(
        self,
        input_path: str,
        follow_includes: bool = False,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        Update word counts in a codex or markdown file.

        Returns:
            Dict with keys: success, entities_updated, total_words, files_modified, errors
        """
        # Reset state
        self.entities_updated = 0
        self.total_words = 0
        self.files_modified = []
        self.errors = []
        self.processed_files = set()
        self.dry_run = saver.dry_run = dry_run
        self.left = False

        try:
            if not os.path.exists(input_path):
                raise FileNotFoundError(f"Input file not found: {input_path}")

            # Mark this file as processed
            self.processed_files.add(input_path)

            # Check if this is a markdown file
            if is_markdown_file(input_path):
                # Handle Codex Lite (Markdown) format
                was_modified = self._update_word_count_in_markdown(input_path, dry_run)

                if was_modified and not dry_run:
                    self.files_modified.append(input_path)

                return {
                    'success': not self.left,
                    'entities_updated': self.entities_updated,
                    'total_words': self.total_words,
                    'files_modified': self.files_modified,
                    'errors': self.errors
                }

            # Handle full Codex format files
            with open(input_path, 'r', encoding='utf-8') as f:
                file_content = f.read()

            is_json = input_path.lower().endswith('.json')

            if is_json:
                codex_data = careful_yaml.load_json(file_content)
            else:
                codex_data = careful_yaml.load(file_content)

            # Validate structure
            if not codex_data or not isinstance(codex_data, dict):
                raise ValueError("Invalid codex file structure")

            parent_dir = os.path.dirname(input_path)

            # Update word counts recursively
            was_modified = self._update_word_count_in_object(codex_data, parent_dir, follow_includes)

            if was_modified:
                self._write_codex_file(input_path, codex_data, 'json' if is_json else 'yaml')

            return {
                'success': not self.left,
                'entities_updated': self.entities_updated,
                'total_words': self.total_words,
                'files_modified': self.files_modified,
                'errors': self.errors
            }

        except Exception as e:
            return {
                'success': False,
                'entities_updated': 0,
                'total_words': 0,
                'files_modified': self.files_modified,
                'errors': [str(e)] + self.errors
            }


def process_directory(
    directory_path: str,
    recursive: bool = False,
    follow_includes: bool = False,
    dry_run: bool = False,
    include_markdown: bool = True
) -> Tuple[int, int]:
    """
    Process all codex files in a directory.

    Returns:
        Tuple of (successful_count, failed_count)
    """
    # Find all codex files
    extensions = ['.codex.yaml', '.codex.yml', '.codex.json', '.codex']
    if include_markdown:
        extensions.append('.md')

    codex_files = []

    if recursive:
        for root, dirs, files in os.walk(directory_path):
            for file in files:
                if any(file.endswith(ext) for ext in extensions):
                    codex_files.append(os.path.join(root, file))
    else:
        for file in os.listdir(directory_path):
            file_path = os.path.join(directory_path, file)
            if os.path.isfile(file_path) and any(file.endswith(ext) for ext in extensions):
                codex_files.append(file_path)

    if not codex_files:
        print("No codex files found")
        return 0, 0

    print(f"Found {len(codex_files)} file(s)\n")

    successful = 0
    failed = 0
    total_words = 0
    total_updated = 0

    for i, file_path in enumerate(codex_files, 1):
        print(f"[{i}/{len(codex_files)}] Processing: {file_path}")

        counter = WordCounter()
        result = counter.update_word_counts(file_path, follow_includes, dry_run)

        if result['success']:
            successful += 1
            total_words += result['total_words']
            total_updated += result['entities_updated']

            if result['entities_updated'] > 0:
                done = 'Would update' if dry_run else 'Updated'
                print(f"    {done}: {result['entities_updated']} entities, {result['total_words']:,} words")
            else:
                print(f"    No changes ({result['total_words']:,} words)")
        else:
            failed += 1
        for error in result['errors']:
            print(f"    {error}")

    print(f"\n{'='*60}")
    print(f"Summary:")
    print(f"  Files processed: {len(codex_files)}")
    print(f"  Successful: {successful}")
    print(f"  Failed: {failed}")
    print(f"  Entities updated: {total_updated}")
    print(f"  Total words: {total_words:,}")
    saver.tell()
    print(f"{'='*60}")

    return successful, failed


def tell_failure(result):
    """Name every file that was left, and those that were changed before."""
    for error in result['errors']:
        print(f"Failed: {error}")
    for file in result['files_modified']:
        print(f"Changed: {file}")
    saver.tell()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Update word_count attributes in Codex files',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python word_count.py story.codex.yaml
    python word_count.py chapter.md
    python word_count.py /path/to/codex --recursive
    python word_count.py story.codex.yaml --follow-includes
    python word_count.py story.codex.yaml --dry-run
        """
    )

    parser.add_argument('path', help='File or directory to process')
    parser.add_argument('-r', '--recursive', action='store_true', help='Process directories recursively')
    parser.add_argument('--follow-includes', action='store_true', help='Process included files')
    parser.add_argument('-d', '--dry-run', action='store_true', help='Preview without making changes')
    parser.add_argument('--no-markdown', action='store_true', help='Skip .md files when processing directories')
    parser.add_argument('-v', '--verbose', action='store_true', help='Verbose output')

    args = parser.parse_args()

    if args.verbose:
        logging.basicConfig(level=logging.DEBUG)
    else:
        logging.basicConfig(level=logging.INFO)

    path = Path(args.path)

    if not path.exists():
        print(f"Error: Path not found: {path}")
        sys.exit(1)

    print(f"{'[DRY RUN] ' if args.dry_run else ''}Updating word counts")

    if path.is_file():
        print(f"File: {path}\n")

        counter = WordCounter()
        result = counter.update_word_counts(str(path), args.follow_includes, args.dry_run)

        if result['success']:
            print(f"Entities updated: {result['entities_updated']}")
            print(f"Total words: {result['total_words']:,}")

            if result['files_modified']:
                print(f"\nFiles modified:")
                for f in result['files_modified']:
                    print(f"  - {f}")

            if result['errors']:
                print(f"\nWarnings:")
                for e in result['errors']:
                    print(f"  - {e}")

            saver.tell()
            sys.exit(0)
        else:
            tell_failure(result)
            sys.exit(1)

    elif path.is_dir():
        print(f"Directory: {path}")
        print(f"Recursive: {args.recursive}")
        print(f"Follow includes: {args.follow_includes}")
        print()

        successful, failed = process_directory(
            str(path),
            args.recursive,
            args.follow_includes,
            args.dry_run,
            not args.no_markdown
        )
        sys.exit(0 if failed == 0 else 1)

    else:
        print(f"Error: Invalid path: {path}")
        sys.exit(1)


if __name__ == '__main__':
    main()
