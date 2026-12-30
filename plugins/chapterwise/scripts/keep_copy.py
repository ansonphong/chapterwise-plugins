"""
A true copy first, before a script writes over a file of the writer.

The copies go to `.chapterwise/backup/<time>-<command>/` in the project. Their
names end in `.backup`, so no reader takes them for chapters. Git leaves the
folder out by a .gitignore of its own; the writer's .gitignore is not touched.
"""

import os
import re
import shutil
import unicodedata
from datetime import datetime
from pathlib import Path

import yaml

from settings import SETTINGS_DIR, find_project_root


# The fields at the top of a Markdown chapter: all before them, and the fields.
FRONT = re.compile(r'\A(\ufeff?\s*)---[ \t]*\r?\n(.*?)^---[ \t]*(?=\r?\n|\Z)', re.S | re.M)


class Stop(Exception):
    """A reason, in the writer's words, to leave a file as it is."""


def all_backups(file):
    return find_project_root(file) / SETTINGS_DIR / 'backup'


def backup_folder(file, action):
    """Make a new folder that belongs to this run alone, also when two start at once."""
    stamp = datetime.now().strftime('%Y-%m-%d-%H%M%S')
    all_backups(file).mkdir(parents=True, exist_ok=True)
    count = 1
    while True:
        folder = all_backups(file) / f'{stamp}-{action}{"" if count == 1 else f"-{count}"}'
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            count += 1


def in_backup(folder, path):
    """The place of a file's copy."""
    root = folder.parent.parent.parent
    try:
        inside = path.relative_to(root)
    except ValueError:
        inside = Path(path.name)
    return folder / inside.parent / (inside.name + '.backup')


def keep(folder, path):
    """Copy a file as it is. A copy that is there already is never written over."""
    copy = in_backup(folder, path)
    copy.parent.mkdir(parents=True, exist_ok=True)
    ignore = folder.parent / '.gitignore'
    if not ignore.exists():
        ignore.write_text('*\n', encoding='utf-8')
    if not copy.exists():
        shutil.copy2(path, copy)
    return copy


def one_name(path):
    """Names that a Mac takes for one file come out the same."""
    return unicodedata.normalize('NFC', unicodedata.normalize('NFD', str(path)).casefold())


def short(name, most=200):
    """A name that fits on the disk, which counts bytes and not letters."""
    return name.encode('utf-8')[:most].decode('utf-8', 'ignore')


def add_file(path, content):
    """Write a new file. When the name is taken by something else, it gets a number."""
    path, count = Path(path), 1
    while True:
        place = path if count == 1 else path.with_stem(f'{path.stem}-{count}')
        try:
            with open(place, 'xb') as file:
                file.write(content)
            return place
        except FileExistsError:
            if place.is_file() and place.read_bytes() == content:
                return place
            count += 1


def has_remarks(path, text):
    """Whether a codex file, or the front matter of Markdown, has remarks (#)."""
    if path.suffix.lower() == '.json':
        return False
    if path.suffix.lower() == '.md':
        front = FRONT.match(text)
        text = front[2] if front else ''
    text = text.removeprefix('\ufeff')
    try:
        after = 0
        for token in yaml.scan(text, yaml.SafeLoader):
            start, end = token.start_mark.index, token.end_mark.index
            if '#' in text[after:start]:
                return True
            # A remark can also stand behind the | or > of a long text.
            if isinstance(token, yaml.ScalarToken) and token.style in ('|', '>'):
                if '#' in text[start:end].split('\n')[0]:
                    return True
            after = max(after, end)
        return '#' in text[after:]
    except yaml.YAMLError:
        raise Stop(f'{path.name} cannot be read. It was left as it is.')


class Saver:
    """Writes for one run of a command. Each project gets its copies in one folder."""

    def __init__(self, action):
        self.action = action
        self.folders = {}
        self.dry_run = False

    def check(self, path, text):
        """Stop if this text must not go over the file. Returns what is there now."""
        path = Path(path).resolve()
        if not path.exists():
            return None
        try:
            before = path.read_bytes().decode('utf-8')
        except UnicodeDecodeError:
            raise Stop(f'{path.name} cannot be read. It was left as it is.')
        if before != text and has_remarks(path, before):
            raise Stop(f'{path.name} has remarks (#) that would get lost. It was left as it is.')
        if not os.access(path, os.W_OK):
            raise Stop(f'{path.name} may not be changed on this computer. It was left as it is.')
        return before

    def save(self, path, text):
        path = Path(path).resolve()
        before = self.check(path, text)
        if self.dry_run:
            return
        if before is not None:
            if '\r\n' in before and before.count('\n') == before.count('\r\n') and '\r\n' not in text:
                text = text.replace('\n', '\r\n')
            if before == text:
                return
            root = find_project_root(path)
            if root not in self.folders:
                self.folders[root] = backup_folder(path, self.action)
            keep(self.folders[root], path)
        path.write_bytes(text.encode('utf-8'))

    def copies(self):
        return [str(folder) for folder in self.folders.values()]

    def tell(self):
        """Say where the copies are, if any were made."""
        for folder in self.copies():
            print(f'Copies of the files as they were: {folder}')
