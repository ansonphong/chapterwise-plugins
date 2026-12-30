#!/usr/bin/env python3
"""
Put the chapters that have files of their own back into the book.

    python3 implode_codex.py BOOK          says what will happen
    python3 implode_codex.py BOOK --yes    does it

The chapters are moved line by line, and chapters inside chapters come along.
The merged files move to a folder that the command names; none is deleted. If
anything would get lost, the command stops and the book stays as it was.
"""

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import unquote

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from keep_copy import Stop, all_backups, backup_folder, in_backup, one_name
from move_chapters import (
    READABLE, STAMP, children, cut, is_include, lines, links, lock_question, locked, newline,
    parse, quoted, read, reason, refuse_doubled_ids, refuse_lost_lines, replace, shifted,
    without_stamp,
)
from settings import find_project_root

FRONT = re.compile(r'\A\ufeff?---[ \t]*\r?\n(.*?\n)?---[ \t]*(?:\r?\n|\Z)', re.S)


def is_includable_file(name):
    return str(name).lower().endswith(READABLE)


def place_of(include, here, root):
    """The file an include line means, or a reason to stop."""
    if not is_includable_file(include):
        raise Stop(f'{include} is not a codex or Markdown file.')
    # A slash means the project. Older versions of /explode meant the folder.
    for folder in (root, here) if include.startswith('/') else (here,):
        path = (folder / include.lstrip('/')).resolve()
        if path.is_file():
            return path
    raise Stop(f'{include} was not found.')


def markdown_as_codex(text, path):
    """A Markdown chapter: its front matter as it is, and all its text as body."""
    match = FRONT.match(text)
    if match and match[1] and is_only_text(match[1]):
        match = None  # The writer's --- is a line across the page.
    front, body = (match[1] or '', text[match.end():]) if match else ('', text)
    fields = parse(front, path.name) if front.strip() else {}
    if 'body' in fields:
        raise Stop(f'{path.name} has a field called body and a text too.')
    body = re.sub(r'\A(?:[ \t]*\r?\n)+', '', body)
    line = newline(text)
    if not fields.get('type'):
        front += f'type: document{line}'
    if not (fields.get('name') or fields.get('title')):
        heading = re.search(r'^#\s+(.+?)\s*$', body, re.M)
        front += f'name: {quoted(heading[1] if heading else path.stem)}{line}'
    if body:
        last = re.search(r'(?:\r?\n)*\Z', body)[0].count('\n')
        front += f'body: |2{"-" if not last else "" if last == 1 else "+"}{line}'
        front += '  ' + shifted(body, 2)
    return front, body.replace('\r\n', '\n')


def is_only_text(front):
    try:
        return isinstance(yaml.safe_load(front), str)
    except yaml.YAMLError:
        return False


def chapter(path, root):
    """The text of an included file as it goes into the book, and what it says."""
    text, body = read(path).removeprefix('\ufeff'), ''
    if path.suffix.lower() == '.json':
        raise Stop(f'{path.name} is a JSON file. Convert it to .codex.yaml first.')
    if path.suffix.lower() == '.md':
        text, body = markdown_as_codex(text, path)
    data = parse(text, path.name)
    if body and data.get('body') != body:
        raise Stop(f'The text of {path.name} does not come out the same.')
    text, data = without_stamp(re.sub(r'\A---[ \t]*\r?\n', '', text), data)
    if not text.strip():
        raise Stop(f'{path.name} is empty.')
    try:
        same = yaml.safe_load('- ' + shifted(text, 2)) == [data]
    except yaml.YAMLError:
        same = False
    if not same:
        raise Stop(f'{path.name} cannot be put into another file as it is written.')
    return text, data


def listed(data):
    return data['children'] if isinstance(data.get('children'), list) else []


def include_lines(text, name, data, section=None):
    """Every include line of a file, also in the sections inside it."""
    for child, (node, place) in zip(listed(data), children(text, name, section)):
        if is_include(child):
            yield child, place
        elif isinstance(child, dict):
            yield from include_lines(text, name, child, node)


def filled(path, root, merged, gone, above=()):
    """The text of a file with every chapter it includes put in."""
    if path in above:
        raise Stop(f'{path.name} includes itself.')
    text = chapter(path, root)[0] if above else read(path)
    data = parse(text, path.name)
    after, position = '', 0
    for section, (start, end, column) in include_lines(text, path.name, data):
        if start < position:
            raise Stop(f'{path.name} uses the same chapters in two places.')
        if len(section) > 1:
            raise Stop(f'The include line for {section["include"]} has other fields with it.')
        file = place_of(section['include'], path.parent, root)
        own = filled(file, root, merged, gone, above + (path,))
        if file.parent != path.parent:
            link = next(links(parse(own, file.name), file.parent), None)
            if link:
                raise Stop(f'{file.name} has a link to {link}. It would not be found '
                           f'from the folder of {path.name}.')
        if file in merged:
            raise Stop(f'{file.name} is included more than once.')
        merged.append(file)
        _, stops = cut(text, start, end, column)
        if not own.endswith('\n') and text[:stops].endswith('\n'):
            own += newline(own)
        gone += [line for line in lines(text[start:stops]) if not line.lstrip().startswith('#')]
        remark = every_remark(text[start:stops], newline(text))
        after += text[position:start] + remark + text[start:start + column] + shifted(own, column)
        position = stops
    return after + text[position:]


