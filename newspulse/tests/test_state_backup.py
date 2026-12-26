import io
import sqlite3
import tarfile

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from newspulse.state_backup import create_backup, restore_backup, verify_backup, FILES


@pytest.fixture
def state(tmp_path):
    root = tmp_path / 'data'
    root.mkdir()
    with sqlite3.connect(root / 'newspulse.db') as db:
        db.execute('CREATE TABLE tasks (title TEXT)')
        db.execute("INSERT INTO tasks VALUES ('Synthetic recovery task')")
    with sqlite3.connect(root / 'drive-guides.db') as db:
        db.execute('CREATE TABLE state (id INTEGER, version TEXT)')
        db.execute('CREATE TABLE snapshots (version TEXT, payload TEXT)')
        db.execute("INSERT INTO state VALUES (1, 'v1')")
        db.execute("INSERT INTO snapshots VALUES ('v1', '{}')")
    key = ec.generate_private_key(ec.SECP256R1())
    (root / 'webpush-vapid.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return root


def test_round_trip_includes_wal_guides_and_same_push_identity(state, tmp_path):
    # Keep a live WAL connection: copying just the main DB would lose this row.
    writer = sqlite3.connect(state / 'newspulse.db')
    writer.execute('PRAGMA journal_mode=WAL')
    writer.execute("INSERT INTO tasks VALUES ('Committed in WAL')")
    writer.commit()
    archive = tmp_path / 'backups' / 'state.tar.gz'
    create_backup(state, archive, revision='test-revision')
    restored = tmp_path / 'restored'
    report = restore_backup(archive, restored)
    writer.close()
    assert report['revision'] == 'test-revision'
    with sqlite3.connect(restored / 'newspulse.db') as db:
        assert db.execute('SELECT count(*) FROM tasks').fetchone()[0] == 2
    assert (restored / 'webpush-vapid.pem').read_bytes() == (state / 'webpush-vapid.pem').read_bytes()
    for name in (*FILES, 'manifest.json'):
        assert (restored / name).stat().st_mode & 0o777 == 0o600
    assert restored.stat().st_mode & 0o777 == 0o700
    assert archive.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize('missing', FILES)
def test_missing_component_never_produces_a_partial_backup(state, tmp_path, missing):
    (state / missing).unlink()
    archive = tmp_path / 'state.tar.gz'
    with pytest.raises(ValueError):
        create_backup(state, archive)
    assert not archive.exists()


def test_does_not_replace_existing_backup_or_restore_target(state, tmp_path):
    archive = tmp_path / 'state.tar.gz'
    create_backup(state, archive)
    original = archive.read_bytes()
    with pytest.raises(FileExistsError):
        create_backup(state, archive)
    with pytest.raises(FileExistsError):
        restore_backup(archive, state)
    assert archive.read_bytes() == original


def test_corruption_and_path_traversal_are_rejected(state, tmp_path):
    archive = tmp_path / 'state.tar.gz'
    create_backup(state, archive)
    for bad_name in ['../escaped', 'webpush-vapid.pem']:
        changed = tmp_path / ('traversal.tar.gz' if '/' in bad_name else 'corrupted.tar.gz')
        with tarfile.open(archive, 'r:gz') as old, tarfile.open(changed, 'w:gz') as new:
            for entry in old.getmembers():
                content = old.extractfile(entry).read()
                if entry.name == 'webpush-vapid.pem':
                    entry.name = bad_name
                    content = b'changed'
                    entry.size = len(content)
                new.addfile(entry, io.BytesIO(content))
        with pytest.raises(ValueError):
            restore_backup(changed, tmp_path / 'rejected')
        assert not (tmp_path / 'rejected').exists()
        assert not (tmp_path / 'escaped').exists()


def test_missing_current_guide_snapshot_is_not_a_valid_backup(state, tmp_path):
    with sqlite3.connect(state / 'drive-guides.db') as db:
        db.execute('DELETE FROM snapshots')
    with pytest.raises(ValueError, match='current snapshot'):
        create_backup(state, tmp_path / 'invalid.tar.gz')
