"""
Move chapters between a book and files of their own, for /explode and /implode.

Chapters are moved as whole lines and never written out again by a YAML
library. That is why remarks, ids, line ends and the writer's layout stay.
Every move is read back and compared before the book itself is replaced.
"""

import json
import os
import re
import shutil
from collections import Counter

import yaml

from keep_copy import Stop, keep

READABLE = ('.yaml', '.yml', '.json', '.codex', '.md')
# The lines that /explode puts on top of a new file, and /implode takes away again.
# Metadata that looks any different is the writer's own, and stays.
STAMP = re.compile(r'^metadata:\r?\n  formatVersion: "[^"\r\n]*"\r?\n'
                   r'  extractedFrom: "(?:[^"\\\r\n]|\\.)*"(?:\r?\n|\Z)(?![ \t]+\S)', re.M)
LINK_KEYS = {'include', 'url', 'src', 'href', 'image', 'images', 'path', 'file'}
LINK_IN_TEXT = re.compile(r'\]\(\s*<?([^)>\s]+)|\b(?:src|href)\s*=\s*["\']([^"\']+)', re.I)


def read(path):
    try:
        return path.read_bytes().decode('utf-8')
    except (OSError, UnicodeDecodeError) as error:
        raise Stop(f'{path.name} cannot be read: {error}')


def parse(text, name):
    try:
        data = yaml.safe_load(text)
    except (yaml.YAMLError, ValueError) as error:
        mark = getattr(error, 'problem_mark', None)
        where = f' Look at line {mark.line + 1}.' if mark else ''
        raise Stop(f'{name} cannot be read as a codex file.{where}')
    if not isinstance(data, dict):
        raise Stop(f'{name} is not a codex file.')
    return data


def title(section):
    if isinstance(section, dict):
        for key in ('name', 'title', 'id'):
            if section.get(key):
                return str(section[key])
    return 'a chapter without a name'


def lines(text):
    return re.findall(r'[^\n]*\n|[^\n]+$', text)


def newline(text):
    return '\r\n' if '\r\n' in text else '\n'


def children(text, name, section=None):
    """Each child of the book, or of a section in it, and where it begins and ends:
    (node, (start, end, column))."""
    if section is None:
        parse(text, name)
        section = yaml.compose(text, yaml.SafeLoader)
    if not isinstance(section, yaml.MappingNode):
        return []
    found = [value for key, value in section.value if key.value == 'children']
    if len(found) > 1:
        raise Stop(f'{name} has two lists called children in one place. '
                   f'Look at line {found[1].start_mark.line}.')
    if not found or not isinstance(found[0], yaml.SequenceNode) or not found[0].value:
        return []
    found = found[0]
    if found.flow_style:
        raise Stop(f'{name} has its children on one line, in brackets.')
    places = [(text.rfind('\n', 0, node.start_mark.index) + 1, node.start_mark.column)
              for node in found.value]
    last = found.end_mark.index
    if text[last - 1:last] != '\n' and last < len(text):
        last = text.rfind('\n', 0, last) + 1
    ends = [start for start, _ in places[1:]] + [last]
    return [(node, (start, end, column))
            for node, (start, column), end in zip(found.value, places, ends)]


def cut(text, start, end, column):
    """The lines of one child, moved to the left, and where they really end."""
    own = lines(text[start:end])
    # Remarks before the next chapter belong to the book. Empty lines at the
    # end move along, because they can be part of the text.
    last = count = len(own)
    while count > 1:
        count -= 1
        bare = own[count].lstrip(' ')
        if bare.strip() and not (bare[0] == '#' and len(own[count]) - len(bare) < column):
            break
        if bare.strip():
            last = count
    own = own[:last]
    moved = [own[0][column:]]
    for line in own[1:]:
        fits = not line[:column].strip(' ') and len(line.rstrip('\r\n')) >= column
        moved.append(line[column:] if fits else line.lstrip(' '))
    return ''.join(moved), start + len(''.join(own))


