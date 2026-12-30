"""No script changes a file of the writer without need, a copy, and a word about it."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

PLUGIN = Path(__file__).resolve().parent.parent / 'plugins' / 'chapterwise'
SCRIPTS = PLUGIN / 'scripts'

BROKEN = '''metadata: {formatVersion: "1.3"}
id: my-book
type: book
name: Book
children:
  - {type: chapter, name: No id, body: "Ends with spaces.  "}
  - {id: twice, type: chapter, name: First, body: text text text text}
  - {id: twice, type: chapter, name: Second, relations: [{targetId: nowhere, type: ally}]}
'''


def run(script, *arguments, stdin=None):
    return subprocess.run([sys.executable, PLUGIN / script, *map(str, arguments)],
                          input=stdin, capture_output=True, text=True)


def everything(folder):
    return {path.relative_to(folder).as_posix(): path.read_bytes()
            for path in folder.rglob('*') if path.is_file() and '.chapterwise' not in path.parts}


def copies(folder):
    return {path.name: path.read_text() for path in folder.rglob('*.backup')}


@pytest.fixture
def project(tmp_path):
    (tmp_path / 'book.codex.yaml').write_text(BROKEN)
    (tmp_path / 'note.md').write_text('# No front matter\n\nText.\n')
    return tmp_path


class TestTheFixerOnlyReports:
    @pytest.mark.parametrize('options', [
        [], ['-r'], ['-r', '--include-md'], ['--re-id'], ['--re-id', '-r'], ['--dry-run'],
        ['-r', '-d', '-v'], ['--validate']])
    @pytest.mark.parametrize('name', ['', 'book.codex.yaml'])
    def test_nothing_is_written(self, project, options, name):
        before = everything(project)
        told = run('scripts/auto_fixer.py', project / name, *options)
        assert told.returncode == 0, told.stderr
        assert 'Nothing was changed' in told.stdout
        assert everything(project) == before
        assert not (project / '.chapterwise').exists()

    def test_it_names_what_is_broken(self, project):
        told = run('scripts/auto_fixer.py', project, '-r').stdout
        assert '"No id" has no id.' in told
        assert '"Second" has the id twice' in told
        assert 'leads to nowhere' in told
        assert 'my-book' not in told  # an id that is there and unique is good


class TestEveryOtherWriter:
    def test_word_count_keeps_a_copy(self, project):
        told = run('scripts/word_count.py', project, '-r')
        assert copies(project)['book.codex.yaml.backup'] == BROKEN
        assert 'Copies of the files as they were:' in told.stdout
        ids = [child.get('id') for child in
               yaml.safe_load((project / 'book.codex.yaml').read_text())['children']]
        assert ids == [None, 'twice', 'twice']

    @pytest.mark.parametrize('script', ['scripts/word_count.py', 'scripts/tag_generator.py'])
    def test_a_file_with_remarks_stays(self, tmp_path, script):
        book = tmp_path / 'book.codex.yaml'
        book.write_text('id: a  # mine\nbody: storm storm storm storm storm\n')
        before = everything(tmp_path)
        told = run(script, book)
        assert 'remarks (#)' in told.stdout
        assert everything(tmp_path) == before

    def test_markdown_keeps_the_id_and_a_copy(self, tmp_path):
        chapter = tmp_path / 'one.md'
        chapter.write_text('---\nid: my-chapter\nname: One\n---\n\n# Mine\n\nText.\n')
        run('scripts/lite_helper.py', chapter)
        assert 'id: my-chapter' in chapter.read_text()
        assert 'id: my-chapter' in copies(tmp_path)['one.md.backup']

    def test_validator_keeps_one_copy_of_the_first_state(self, project):
        before = (project / 'note.md').read_text()
        told = run('scripts/codex_validator.py', stdin=json.dumps({'path': str(project), 'fix': True}))
        assert copies(project) == {'note.md.backup': before}
        assert json.loads(told.stdout)['copies'][0].startswith(str(project.resolve()))

    def test_two_projects_each_keep_their_copy(self, tmp_path):
        texts = {}
        for name in ('book-1', 'book-2'):
            (tmp_path / name).mkdir()
            (tmp_path / name / 'index.codex.yaml').write_text('type: project\n')
            texts[name] = f'id: {name}\nbody: some words\n'
            (tmp_path / name / 'chapter.codex.yaml').write_text(texts[name])
        run('scripts/word_count.py', tmp_path, '-r')
        for name, text in texts.items():
            assert copies(tmp_path / name)['chapter.codex.yaml.backup'] == text

    @pytest.mark.parametrize('script', ['scripts/word_count.py', 'scripts/tag_generator.py'])
    def test_a_dry_run_changes_nothing(self, tmp_path, script):
        words = 'body: storm storm storm storm\n'
        (tmp_path / 'b.codex.yaml').write_text(
            f'id: b\n{words}children:\n  - include: ./c.codex.yaml\n')
        (tmp_path / 'c.codex.yaml').write_text(f'id: c\ntags: [Mine]\n{words}')
        before = everything(tmp_path)
        run(script, tmp_path / 'b.codex.yaml', '--dry-run', '--follow-includes')
        assert everything(tmp_path) == before

    @pytest.mark.parametrize('top', [
        '# The storm\nid: a\n', 'id: a\n#\n', '\ufeff# mine\nid: a\n', 'id: "a"# mine\n',
        'id: a\nsummary: |  # mine\n  x\n', 'id: a\nid: b\n', 'id: a\nattributes: {mood: dark}\n'])
    def test_what_would_get_lost_stays(self, tmp_path, top):
        book, chapter = tmp_path / 'b.codex.yaml', tmp_path / 'c.md'
        book.write_text(top + 'body: |\n  # The storm\n  Words.\n')
        chapter.write_text(f'\n---\n{top}---\n# The storm\n')
        before = everything(tmp_path)
        assert run('scripts/word_count.py', book).returncode == 1
        if 'mood' not in top and '\ufeff' not in top:
            told = run('scripts/word_count.py', tmp_path)
            assert told.returncode == 1 and 'Updated' not in told.stdout
        assert everything(tmp_path) == before

    @pytest.mark.parametrize('ends', ['\n', '\r\n'])
    def test_values_and_words_stay_as_typed(self, tmp_path, ends):
        fields = ('id: 01234567\ntime: 22:45\nedition: 1.10\nanswer: no\nday: 2026-01-02\n'
                  'date: 1247-13-02\nsame: =\n'
                  'color: "#F59E0B"\nnone: ~\n')
        text = '\n\n    Indented # words.  \n\n\n'
        chapter = tmp_path / 'c.md'
        chapter.write_bytes(f'---\n{fields}---{text}'.replace('\n', ends).encode())
        run('scripts/word_count.py', chapter)
        now = chapter.read_bytes().decode()
        assert now.endswith('---' + text.replace('\n', ends))
        for line in fields.replace('"', "'").replace('~', 'null').splitlines():
            assert line + ends in now
        assert 'word_count: 3' in now

    def test_mixed_line_ends_stay(self, tmp_path):
        (tmp_path / 'c.md').write_bytes(b'---\r\nid: a\r\n---\nwords\nmore\n')
        run('scripts/word_count.py', tmp_path / 'c.md')
        assert (tmp_path / 'c.md').read_bytes().endswith(b'---\nwords\nmore\n')

    @pytest.mark.parametrize('text', ['{"body": "first", "body": "second"}', '{"body": "a", "n": 1.10}'])
    def test_json_that_would_come_out_different_stays(self, tmp_path, text):
        (tmp_path / 'c.codex.json').write_text(text)
        assert run('scripts/word_count.py', tmp_path / 'c.codex.json').returncode == 1
        assert (tmp_path / 'c.codex.json').read_text() == text

    def test_a_file_that_may_not_be_changed_is_named(self, tmp_path):
        for name in ('a.md', 'b.md'):
            (tmp_path / name).write_text('Words.\n')
        (tmp_path / 'b.md').chmod(0o444)
        told = run('scripts/codex_validator.py', stdin=json.dumps({'path': str(tmp_path), 'fix': True}))
        result = json.loads(told.stdout)
        assert result['copies'] and 'b.md may not be changed' in told.stdout

    def test_validator_leaves_what_it_cannot_read(self, tmp_path):
        (tmp_path / 'a.md').write_text('---\nname: The End: Part Two\n---\nWords.\n')
        (tmp_path / 'b.md').write_bytes(b'---\nid: b\n---\nCaf\xe9\n')
        before = everything(tmp_path)
        told = run('scripts/codex_validator.py', stdin=json.dumps({'path': str(tmp_path), 'fix': True}))
        assert len(json.loads(told.stdout)['issues']) == 2
        assert everything(tmp_path) == before

    def test_a_damaged_analysis_is_kept(self, tmp_path):
        (tmp_path / 'one.md').write_text('Words.\n')
        (tmp_path / 'one.analysis.json').write_text('{"half": ')
        run('scripts/analysis_writer.py', tmp_path / 'one.md', 'plot', '-', stdin='{"body": "New."}')
        assert copies(tmp_path)['one.analysis.json.backup'] == '{"half": '

    def test_index_of_the_writer_stays(self, project):
        (project / 'index.codex.yaml').write_text('patterns: mine\n')
        before = everything(project)
        assert run('scripts/index_generator.py', project).returncode == 1
        assert everything(project) == before

    @pytest.mark.parametrize('name, way', [('a.md', '--to-codex'), ('b.codex.yaml', '--to-markdown')])
    def test_converting_writes_over_nothing(self, tmp_path, name, way):
        for file in ('a.md', 'a.codex.yaml', 'b.codex.yaml', 'b.md'):
            (tmp_path / file).write_text('name: mine\n')
        before = everything(tmp_path)
        assert run('scripts/convert_format.py', tmp_path / name, way).returncode != 0
        assert everything(tmp_path) == before


class TestImport:
    def write(self, folder, *chapters):
        return run('patterns/common/codex_writer.py', stdin=json.dumps({
            'output_dir': str(folder), 'metadata': {'title': 'Book'},
            'chapters': [{'title': title, 'content': text} for title, text in chapters]}))

    def test_chapters_with_one_title_both_stay(self, tmp_path):
        told = self.write(tmp_path, ('Scene', 'First.'), ('Scene', 'Second.'), ('???', 'Third.'))
        assert told.returncode == 0, told.stderr
        index = yaml.safe_load((tmp_path / 'index.codex.yaml').read_text())
        texts = [(tmp_path / child['file']).read_text() for child in index['children']]
        assert [text.split('---\n\n')[1] for text in texts] == ['First.\n', 'Second.\n', 'Third.\n']

    def test_titles_that_are_one_name_on_a_mac_or_no_name_at_all(self, tmp_path):
        titles = ['Straße', 'Strasse', 'Caf\u00e9', 'Cafe\u0301', 'Day 1/2', '../out', '\U0001f30a' * 90]
        told = self.write(tmp_path / 'book', *[(title, f'Text {n}.') for n, title in enumerate(titles)])
        assert told.returncode == 0, told.stderr
        found = ''.join(path.read_text() for path in (tmp_path / 'book').glob('*.md'))
        assert all(f'Text {n}.' in found for n in range(len(titles)))
        assert [path.name for path in tmp_path.iterdir()] == ['book']

    def test_if_one_file_has_to_stay_nothing_is_written(self, tmp_path):
        (tmp_path / 'two.md').write_text('---\nid: two  # mine\n---\nMine.\n')
        before = everything(tmp_path)
        assert self.write(tmp_path, ('One', 'New.'), ('Two', 'New.')).returncode == 1
        assert everything(tmp_path) == before

    def test_markdown_keeps_ids_fields_and_headings(self, tmp_path):
        (tmp_path / 'in').mkdir()
        (tmp_path / 'in' / 'one.md').write_text(
            '---\nid: mine\nname: One\ntitle: Uno\ntype: Scene Card\ntags: 1984\npublished: False\n'
            'status: draft\nplaces: {a: 1}\n---\n\n# Another heading\n\nWords.\n')
        told = run('patterns/markdown_folder.py', tmp_path / 'in', tmp_path / 'out')
        assert told.returncode == 0, told.stdout
        _, fields, text = (tmp_path / 'out' / 'one.md').read_text().split('---\n')
        assert 'published: False\n' in fields
        fields = yaml.safe_load(fields)
        assert (fields['name'], fields['title'], fields['type'], fields['tags']) == ('One', 'Uno', 'Scene Card', 1984)
        assert (fields['id'], fields['status'], fields['places']) == ('mine', 'draft', {'a': 1})
        assert '# Another heading' in text
        told = run('patterns/markdown_folder.py', tmp_path / 'in', tmp_path / 'out')
        assert '"copies"' not in told.stdout  # nothing was different

    def test_a_markdown_file_that_cannot_be_read_is_named(self, tmp_path):
        (tmp_path / 'in').mkdir()
        (tmp_path / 'in' / 'one.md').write_text('---\nid: a\nname: The End: Two\n---\nWords.\n')
        told = run('patterns/markdown_folder.py', tmp_path / 'in', tmp_path / 'out')
        assert told.returncode == 1 and 'one.md' in told.stdout
        assert not (tmp_path / 'out').exists()

    def words(self, folder, script, name, text):
        """Import a file, and return the names and all words, in the order of the index."""
        (folder / name).write_text(text)
        told = run(f'patterns/{script}.py', folder / name, folder / 'out')
        assert told.returncode == 0, told.stdout
        index = yaml.safe_load((folder / 'out' / 'index.codex.yaml').read_text())
        return [(child['name'], (folder / 'out' / child['file']).read_text().split('---\n\n', 1)[1].split())
                for child in index['children']]

    def test_no_line_of_a_text_gets_lost(self, tmp_path):
        assert self.words(tmp_path, 'plaintext_converter', 'n.txt', (
            'The Title\n\nChapter 1\nChapter 2\n\nPart 1\n\nChapter 1: Dawn\n\nOne.\n\n1945\n\n'
            'Chapter 2\n\nTwo.\n\nEpilogue\n\nEnd.\n')) == [
                ('(preamble)', ['The', 'Title', 'Chapter', '1']), ('Chapter 2', ['Part', '1']),
                ('Chapter 1: Dawn', ['One.', '1945']), ('Chapter 2', ['Two.', 'Epilogue', 'End.'])]

    def test_a_heading_in_word_begins_a_chapter(self, tmp_path):
        docx = pytest.importorskip('docx')
        book = docx.Document()
        for text in ('Title line', '# Chapter 1', 'Word text.', '# Interlude', 'Between.', '# Part', '# Last', 'End.'):
            book.add_heading(text[2:], 1) if text[0] == '#' else book.add_paragraph(text)
        book.save(tmp_path / 'n.docx')
        told = run('patterns/docx_converter.py', tmp_path / 'n.docx', tmp_path / 'out')
        assert told.returncode == 0, told.stdout
        index = yaml.safe_load((tmp_path / 'out' / 'index.codex.yaml').read_text())
        assert [child['name'] for child in index['children']] == ['(preamble)', 'Chapter 1', 'Interlude', 'Last']
        assert '# Part' in (tmp_path / 'out' / 'interlude.md').read_text()

    def test_an_empty_line_in_word_divides_nothing(self, tmp_path):
        docx = pytest.importorskip('docx')
        book = docx.Document()
        for text in ('One.', '', 'Two.'):
            book.add_paragraph(text)
        book.add_table(1, 1).cell(0, 0).text = 'cell'
        for text in ('Three.', '', '', 'Four.', 'Five.'):
            book.add_paragraph(text)
        book.save(tmp_path / 'n.docx')
        run('patterns/docx_converter.py', tmp_path / 'n.docx', tmp_path / 'out')
        index = yaml.safe_load((tmp_path / 'out' / 'index.codex.yaml').read_text())
        assert len(index['children']) == 2
        first = (tmp_path / 'out' / index['children'][0]['file']).read_text()
        assert 'Two.\n\n| cell |\n| --- |\n\nThree.' in first

    def test_word_keeps_notes_links_and_boxes(self, tmp_path):
        docx = pytest.importorskip('docx')
        from docx.oxml import parse_xml
        from docx.opc.constants import RELATIONSHIP_TYPE
        from docx.opc.packuri import PackURI
        from docx.opc.part import Part
        w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        def run_of(text): return f'<w:r><w:t xml:space="preserve">{text}</w:t></w:r>'
        book = docx.Document()
        book.add_heading('One', 1)
        for inside in (
                f'{run_of("See ")}<w:hyperlink>{run_of("link")}</w:hyperlink>{run_of(" more")}<w:r><w:footnoteReference w:id="1"/></w:r>',
                f'<w:sdt><w:sdtPr/><w:sdtContent>{run_of("form")}</w:sdtContent></w:sdt>',
                f'<w:smartTag>{run_of("smart")}</w:smartTag><w:fldSimple>{run_of("field")}</w:fldSimple>',
                f'<w:moveTo>{run_of("moved")}</w:moveTo><w:moveFrom>{run_of("away")}</w:moveFrom><w:del>{run_of("gone")}</w:del>',
                f'<w:r><w:pict><w:txbxContent><w:p>{run_of("boxed")}</w:p></w:txbxContent></w:pict></w:r>'):
            book.element.body.insert(-1, parse_xml(f'<w:p {w}>{inside}</w:p>'))
        book.add_heading('Two', 1)
        book.add_paragraph('Last.')
        notes = f'<w:footnotes {w}><w:footnote w:id="1"><w:p>{run_of("a note")}</w:p></w:footnote></w:footnotes>'
        kind = 'application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml'
        book.part.relate_to(Part(PackURI('/word/footnotes.xml'), kind, notes.encode(), book.part.package),
                            RELATIONSHIP_TYPE.FOOTNOTES)
        book.save(tmp_path / 'n.docx')
        told = run('patterns/docx_converter.py', tmp_path / 'n.docx', tmp_path / 'out')
        assert 'warning' not in told.stdout and 'error' not in told.stdout, told.stdout
        text = (tmp_path / 'out' / 'one.md').read_text()
        for words in ('See link more[^1]', 'form', 'smartfield', 'moved', 'boxed', '[^1]: a note'):
            assert words in text
        assert 'away' not in text and 'gone' not in text
        assert 'See link more[^1]\n\nform\n\n' in text

    def test_lists_of_old_editors_and_the_end_of_a_page(self, tmp_path):
        pytest.importorskip('bs4')
        assert self.words(tmp_path, 'html_converter', 'n.html', (
            '<body><h1>One</h1><ul>loose<li>a</li><ul><li>b</li></ul><p>c</p></ul>'
            '<h1>Epilogue</h1><p>e</p><h1>Two</h1><p>t</p></body><p>after</p>')) == [
                ('One', ['-', 'loose', '-', 'a', '-', 'b', '-', 'c']), ('Epilogue', ['e']), ('Two', ['t', 'after'])]

    def test_what_a_web_page_cannot_give_is_named(self, tmp_path):
        pytest.importorskip('bs4')
        (tmp_path / 'n.html').write_text('<h1>One</h1><table><caption>The caption</caption><tr><td>x</td></tr></table>')
        told = run('patterns/html_converter.py', tmp_path / 'n.html', tmp_path / 'out')
        assert 'Not imported: The caption' in told.stdout

    @pytest.mark.parametrize('code', ['cp1252', 'utf-16', 'utf-8-sig'])
    def test_a_text_of_an_old_program_is_read(self, tmp_path, code):
        (tmp_path / 'n.txt').write_bytes('Chapter 1\r\n\r\nIt\u2019s \u201chere\u201d \u2014 caf\u00e9.'.encode(code))
        run('patterns/plaintext_converter.py', tmp_path / 'n.txt', tmp_path / 'out')
        assert 'It\u2019s \u201chere\u201d \u2014 caf\u00e9.' in (tmp_path / 'out' / 'chapter-1.md').read_text()

    def test_scrivener_names_what_stays_out(self, tmp_path):
        data = tmp_path / 'n.scriv' / 'Files' / 'Data'
        for name in ('A', 'B'):
            (data / name).mkdir(parents=True)
            (data / name / 'content.txt').write_text(f'Text {name}.')
        (tmp_path / 'n.scriv' / 'n.scrivx').write_text(
            '<P><Binder><BinderItem Type="DraftFolder"><Title>Draft</Title><Children>'
            '<BinderItem UUID="A" Type="Text"><Title>Epilogue</Title><MetaData><LabelID>2</LabelID><StatusID>-1</StatusID>'
            '<Synopsis>Short.</Synopsis></MetaData></BinderItem>'
            '<BinderItem UUID="B" Type="Text"><Title>Scene</Title></BinderItem>'
            '<BinderItem UUID="C" Type="Text"><Title>Empty</Title></BinderItem></Children></BinderItem>'
            '<BinderItem Type="ResearchFolder"><Title>Research</Title><Children>'
            '<BinderItem UUID="B" Type="Text"><Title>Old</Title></BinderItem></Children></BinderItem>'
            '<BinderItem Type="Folder"><Title>Book 2</Title><Children>'
            '<BinderItem UUID="A" Type="Text"><Title>Later</Title></BinderItem></Children></BinderItem></Binder>'
            '<LabelSettings><Labels><Label ID="2">Mara</Label></Labels></LabelSettings></P>')
        told = run('patterns/scrivener_converter.py', tmp_path / 'n.scriv', tmp_path / 'out')
        assert 'Not imported: ' in told.stdout, told.stdout
        assert 'the folder Research (1 texts)' in told.stdout and 'documents without text (1)' in told.stdout
        index = yaml.safe_load((tmp_path / 'out' / 'index.codex.yaml').read_text())
        assert [child['name'] for child in index['children']] == ['Epilogue', 'Scene', 'Book 2', 'Later']
        fields = yaml.safe_load((tmp_path / 'out' / 'epilogue.md').read_text().split('---\n')[1])
        assert (fields['label'], fields['summary'], 'status' in fields) == ('Mara', 'Short.', False)

    def test_scrivener_keeps_paragraphs_apart(self, tmp_path):
        pytest.importorskip('striprtf')
        data = tmp_path / 'n.scriv' / 'Files' / 'Data' / 'A'
        data.mkdir(parents=True)
        (data / 'content.rtf').write_text(
            '{\\rtf1\\ansi <$Scr_Ps::0>One.<!$Scr_Ps::0>\\\nTwo \\i soft\\i0  words.\\\n\\\nThree.}')
        (tmp_path / 'n.scriv' / 'n.scrivx').write_text(
            '<P><Binder><BinderItem UUID="A" Type="Text"><Title>Scene</Title></BinderItem></Binder></P>')
        told = run('patterns/scrivener_converter.py', tmp_path / 'n.scriv', tmp_path / 'out')
        assert 'bold or italic words in 1 texts' in told.stdout, told.stdout
        text = (tmp_path / 'out' / 'scene.md').read_text()
        assert 'One.\n\nTwo soft words.\n\n\n\nThree.' in text

    def test_a_folder_comes_in_the_order_of_its_numbers(self, tmp_path):
        (tmp_path / 'in').mkdir()
        for name in ('ch10.md', 'ch2.markdown', 'ch1.md', 'old.docx'):
            (tmp_path / 'in' / name).write_text(f'Text of {name}.\n')
        told = run('patterns/markdown_folder.py', tmp_path / 'in', tmp_path / 'out')
        assert 'Not imported: old.docx' in told.stdout
        index = yaml.safe_load((tmp_path / 'out' / 'index.codex.yaml').read_text())
        assert [child['name'] for child in index['children']] == ['ch1', 'ch2', 'ch10']

    def test_a_text_of_one_line_stays(self, tmp_path):
        assert self.words(tmp_path, 'plaintext_converter', 'n.txt', 'Only this.') == [
            ('(preamble)', ['Only', 'this.'])]

    def test_no_part_of_a_page_gets_lost(self, tmp_path):
        pytest.importorskip('bs4')
        assert self.words(tmp_path, 'html_converter', 'n.html', (
            '<body><p>Front</p><header><h1>Chapter 1</h1></header><section><p class="chapter-ad">A</p></section>'
            '<h1>Interlude</h1><p>I</p><h1>Chapter 2</h1><p>B</p><footer>End</footer></body>')) == [
                ('(preamble)', ['Front']), ('Chapter 1', ['A']), ('Interlude', ['I']), ('Chapter 2', ['B', 'End'])]

    def test_only_page_numbers_leave_a_pdf(self):
        sys.path.insert(0, str(PLUGIN / 'patterns'))
        from pdf_converter import without_page_edges
        pages = [(n, [f'Text {n}', '1945', 'more', str(n + 4)]) for n in range(1, 4)] + [(4, ['7', 'Seven'])]
        assert without_page_edges(pages, '', '') == [
            f'Text {n}\n1945\nmore' for n in range(1, 4)] + ['7\nSeven']

    def test_a_picture_is_never_written_over(self, tmp_path):
        sys.path.insert(0, str(PLUGIN / 'scripts'))
        from keep_copy import add_file
        names = [add_file(tmp_path / 'image_1.png', content).name for content in (b'a', b'b', b'a', b'b')]
        assert names == ['image_1.png', 'image_1-2.png', 'image_1.png', 'image_1-2.png']

    def test_a_second_import_keeps_what_was_there(self, tmp_path):
        self.write(tmp_path, ('Scene', 'First.'))
        mine = (tmp_path / 'scene.md').read_text() + 'My own words.\n'
        (tmp_path / 'scene.md').write_text(mine)
        told = self.write(tmp_path, ('Scene', 'New.'))
        assert copies(tmp_path)['scene.md.backup'] == mine
        assert 'copies' in json.loads(told.stdout)

    def test_an_index_with_remarks_stops_the_import(self, tmp_path):
        (tmp_path / 'index.codex.yaml').write_text('# mine\nname: x\n')
        before = everything(tmp_path)
        assert self.write(tmp_path, ('Scene', 'First.')).returncode == 1
        assert everything(tmp_path) == before


def test_no_page_tells_claude_to_repair_by_itself():
    for page in (PLUGIN / 'commands').glob('*.md'):
        text = page.read_text()
        assert '--re-id' not in text and '--delete-original' not in text, page.name
        assert 'ALWAYS RUN' not in text, page.name
