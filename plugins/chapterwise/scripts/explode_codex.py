#!/usr/bin/env python3
"""
Give the chapters of a book files of their own.

    python3 explode_codex.py BOOK                    says what will happen
    python3 explode_codex.py BOOK --yes              does it
    python3 explode_codex.py BOOK --types character  only these types

The chapters are moved line by line. Their words, ids, remarks and layout do
not change, and the order in the book stays. If anything would get lost, the
command stops and the book stays as it was.
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codex_version import CURRENT_FORMAT_VERSION
from keep_copy import Stop, all_backups, backup_folder, in_backup, one_name, short
from move_chapters import (
    STAMP, children, cut, ids, is_include, links, lock_question, locked,
    newline, parse, quoted, read, reason, refuse_doubled_ids, refuse_lost_lines, replace, title,
    without_stamp,
)

PATTERN = './{type}s/{name}.codex.yaml'


def file_safe(value):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', str(value))
    return short(re.sub(r'\s+', '-', name.strip())[:100]).strip('.') or 'untitled'


def new_place(book, section, index, pattern, taken):
    place = pattern
    for key, value in (('type', section.get('type') or 'node'), ('name', title(section)),
                       ('id', section.get('id')), ('index', index)):
        place = place.replace('{' + key + '}', file_safe(value))
    stem = re.sub(r'(\.codex)?(\.ya?ml)?$', '', place)
    count = 1
    while True:
        path = (book.parent / f'{stem}{"" if count == 1 else f"-{count}"}.codex.yaml').resolve()
        if not path.is_relative_to(book.parent):
            raise Stop('The new files must stay in the folder of the book.')
        same = one_name(path)
        if not path.exists() and same not in taken:
            taken.add(same)
            return path
        count += 1


def plan(book, types=None, pattern=PATTERN):
    """The new text of the book and of each new file. Writes nothing."""
    if book.suffix.lower() not in ('.yaml', '.yml'):
        raise Stop(f'{book.name} is not a .codex.yaml file.')
    before = read(book)
    data = parse(before, book.name)
    places = children(before, book.name)
    refuse_doubled_ids(data)
    wanted = {name.lower() for name in types or []}
    after, position, files, taken = '', 0, {}, set()
    for index, (_, (start, end, column)) in enumerate(places):
        section = data['children'][index]
        if is_include(section):
            continue
        kind = section.get('type', '') if isinstance(section, dict) else ''
        if wanted and str(kind).lower() not in wanted:
            continue
        name = title(section)
        if not isinstance(section, dict) or not list(ids({'id': section.get('id')})):
            raise Stop(f'"{name}" has no id.')
        path = new_place(book, section, index, pattern, taken)
        if path.parent != book.parent:
            link = next(links(section, book.parent), None)
            if link:
                raise Stop(
                    f'"{name}" has a link to {link}. It would not be found from '
                    f'{path.parent.name}/. With --output-pattern "./{{name}}.codex.yaml" '
                    f'the new files stay beside the book, and the link still works.')
        own, stops = cut(before, start, end, column)
        line = newline(before)
        if 'metadata' not in section:
            own = (f'metadata:{line}  formatVersion: "{CURRENT_FORMAT_VERSION}"{line}'
                   f'  extractedFrom: {quoted(book.name)}{line}') + own
        elif 'formatVersion' not in (section['metadata'] or {}):
            raise Stop(f'"{name}" has metadata of its own, without a formatVersion.')
        elif STAMP.search(own):
            raise Stop(f'"{name}" has the metadata lines of an older /explode (extractedFrom). '
                       '/implode would take them out. Remove them first if they are not yours.')
        files[path] = own
        place = path.relative_to(book.parent).as_posix()
        after += before[position:start] + before[start:start + column]
        # A book that ends without a line end still does.
        after += f'include: {quoted("./" + place)}{line if before[:stops].endswith(chr(10)) else ""}'
        position = stops
    return before, after + before[position:], files


def compare(book, before, after, files):
    """Read the new files from the disk and put them together again."""
    data, old = parse(after, book.name), parse(before, book.name)
    for index, section in enumerate(data.get('children') or []):
        path = (book.parent / section['include']).resolve() if is_include(section) else None
        if path in files:
            data['children'][index] = parse(read(path), path.name)
            if 'metadata' not in old['children'][index]:
                data['children'][index] = without_stamp(read(path), data['children'][index])[1]
    if data != old:
        wrong = next((title(a) for a, b in zip(old['children'], data['children']) if a != b),
                     book.name)
        raise Stop(f'"{wrong}" does not come out the same.')
    refuse_lost_lines(before, after + '\n' + '\n'.join(read(path) for path in files))


def explode(book, types=None, pattern=PATTERN, yes=False):
    """Returns the new files and, when it was done, the folder of the copy."""
    book = Path(book).resolve()
    before, after, files = plan(book, types, pattern)
    if not files or not yes:
        return list(files), None
    written, made = [], []
    try:
        for path, text in files.items():
            for parent in [p for p in reversed(path.parents) if not p.exists()]:
                parent.mkdir()
                made.append(parent)
            with open(path, 'xb') as file:
                written.append(path)
                file.write(text.encode('utf-8'))
        compare(book, before, after, files)
        folder = backup_folder(book, 'explode')
        replace(book, before, after, folder)
    except BaseException:
        for path in written:
            path.unlink()
        for parent in reversed(made):
            if not any(parent.iterdir()):
                parent.rmdir()
        raise
    return written, folder


def main():
    parser = argparse.ArgumentParser(description='Give the chapters of a book files of their own.')
    parser.add_argument('book')
    parser.add_argument('--types', help='only these types, with commas: character,location')
    parser.add_argument('--output-pattern', default=PATTERN,
                        help='where the files go: {type}, {name}, {id}, {index}')
    parser.add_argument('--yes', action='store_true',
                        help='do it; only after the writer said yes to this run')
    args = parser.parse_args()
    book = Path(args.book).resolve()
    types = [name.strip() for name in args.types.split(',') if name.strip()] if args.types else None
    try:
        files, folder = explode(book, types, args.output_pattern, args.yes)
    except (Stop, OSError) as error:
        print(f'Stopped. {book.name} is as it was. {reason(error)}')
        return 1
    if not files:
        print(f'{book.name} has no chapters to move. Nothing was changed.')
        return 0
    count = f'{len(files)} chapter{"s" if len(files) > 1 else ""}'
    if args.yes:
        print(f'Moved {count} out of {book.name}. All lines were compared, and none is missing.')
        print(f'A copy of the book as it was: {in_backup(folder, book)}')
    else:
        print(f'Nothing was changed yet. This will move {count} out of {book.name} '
              'into files of their own. No word changes, and the order stays.')
        print(f'First a copy of the book goes to {all_backups(book)}')
        print(lock_question(list(locked(parse(read(book), book.name)))))
    for path in files:
        print(f'  {path.relative_to(book.parent)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
