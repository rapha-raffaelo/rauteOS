#!/bin/sh
# Safe to repeat. A failing backup remains visible in syslog and a private log.
set -eu
install -d -m 700 /srv/rauteos/backups
install -d -m 700 /srv/rauteos/backups/complete
if [ ! -e /var/log/rauteos-backup.log ]; then install -m 600 /dev/null /var/log/rauteos-backup.log; fi
chmod 600 /var/log/rauteos-backup.log
cat > /etc/cron.d/rauteos-backup <<'EOF'
SHELL=/bin/sh
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
30 3 * * * root sh /srv/rauteos/repo/deploy/backup-state.sh >> /var/log/rauteos-backup.log 2>&1 || logger -t rauteos-backup 'FAILED: inspect /var/log/rauteos-backup.log'
EOF
chmod 644 /etc/cron.d/rauteos-backup
