"""Create a consistent SQLite snapshot before deployment migrations."""
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

source = Path(os.environ.get("NEWSPULSE_DATABASE_PATH", "/data/newspulse.db"))
if not source.is_file():
    raise SystemExit(f"Database not found: {source}")
backup_dir = source.parent / "backups"
backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
target = backup_dir / f"pre-deploy-{stamp}.sqlite"
fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
os.close(fd)
with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as src:
    with sqlite3.connect(target) as dst:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise SystemExit("Pre-deploy database backup failed integrity check")
print(f"Verified pre-deploy database backup: {target}")