def every_remark(text, line):
    """A remark behind an include line gets a line of its own above it."""
    path = r"""include\s*:\s*(?:"(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|(?:\S|[ \t]+(?![#\s]))+)"""
    found = re.findall(r'(?:^|\s)(#[^\r\n]*)', re.sub(path, '', text, count=1))
    indent = re.match(r' *', text)[0]
    return ''.join(indent + remark + line for remark in found)


def whole_chapters(data, path, root):
    """The sections of a file with every included chapter in its place, without
    touching a line."""
    if listed(data):
        data['children'] = [
            expected(place_of(child['include'], path.parent, root), root) if is_include(child)
            else whole_chapters(child, path, root) if isinstance(child, dict) else child
            for child in data['children']]
    return data


def expected(path, root):
    return whole_chapters(chapter(path, root)[1], path, root)


def plain_values(path):
    try:
        found = yaml.safe_load(path.read_text(encoding='utf-8'))
    except (yaml.YAMLError, ValueError):
        return ''
    return one_name(json.dumps(found, ensure_ascii=False, default=str))


def still_used(files, book, root):
    """Merged files that another file of the project still names."""
    used = {}
    for path in root.rglob('*'):
        inside = path.relative_to(root)
        if (any(part.startswith('.') for part in inside.parts) or path in files or path == book
                or not is_includable_file(path.name) or not path.is_file()):
            continue
        text = one_name(path.read_text(encoding='utf-8', errors='replace'))
        if '\\' in text and path.suffix.lower() in ('.yaml', '.yml'):
            text += plain_values(path)  # "caf\\u00e9" is a name too.
        text += html.unescape(unquote(text))
        for file in files:
            if one_name(file.name) in text:
                used.setdefault(file, f'{path.name} points to it too')
    return used


def implode(book, yes=False):
    """Returns the merged files, those that stay and why, and the folder of the copies."""
    book = Path(book).resolve()
    if book.suffix.lower() not in ('.yaml', '.yml'):
        raise Stop(f'{book.name} is not a .codex.yaml file.')
    root = find_project_root(book)
    before, merged, gone = read(book), [], []
    after = filled(book, root, merged, gone)
    if not merged:
        return [], {}, None
    data = parse(after, book.name)
    whole = whole_chapters(parse(before, book.name), book, root)
    if data != whole:
        raise Stop('The book does not come out the same.')
    refuse_doubled_ids(data)
    refuse_lost_lines(before + '\n' + '\n'.join(read(path) for path in merged),
                      '\n'.join([after, *gone, *stamps(merged)]))
    used = still_used(merged, book, root)
    used.update({path: 'it is outside the project' for path in merged
                 if not path.is_relative_to(root)})
    folder = None
    if yes:
        folder = backup_folder(book, 'implode')
        replace(book, before, after, folder)
        for path in merged:
            if path not in used:
                copy = in_backup(folder, path)
                try:
                    copy.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(path, copy)
                except OSError:
                    used[path] = 'it could not be moved'
    return merged, used, folder


def stamps(merged):
    """The lines of /explode that are taken out again."""
    return [found for path in merged for found in STAMP.findall(read(path).removeprefix('\ufeff'))]


def main():
    parser = argparse.ArgumentParser(description='Put included chapters back into the book.')
    parser.add_argument('book')
    parser.add_argument('--yes', action='store_true',
                        help='do it; only after the writer said yes to this run')
    args = parser.parse_args()
    book = Path(args.book).resolve()
    try:
        merged, used, folder = implode(book, args.yes)
    except (Stop, OSError) as error:
        print(f'Stopped. {book.name} is as it was. {reason(error)}')
        return 1
    if not merged:
        print(f'{book.name} includes no other files. Nothing was changed.')
        return 0
    count = f'{len(merged)} file{"s" if len(merged) > 1 else ""}'
    if args.yes:
        print(f'Put {count} into {book.name}. All lines were compared, and none is missing.')
        print(f'The book as it was, and the merged files: {folder}')
    else:
        print(f'Nothing was changed yet. This will put {count} into {book.name}. No word changes.')
        print(f'First a copy of the book goes to {all_backups(book)}')
        print('The merged files move there too. None is deleted.')
        print(lock_question(list(locked(whole_chapters(
            parse(read(book), book.name), book, find_project_root(book))))))
    for path in merged:
        why = f'  (stays: {used[path]})' if path in used else ''
        print(f'  {path}{why}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
