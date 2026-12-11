"""Exercise the installed Hermes admission store in an isolated temporary profile."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sys
import tempfile


def verify(home):
    from persistence.core.errors import AuthorityRefusal
    from persistence_assembly import open_persistence, profile_scope
    from tests.fixtures.storage_seed import seed_session, settle_claim

    with closing(open_persistence(profile_scope(home=home))) as db:
        epoch = db.runtime.begin_epoch(instance_id='synthetic')
        seed_session(db, 'fixture-session', 'acp')
        params = dict(epoch=epoch, principal_id='fixture-principal', session_id='fixture-session',
                      request_id='fixture-submit', payload={'text': 'synthetic prompt'})
        original, created = db.admissions.admit(**params)
        assert created
        for status in ('queued', 'started', 'terminal'):
            if status == 'started':
                claimed = db.admissions.claim(epoch=epoch, session_id=params['session_id'])
            if status == 'terminal':
                settle_claim(db, claimed)
            found, created = db.admissions.admit(**params)
            assert not created and found.admission_id == original.admission_id and found.status == status
            print(status, 'same admission')
        assert found.outcome == 'completed'
        try:
            db.admissions.admit(**dict(params, payload={'text': 'changed'}))
        except AuthorityRefusal as exc:
            assert exc.reason == 'admission_conflict'
        else:
            raise AssertionError('payload change accepted')
        assert db.admissions.claim(epoch=epoch, session_id=params['session_id']) is None
        print('PASS: one execution, changed payload refused')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hermes-source', type=Path, required=True)
    source = parser.parse_args().hermes_source.resolve()
    if not __debug__ or not (source / 'tests/fixtures/storage_seed.py').is_file():
        parser.error('Hermes sources, storage fixtures and enabled assertions are required')
    sys.path.insert(0, str(source))
    with tempfile.TemporaryDirectory() as directory:
        os.environ.update(HERMES_HOME=directory, HERMES_DISABLE_LAZY_INSTALLS='1',
                          GROUP_DATA_DIR=directory, GROUP_DB=str(Path(directory) / 'group.db'))
        verify(Path(directory))
