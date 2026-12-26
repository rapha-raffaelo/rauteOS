"""Compatibility entry point inside a current RauteOS container."""
import os
from datetime import datetime, timezone
from pathlib import Path
from newspulse.state_backup import create_backup

source = Path(os.environ.get("NEWSPULSE_DATABASE_PATH", "/data/newspulse.db"))
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
target = source.parent / "backups" / f"pre-deploy-{stamp}.tar.gz"
create_backup(source.parent, target)
print(f"Verified complete pre-deploy backup: {target}")
