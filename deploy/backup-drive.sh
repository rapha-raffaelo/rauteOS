#!/bin/sh
# Nightly off-site copy of the RauteOS database to Google Drive, encrypted.
#   Run by /etc/cron.d/rauteos-drive-backup (installed by setup-drive-backup.sh).
#
# Complete recovery bundle: main database, guide history and push identity.
# Login credentials and server configuration are recovered separately.
#
# The `rauteos-backup` remote is an rclone crypt over the Drive folder
# RauteOS-Backups: file contents and names are encrypted before they leave the
# machine, so the Drive holds nothing readable without the key.
set -eu
umask 077

SCRIPT=/srv/rauteos/repo/newspulse/src/newspulse/state_backup.py
WORK=/srv/rauteos/backups/drive
REMOTE=rauteos-backup:
DAYS_KEPT=30
STAMP=$(date +%Y-%m-%d)

mkdir -p "$WORK"
chmod 700 "$WORK"
SNAP="$WORK/state-$STAMP-$(date -u +%H%M%S).tar.gz"
trap 'rm -f "$SNAP"' EXIT
python3 "$SCRIPT" create --data-dir /srv/rauteos/data --output "$SNAP"   --revision "$(git -C /srv/rauteos/repo rev-parse HEAD)"

rclone copyto "$SNAP" "${REMOTE}daily/state-$STAMP.tar.gz"
# The first of each month is also kept for good.
[ "$(date +%d)" = "01" ] && rclone copyto "$SNAP" "${REMOTE}monthly/state-$STAMP.tar.gz"
rclone delete --min-age "${DAYS_KEPT}d" "${REMOTE}daily"

rm -f "$SNAP"
echo "$(date -Is) uploaded state-$STAMP.tar.gz"
