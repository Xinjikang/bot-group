"""Run the engine against the installed Hermes stored reader in a temporary profile."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch


def verify(root):
    from gateway.session_stored_reads import (
        TRANSCRIPT_FIELDS, _decode_cursor, _transcript_params, read_transcript,
    )
    from gateway.session_controls import _refusal_data
    from persistence.core.errors import AuthorityRefusal
    from persistence_assembly import open_persistence, profile_scope
    from tests.fixtures.storage_seed import seed_messages, seed_session
    from engine import remote_reasoning as reader

    assert TRANSCRIPT_FIELDS == {'session_id', 'profile', 'subagent_id', 'cursor', 'limit', 'order', 'inline_images'}
    session = 'synthetic'
    params = dict(session_id=session, profile='fixture', subagent_id=None, cursor=None,
                  limit=500, order='oldest', inline_images=False)
    assert _transcript_params(params) == (500, 'oldest', False, None, None)

    def refused(fn, field):
        try:
            fn()
        except AuthorityRefusal as exc:
            data = _refusal_data(exc)
            assert data['reason'] == 'invalid_params' and data.get('field') == field, data
        else:
            raise AssertionError('request should have been refused')

    for bad in [dict(after_id=1), dict(session_key='x'), dict(limit=True), dict(limit=0),
                dict(limit=501), dict(order='Latest'), dict(inline_images=1)]:
        refused(lambda: _transcript_params(params | bad), None)

    with closing(open_persistence(profile_scope(home=root))) as db:
        seed_session(db, session, 'cli')
        seed_messages(db, session, *[dict(role='assistant', content='text', reasoning='r' * 256)
                                     for _ in range(333)])

        class Client:
            def rpc(self, method, *, timeout, **kw):
                assert method == 'session.transcript' and kw.keys() <= TRANSCRIPT_FIELDS
                limit, order, inline, child, cursor = _transcript_params(kw)
                binding = (session, child, order)
                held = _decode_cursor(cursor, binding) if cursor is not None else None
                result = read_transcript(db, session, db.lineage.resume_lineage_ids(session), binding, held,
                                         limit, profile_home=root, inline_images=inline)
                self.sizes.append(len(json.dumps(result).encode()))
                return dict(session_id=session, **result)

        client = Client()
        def read(previous, name, direction='oldest'):
            client.sizes = []
            stats = dict(pages=0, rows=0, truncated=0, resets=0, rebuild=False)
            with patch.object(reader.config, 'remote_export_timeout', return_value=20):
                snap = reader._transcript(client, session, direction, 0, previous, stats)
            print(name, dict(stats, json_result_bytes=sum(client.sizes)), file=sys.stderr)
            return snap

        initial = read(reader.Snapshot(), 'initial')
        assert len(initial.rows) == 333 and len(client.sizes) == 2
        for binding in [(session, None, 'latest'), ('other', None, 'oldest'), (session, 'child', 'oldest')]:
            refused(lambda: _decode_cursor(initial.cursor, binding), 'cursor')
        seed_messages(db, session,
                      dict(role='assistant', content='', reasoning='new', tool_calls=[
                          dict(id='send', type='function', function=dict(name='group_send', arguments='{"text":"test"}'))]),
                      dict(role='tool', tool_name='group_send', tool_call_id='send', content='{"message_id":42}'))
        delta = read(initial, 'incremental')
        assert len(delta.rows) == 335 and delta.rows[-2]['reasoning'] == 'new'
        assert delta.rows[-1]['tool_name'] == 'group_send' and 'test' in delta.rows[-1]['tool_calls'][0]['args_preview']
        empty = read(delta, 'empty')
        assert len(client.sizes) == 1 and empty.cursor == delta.cursor and empty.rows == delta.rows
        latest = read(reader.Snapshot(), 'latest', 'latest')
        assert latest.rows == delta.rows and latest.cursor is None
        print('PASS', file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hermes-source', type=Path, required=True)
    args = parser.parse_args()
    if not (args.hermes_source / 'gateway/session_stored_reads.py').is_file():
        parser.error('Hermes source with session.transcript is required')
    if not __debug__:
        parser.error('Assertions must be enabled')
    sys.path[:0] = [str(args.hermes_source.resolve()), str(Path(__file__).resolve().parents[1])]
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        os.environ.update(HERMES_HOME=directory, HERMES_DISABLE_LAZY_INSTALLS='1',
                          GROUP_DATA_DIR=directory, GROUP_DB=str(root / 'group.db'))
        verify(root)


if __name__ == '__main__':
    main()
