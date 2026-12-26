"""Complete local recovery bundles. No app startup, credentials or network calls.

SQLite backup API includes committed WAL data. Guide versions are immutable:
copy the main DB first, then the guide history that includes its references.
Only restore into a NEW directory; never replace the running application's data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tarfile
import tempfile
from datetime import datetime, timezone

FILES = ("newspulse.db", "drive-guides.db", "webpush-vapid.pem")
MAX_FILE_SIZE = 4 * 1024**3


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def check_database(path):
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError(f"Database integrity failed: {path.name}")


def private_file(path):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)


def validate_directory(folder, manifest):
    if manifest.get("format") != 1 or set(manifest.get("files", {})) != set(FILES):
        raise ValueError("Incomplete or unsupported recovery manifest")
    for name in FILES:
        path = folder / name
        expected = manifest["files"][name]
        if path.stat().st_size != expected["bytes"] or digest(path) != expected["sha256"]:
            raise ValueError(f"Recovery checksum mismatch: {name}")
        if name.endswith(".db"):
            check_database(path)
    key = (folder / "webpush-vapid.pem").read_bytes()
    if b"-----BEGIN PRIVATE KEY-----" not in key or b"-----END PRIVATE KEY-----" not in key:
        raise ValueError("Missing VAPID private key")
    # The guide cache must contain the snapshot selected by its status row.
    with sqlite3.connect((folder / "drive-guides.db").as_uri() + "?mode=ro", uri=True) as db:
        current = db.execute("SELECT version FROM state WHERE id=1").fetchone()
        if not current or not current[0] or not db.execute("SELECT 1 FROM snapshots WHERE version=?", current).fetchone():
            raise ValueError("Guide cache has no complete current snapshot")


def _unpack(archive, directory):
    with tarfile.open(archive, "r:gz") as bundle:
        members = bundle.getmembers()
        names = [entry.name for entry in members]
        if len(names) != 4 or set(names) != {*FILES, "manifest.json"}:
            raise ValueError("Unexpected or duplicate archive entries")
        for entry in members:
            if not entry.isfile() or not 0 < entry.size <= MAX_FILE_SIZE:
                raise ValueError("Unsafe archive entry")
            if entry.name == "manifest.json" and entry.size > 64 * 1024:
                raise ValueError("Oversized manifest")
            # Never use extractall: reject paths, symlinks, links and devices.
            target = directory / entry.name
            private_file(target)
            with bundle.extractfile(entry) as source, target.open("wb") as out:
                shutil.copyfileobj(source, out)
    manifest = json.loads((directory / "manifest.json").read_text())
    validate_directory(directory, manifest)
    return manifest


def verify_backup(archive):
    with tempfile.TemporaryDirectory(prefix="rauteos-verify-") as temporary:
        return _unpack(Path(archive), Path(temporary).resolve())


def create_backup(data_dir, output, *, revision="unknown"):
    data_dir, output = Path(data_dir).resolve(), Path(output).resolve()
    for name in FILES:
        source = data_dir / name
        if source.is_symlink() or not source.is_file():
            raise ValueError(f"Required recovery file missing or symlinked: {name}")
    output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    started = datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory(prefix=".rauteos-backup-", dir=output.parent) as tmp:
        stage = Path(tmp).resolve()
        for name in FILES:
            target = stage / name
            private_file(target)
            if name.endswith(".db"):
                with sqlite3.connect((data_dir / name).as_uri() + "?mode=ro", uri=True, timeout=60) as source:
                    with sqlite3.connect(target) as copy:
                        source.backup(copy, pages=512, sleep=0.1)
                check_database(target)
            else:
                shutil.copyfile(data_dir / name, target)
        manifest = {"format": 1, "started_at": started,
                    "completed_at": datetime.now(timezone.utc).isoformat(), "revision": revision,
                    "files": {name: {"bytes": (stage / name).stat().st_size, "sha256": digest(stage / name)} for name in FILES}}
        private_file(stage / "manifest.json")
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        validate_directory(stage, manifest)
        packed = stage / "bundle.tar.gz"
        private_file(packed)
        with tarfile.open(packed, "w:gz") as bundle:
            for name in (*FILES, "manifest.json"):
                bundle.add(stage / name, arcname=name, recursive=False)
        verify_backup(packed)
        # Atomic, no clobber even if two creators use the same output name.
        os.link(packed, output)
    return manifest


def restore_backup(archive, destination):
    destination = Path(destination).resolve()
    if destination.exists():
        raise FileExistsError("Restore destination must not exist")
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".rauteos-restore-", dir=destination.parent) as tmp:
        stage = Path(tmp).resolve()
        manifest = _unpack(Path(archive), stage)
        # Reserve the destination only after verification, then move known files.
        destination.mkdir(mode=0o700)
        try:
            for name in (*FILES, "manifest.json"):
                os.replace(stage / name, destination / name)
        except BaseException:
            shutil.rmtree(destination)
            raise
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    create = sub.add_parser("create")
    create.add_argument("--data-dir", required=True)
    create.add_argument("--output", required=True)
    create.add_argument("--revision", default="unknown")
    verify = sub.add_parser("verify")
    verify.add_argument("--archive", required=True)
    restore = sub.add_parser("restore")
    restore.add_argument("--archive", required=True)
    restore.add_argument("--destination", required=True)
    args = parser.parse_args()
    os.umask(0o077)
    if args.action == "create":
        manifest = create_backup(args.data_dir, args.output, revision=args.revision)
    elif args.action == "verify":
        manifest = verify_backup(args.archive)
    else:
        manifest = restore_backup(args.archive, args.destination)
    print(json.dumps({"result": "verified", "action": args.action,
                      "revision": manifest["revision"], "files": list(manifest["files"])}))


if __name__ == "__main__":
    main()
