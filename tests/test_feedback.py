"""The feedback reader, against a stand-in connection. No database is opened."""
import datetime
import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / 'plugins/chapterwise/scripts/feedback.py'
ROW_ID = '0a1b2c3d-0000-4000-8000-000000000001'
DESCRIPTION = 'The page did not open.\n\nDetails from the app\nVersion: 0.2.0'


class Cursor:
    def __init__(self, log):
        self.log = log

    def execute(self, sql, params=()):
        self.sql = ' '.join(sql.split())
        self.log.append((self.sql, params))

    def row(self):
        now = datetime.datetime(2026, 12, 23)
        every = {'id': ROW_ID, 'user_id': 'u', 'category': 'bug', 'product_area': 'notes', 'title': 'T', 'description': DESCRIPTION,
                'status': 'new', 'priority': None, 'created_at': now, 'updated_at': now, 'user_email': 'w@example.com'}
        return every if 'f.*' in self.sql else {k: v for k, v in every.items() if k not in ('user_id', 'updated_at')}

    def fetchall(self):
        return [(ROW_ID,)] if 'id::text LIKE' in self.sql else [self.row()]

    def fetchone(self):
        return (ROW_ID,) if self.sql.startswith('UPDATE') else self.row()

    def close(self):
        pass


@pytest.fixture
def run(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location('feedback_cli', SCRIPT)
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    log = []

    class Connection:
        def cursor(self, **_):
            return Cursor(log)

        def commit(self):
            log.append(('commit', ()))

        def rollback(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(cli, 'get_connection', Connection)

    def call(*argv):
        log.clear()
        monkeypatch.setattr(sys, 'argv', ['feedback.py', *argv])
        cli.main()
        return json.loads(capsys.readouterr().out), log
    return call


def test_list_accepts_notes(run):
    shown, log = run('list', '--area=notes')
    assert shown['items'][0]['product_area'] == 'notes' and 'notes' in log[0][1]


def test_unknown_area_is_refused(run):
    with pytest.raises(SystemExit):
        run('list', '--area=nowhere')


def test_show_opens_the_whole_description(run):
    shown, _ = run('show', ROW_ID[:8])
    assert DESCRIPTION in json.dumps(shown, ensure_ascii=False).replace('\\n', '\n')


@pytest.mark.parametrize('argv,status', [(('update', ROW_ID[:8], '--status=triaged', '--priority=high'), 'triaged'),
                                         (('resolve', ROW_ID[:8], '--commit=abc1234', '--note=done'), 'resolved')])
def test_update_and_resolve_commit_once(run, argv, status):
    shown, log = run(*argv)
    assert shown['ok'] and log.count(('commit', ())) == 1
    assert any(sql.startswith('UPDATE feedback') and status in params for sql, params in log)
