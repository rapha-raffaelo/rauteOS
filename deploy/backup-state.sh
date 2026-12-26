#!/bin/sh
# Nightly complete recovery bundle; only verified bundles enter retention.
set -eu
umask 077
ROOT=${RAUTEOS_ROOT:-/srv/rauteos}
DEST="$ROOT/backups/complete"
mkdir -p "$DEST"
chmod 700 "$DEST"
exec 9>"$DEST/.lock"
flock -w 300 9
STAMP=$(date -u +%Y%m%dT%H%M%S%NZ)
REVISION=$(git -C "$ROOT/repo" rev-parse HEAD)
python3 "$ROOT/repo/newspulse/src/newspulse/state_backup.py" create \
  --data-dir "$ROOT/data" --output "$DEST/state-$STAMP.tar.gz" --revision "$REVISION"
# Retention touches only this job's completed bundles, never legacy snapshots.
find "$DEST" -maxdepth 1 -name 'state-*.tar.gz' -type f -mtime +30 -delete