def shifted(text, column):
    """The lines moved to the right, to stand after a dash. Empty lines stay."""
    first, *rest = lines(text)
    return first + ''.join(
        line if not line.strip('\r\n') else ' ' * column + line for line in rest)


def links(value, folder, key=None):
    """Links that are counted from the folder the text is in."""
    if isinstance(value, dict):
        for name, item in value.items():
            yield from links(item, folder, name)
    elif isinstance(value, list):
        for item in value:
            yield from links(item, folder, key)
    elif isinstance(value, str):
        found = [value] if key in LINK_KEYS else [a or b for a, b in LINK_IN_TEXT.findall(value)]
        for link in found:
            fixed = re.match(r'[a-z][a-z0-9+.-]*:|#|//', link, re.I)
            # A slash means the project. Older versions of /explode meant the folder.
            if link and not fixed and (link[0] != '/' or key == 'include'
                                       and (folder / link[1:]).exists()):
                yield link


def is_include(section):
    return isinstance(section, dict) and isinstance(section.get('include'), str)


def ids(section):
    """Every id in a section and in the sections under it."""
    if isinstance(section, dict):
        if section.get('id') is not None:
            yield str(section['id'])
        for child in section.get('children') or []:
            yield from ids(child)


def refuse_doubled_ids(data):
    doubled = [name for name, count in Counter(ids(data)).items() if count > 1]
    if doubled:
        raise Stop('More than one chapter has the id ' + ', '.join(doubled) + '.')


def without_stamp(text, data):
    """A chapter without the lines that /explode put on top: its text and its data."""
    found = STAMP.search(text)
    if not found or set(data.get('metadata') or {}) != {'formatVersion', 'extractedFrom'}:
        return text, data
    return (text[:found.start()] + text[found.end():],
            {key: value for key, value in data.items() if key != 'metadata'})


def every_line(text):
    """The lines of a text, without the layout around them."""
    bare = (re.sub(r'^[-\s\ufeff]+', '', line).rstrip('\r\n') for line in lines(text))
    return Counter(line for line in bare if line.strip())


def refuse_lost_lines(before, after):
    lost = every_line(before) - every_line(after)
    if lost:
        raise Stop('This line would be lost: ' + next(iter(lost)))


def replace(book, before, after, folder):
    """Keep a true copy of the book, then put the new text in its place."""
    new = book.with_name(f'.{book.name}.new')
    try:
        # Only one run can make this file, so two runs never change the book at once.
        file = open(new, 'xb')
    except FileExistsError:
        raise Stop(f'Another run is changing it now, or was cut off. If none is, remove {new}')
    try:
        with file:
            file.write(after.encode('utf-8'))
        copy = keep(folder, book)
        if copy.read_bytes() != before.encode('utf-8') or book.read_bytes() != copy.read_bytes():
            raise Stop(f'{book.name} was changed by something else just now. Try again.')
        shutil.copymode(book, new)
        os.replace(new, book)
    except BaseException:
        new.unlink(missing_ok=True)
        raise


def lock_question(names):
    """What Claude must ask before it runs the command with --yes."""
    if names:
        return ('AI NO TOUCH is set by the writer in: ' + ', '.join(names) + '. Name this in the '
                'question. Run it again with --yes only after the writer said yes to it.')
    return 'Ask the writer, and run it again with --yes only after a yes.'


def locked(section):
    """The names of the book and its chapters that carry a lock of their own."""
    if isinstance(section, dict):
        if section.get('ai_no_touch') is True:
            yield title(section)
        for child in section.get('children') or []:
            yield from locked(child)


def reason(error):
    """Why a run stopped, without the words of the computer."""
    if isinstance(error, OSError) and error.filename:
        return f'{error.filename}: {error.strerror}.'
    return str(error)


def quoted(path):
    return json.dumps(path, ensure_ascii=False)
