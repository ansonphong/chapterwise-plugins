"""/explode and /implode move chapters. Nothing may get lost on the way."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

SCRIPTS = Path(__file__).resolve().parent.parent / 'plugins' / 'chapterwise' / 'scripts'
sys.path.insert(0, str(SCRIPTS))

import explode_codex  # noqa: E402
import implode_codex  # noqa: E402
from move_chapters import Stop  # noqa: E402

BOOK = '''# My book, do not lose this remark
metadata:
  formatVersion: "1.3"
id: book
type: book
name: Book   # working title
children:
  # Before chapter one
  - id: one
    type: chapter
    name: "One: a start"
    ai_no_touch: true  # mine
    body: |
      First.  
      Two spaces above, and  a # sign.

      # Not a remark, a heading
    myOwnField: yes
    attributes:
      - {key: Mood, value: Dark}
    # A remark in chapter one

  # Before Mara
  - id: mara
    type: character
    name: Mara
    summary: >-
      Folded
      words.
  - id: two
    type: chapter
    name: Two
    body: "Second."
    children:
      - id: two-a
        type: scene
        body: |+
          Ends with empty lines.


after: the children
'''


@pytest.fixture
def book(tmp_path):
    (tmp_path / 'index.codex.yaml').write_text('type: project\n')
    path = tmp_path / 'book.codex.yaml'
    path.write_bytes(BOOK.encode())
    return path


def everything(folder):
    return {path.relative_to(folder).as_posix(): path.read_bytes()
            for path in folder.rglob('*') if path.is_file() and '.chapterwise' not in path.parts}


def stopped(action, folder, *words):
    """It stops, says why, and not one byte of the project changed."""
    before = everything(folder)
    with pytest.raises(Stop) as reason:
        action()
    assert everything(folder) == before
    for word in words:
        assert word in str(reason.value)


class TestExplode:
    def test_without_yes_nothing_is_written(self, book):
        before = sorted(book.parent.rglob('*'))
        files, _ = explode_codex.explode(book)
        assert len(files) == 3
        assert sorted(book.parent.rglob('*')) == before

    def test_chapters_move_as_they_are(self, book):
        explode_codex.explode(book, yes=True)
        one = (book.parent / 'chapters' / 'One-a-start.codex.yaml').read_text()
        assert 'ai_no_touch: true  # mine\n' in one
        assert 'First.  \n' in one
        assert '# A remark in chapter one' in one
        assert '{key: Mood, value: Dark}' in one
        assert yaml.safe_load(one)['id'] == 'one'

    def test_book_keeps_order_remarks_and_links(self, book):
        explode_codex.explode(book, yes=True)
        text = book.read_text()
        assert [child['include'] for child in yaml.safe_load(text)['children']] == [
            './chapters/One-a-start.codex.yaml', './characters/Mara.codex.yaml',
            './chapters/Two.codex.yaml']
        for remark in ('# My book, do not lose this remark', '# working title',
                       '# Before chapter one', '# Before Mara', 'after: the children'):
            assert remark in text

    def test_types_do_not_change_the_order(self, book):
        explode_codex.explode(book, ['character'], yes=True)
        children = yaml.safe_load(book.read_text())['children']
        assert [child.get('id') or 'file' for child in children] == ['one', 'file', 'two']

    def test_copy_is_the_original_and_is_never_written_over(self, book):
        for _ in range(2):
            _, folder = explode_codex.explode(book, yes=True)
            assert (folder / 'book.codex.yaml.backup').read_bytes() == BOOK.encode()
            book.write_bytes(BOOK.encode())
        assert len(list((book.parent / '.chapterwise' / 'backup').glob('*-explode*'))) == 2

    def test_two_runs_at_once_keep_the_true_copy(self, book):
        command = [sys.executable, SCRIPTS / 'explode_codex.py', book, '--yes', '--types']
        for run in [subprocess.Popen([*command, kind], stdout=subprocess.DEVNULL)
                    for kind in ('chapter', 'character') * 4]:
            run.wait()
        copies = (book.parent / '.chapterwise' / 'backup').rglob('book.codex.yaml.backup')
        assert BOOK.encode() in [copy.read_bytes() for copy in copies]
        assert {item['id'] for item in implode_codex.whole_chapters(
            yaml.safe_load(book.read_text()), book, book.parent)['children']} == {'one', 'mara', 'two'}

    def test_git_leaves_the_copies_out(self, book):
        git = ['git', '-C', str(book.parent)]
        subprocess.run([*git, 'init', '-q'], check=True)
        explode_codex.explode(book, yes=True)
        shown = subprocess.run([*git, 'status', '--porcelain', '-uall'],
                               capture_output=True, text=True, check=True).stdout
        assert '.chapterwise' not in shown
        assert not (book.parent / '.gitignore').exists()

    def test_never_writes_over_a_file(self, book):
        other = book.parent / 'chapters' / 'Two.codex.yaml'
        other.parent.mkdir()
        other.write_text('mine')
        explode_codex.explode(book, yes=True)
        assert other.read_text() == 'mine'
        assert (other.parent / 'Two-2.codex.yaml').exists()

    @pytest.mark.parametrize('text, word', [
        ('children:\n  - {id: x, name: A}\n  - {id: x, name: B}\n', 'id x'),
        ('children:\n  - id: x\n    name: A\n    children:\n      - {id: x}\n', 'id x'),
        ('children:\n  - {type: chapter, name: Nameless}\n', 'Nameless'),
        ('children:\n  - id: a\n    body: "![map](maps/a.png)"\n', 'maps/a.png'),
        ('children:\n  - id: a\n    name: A\n    children:\n      - include: ./b.codex.yaml\n', 'A'),
        ('children: [{id: a, name: A}]\n', 'one line'),
        ('base: &b {x: 1}\nchildren:\n  - id: a\n    more: *b\n', 'cannot be read'),
        ('children:\n  - id: a\n   bad\n', 'cannot be read'),
        ('children:\n  - id: a\n    metadata: {mine: 1}\n', 'metadata'),
        ('children:\n  - id: a\nchildren:\n  - id: b\n', 'two lists'),
        ('children:\n  - just words\n', 'no id'),
        ('children:\n  - id: a\n    metadata:\n      formatVersion: "1.2"\n      extractedFrom: "o"\n    name: A\n',
         'older /explode'),
    ])
    def test_stops_and_leaves_the_book(self, tmp_path, text, word):
        path = tmp_path / 'book.codex.yaml'
        path.write_text(text)
        stopped(lambda: explode_codex.explode(path, yes=True), tmp_path, word)
        assert not (tmp_path / 'nodes').exists()

    def test_a_link_still_works_beside_the_book(self, tmp_path):
        path = tmp_path / 'book.codex.yaml'
        path.write_text('children:\n  - id: a\n    name: A\n    body: "![map](maps/a.png)"\n')
        files, _ = explode_codex.explode(path, pattern='./{name}.codex.yaml', yes=True)
        assert [file.name for file in files] == ['A.codex.yaml']


class TestThereAndBack:
    @pytest.mark.parametrize('ends', ['\n', '\r\n'])
    def test_the_same_bytes(self, book, ends):
        original = BOOK.replace('\n', ends).encode()
        book.write_bytes(original)
        before = everything(book.parent)
        explode_codex.explode(book, yes=True)
        assert book.read_bytes() != original
        implode_codex.implode(book, yes=True)
        assert everything(book.parent) == before

    @pytest.mark.parametrize('text', [
        'children:\n  - id: a\n    body: |+\n      No line end',
        'children:\n  - id: a\n    metadata:\n      formatVersion: "1.2"  # mine\n    name: A\n',
        'children:\n  - id: a\n    metadata: {formatVersion: "1.2", extractedFrom: x}\n    name: A\n',
        'children:\n  - id: a\n    name: caf\u00e9\n  - id: b\n    name: cafe\u0301\n',
        'children:\n  - id: a\n    name: "One #1"\n  - id: b\n',
    ])
    def test_odd_books_come_back_too(self, tmp_path, text):
        path = tmp_path / 'book.codex.yaml'
        path.write_text(text)
        files, _ = explode_codex.explode(path, yes=True)
        assert len({file.stat().st_ino for file in files}) == len(files)
        implode_codex.implode(path, yes=True)
        assert path.read_text() == text


class TestImplode:
    def part(self, folder, name, text):
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_markdown_keeps_its_heading_fields_and_text(self, tmp_path):
        body = '# The Key\n\nNote: this is prose.  \n    code\n\n\n'
        self.part(tmp_path, 'parts/key.md', '---\ntitle: Key  # mine\nword_count: 7\n---\n\n' + body)
        book = self.part(tmp_path, 'book.codex.yaml',
                         'children:\n  - include: ./parts/key.md # why\n  - id: b\n')
        implode_codex.implode(book, yes=True)
        chapter = yaml.safe_load(book.read_text())['children'][0]
        assert chapter['body'] == body
        assert (chapter['title'], chapter['word_count']) == ('Key', 7)
        assert '# mine' in book.read_text() and '# why' in book.read_text()

    def test_chapters_in_chapters_come_along(self, tmp_path):
        self.part(tmp_path, 'a/a.codex.yaml', 'id: a\nchildren:\n  - include: ./b/b.codex.yaml\n')
        self.part(tmp_path, 'a/b/b.codex.yaml', 'metadata: {created: old}\nid: b\nbody: B\n')
        book = self.part(tmp_path, 'book.codex.yaml', 'children:\n  - include: ./a/a.codex.yaml\n')
        _, _, folder = implode_codex.implode(book, yes=True)
        assert yaml.safe_load(book.read_text()) == {'children': [{'id': 'a', 'children': [
            {'metadata': {'created': 'old'}, 'id': 'b', 'body': 'B'}]}]}
        assert (folder / 'a' / 'b' / 'b.codex.yaml.backup').exists()
        assert not (tmp_path / 'a' / 'b' / 'b.codex.yaml').exists()

    def test_a_file_that_is_used_elsewhere_stays(self, tmp_path):
        shared = self.part(tmp_path, 'mara.codex.yaml', 'id: mara\n')
        other = self.part(tmp_path, 'other.codex.yaml', 'children:\n  - include: ./mara.codex.yaml\n')
        book = self.part(tmp_path, 'book.codex.yaml', 'children:\n  - include: ./mara.codex.yaml\n')
        _, used, _ = implode_codex.implode(book, yes=True)
        assert shared.exists() and used == {shared.resolve(): f'{other.name} points to it too'}

    def test_an_include_inside_a_section_is_put_in_too(self, tmp_path):
        self.part(tmp_path, 'one.codex.yaml', '\ufeff---\nid: one\nname: One\n')
        self.part(tmp_path, 'two.md', '---\n\nWords between lines.\n\n---\n\nMore.\n')
        book = self.part(tmp_path, 'book.codex.yaml', (
            'children:\n  - id: part\n    children:\n      - include: ./one.codex.yaml  # why\n'
            '      - id: x\n  - include: ./two.md\nafter: 1\n'))
        implode_codex.implode(book, yes=True)
        assert book.read_text().startswith(
            'children:\n  - id: part\n    children:\n      # why\n      - id: one\n'
            '        name: One\n      - id: x\n  - type: document\n')
        data = yaml.safe_load(book.read_text())
        assert data['children'][1]['body'] == '---\n\nWords between lines.\n\n---\n\nMore.\n'

    def test_metadata_of_the_writer_stays(self, tmp_path):
        own = '# mine\nmetadata:\n  formatVersion: "1.2"  # old\nid: a\n'
        self.part(tmp_path, 'a.codex.yaml', own)
        book = self.part(tmp_path, 'book.codex.yaml', 'children:\n  - include: ./a.codex.yaml\n')
        implode_codex.implode(book, yes=True)
        for line in own.splitlines():
            assert line in book.read_text()

    @pytest.mark.parametrize('line', [
        '- {include: ./a.codex.yaml}', '- "include": ./a.codex.yaml',
        '- include:\n      ./a.codex.yaml  # why'])
    def test_an_include_can_be_written_in_other_ways(self, tmp_path, line):
        self.part(tmp_path, 'a.codex.yaml', (
            '\ufeffmetadata:\n  formatVersion: "1.3"\n  extractedFrom: "b"  # see "old"\nid: a\n'))
        book = self.part(tmp_path, 'book.codex.yaml', f'children:\n  - id: p\n    children: none\n  {line}\n')
        implode_codex.implode(book, yes=True)
        assert yaml.safe_load(book.read_text())['children'][1]['id'] == 'a'
        assert '# see "old"' in book.read_text()
        assert ('# why' in line) == ('# why' in book.read_text())

    def test_hero_and_hero_are_one_file_on_a_mac(self, tmp_path):
        hero = self.part(tmp_path, 'Hero One.codex.yaml', 'id: h\n')
        self.part(tmp_path, 'other.md', '[see](hero%20one.codex.yaml)\n')
        book = self.part(tmp_path, 'book.codex.yaml', 'children:\n  - include: ./Hero One.codex.yaml\n')
        cafe = self.part(tmp_path, 'caf\u00e9.codex.yaml', 'id: c\n')
        self.part(tmp_path, 'third.codex.yaml', 'children:\n  - include: "./caf\\u00e9.codex.yaml"\n')
        with book.open('a') as file:
            file.write('  - include: ./caf\u00e9.codex.yaml\n')
        implode_codex.implode(book, yes=True)
        assert hero.exists() and cafe.exists()

    def test_a_file_that_cannot_be_moved_is_named(self, tmp_path):
        self.part(tmp_path, 'ro/a.codex.yaml', 'id: a\n')
        book = self.part(tmp_path, 'book.codex.yaml', 'children:\n  - include: ./ro/a.codex.yaml\n')
        (tmp_path / 'ro').chmod(0o555)
        try:
            _, used, _ = implode_codex.implode(book, yes=True)
        finally:
            (tmp_path / 'ro').chmod(0o755)
        assert list(used.values()) == ['it could not be moved']

    @pytest.mark.parametrize('part, word', [
        (None, 'not found'),
        ('id: a\n...\n---\nid: c\n', 'a.codex.yaml cannot be read'),
        ('# above\n---\nid: a\n', 'a.codex.yaml cannot be put'),
        ('metadata:\n  formatVersion: "1.3"\n  extractedFrom: "b"\n', 'empty'),
        ('id: a\nbody: "![x](x.png)"\n', 'x.png'),
        ('id: b\n', 'id b'),
        ('- a list\n', 'not a codex file'),
        ('id: a\nchildren:\n  - include: ../book.codex.yaml\n', 'includes itself'),
        ('id: a\nbody: |\n  no line end', 'same'),
    ])
    def test_stops_and_leaves_the_book(self, tmp_path, part, word):
        if part:
            self.part(tmp_path, 'p/a.codex.yaml', part)
        book = self.part(tmp_path, 'book.codex.yaml',
                         'children:\n  - include: ./p/a.codex.yaml\n  - id: b\n')
        stopped(lambda: implode_codex.implode(book, yes=True), tmp_path, word)


class TestWhatTheWriterIsTold:
    def run(self, script, *arguments):
        return subprocess.run([sys.executable, SCRIPTS / script, *map(str, arguments)],
                              capture_output=True, text=True)

    def test_the_question_names_the_writers_own_lock(self, book):
        told = self.run('explode_codex.py', book)
        assert told.returncode == 0
        assert 'Nothing was changed yet' in told.stdout
        assert 'AI NO TOUCH is set by the writer in: One: a start.' in told.stdout
        assert str(book.parent.resolve() / '.chapterwise' / 'backup') in told.stdout

    def test_stopping_says_so_and_fails(self, tmp_path):
        (tmp_path / 'b.codex.yaml').write_text('children:\n  - {name: X}\n')
        told = self.run('explode_codex.py', tmp_path / 'b.codex.yaml', '--yes')
        assert told.returncode == 1
        assert 'Stopped. b.codex.yaml is as it was.' in told.stdout

    @pytest.mark.parametrize('name', ['explode', 'implode'])
    def test_only_the_writer_starts_the_command(self, name):
        text = (SCRIPTS.parent / 'commands' / f'{name}.md').read_text()
        assert yaml.safe_load(text.split('---')[1])['disable-model-invocation'] is True


def test_accepts_the_files_that_the_schema_allows():
    schema = json.loads((SCRIPTS.parents[2] / 'schemas' / 'codex-v1.3.schema.json').read_text())
    pattern = re.compile(schema['$defs']['node']['properties']['include']['pattern'])
    for name in ('a.codex.yaml', 'a.codex.yml', 'a.codex.json', 'a.yaml', 'a.yml', 'a.json', 'a.md',
                 'a.txt', 'a.png', 'a.py'):
        assert implode_codex.is_includable_file(name) == bool(pattern.match(f'./{name}'))
