# Vollständige Sicherung und Wiederherstellung

Stand: 26. Dezember 2026.

## Inhalt und Grenzen

Ein vollständiges Recovery-Bundle enthält `newspulse.db`, `drive-guides.db`,
`webpush-vapid.pem` und ein Manifest mit Dateigrößen, SHA-256-Prüfsummen,
Zeitstempeln und dem Repository-Commit zum Sicherungszeitpunkt. Vor einem
Deployment ist dies der Ziel-Commit des Deployments, nicht zwingend die noch
laufende Anwendungsversion. Der Datenbank-Schemastand bleibt in der Datenbank
selbst erhalten.

Beide SQLite-Dateien werden über die SQLite-Backup-API gesichert. Dadurch sind
auch bestätigte Transaktionen im WAL enthalten. Die Hauptdatenbank wird zuerst,
die unveränderliche Guide-Historie danach kopiert. Es handelt sich um konsistente
Einzelsnapshots, nicht um eine gemeinsame Transaktion über beide Datenbanken.

Der Push-Schlüssel wird unverändert übernommen. Sein Verlust würde eine erneute
Anmeldung der Geräte erfordern. Die Bundles enthalten deshalb vertrauliche Daten
und einen privaten Schlüssel: Verzeichnisse haben Modus 0700, Dateien 0600.
Prüfsummen erkennen Beschädigungen; sie sind keine Authentifizierung eines von
Dritten manipulierten Archivs. Nur eigene, kontrollierte Sicherungen verwenden.

Nicht enthalten sind Server-Konfiguration `/srv/rauteos/.env`, Google-/KI-OAuth-
Anmeldungen und externe Backup-Zugangsdaten. Diese werden bei einem vollständigen
Serververlust aus der separaten Zugangsdatenverwaltung wiederhergestellt oder
neu verbunden. Die Guide-Texte und ihre Historie bleiben durch dieses Bundle
auch ohne sofortige Google-Anmeldung erhalten.

## Regelbetrieb

`deploy/install-backup-cron.sh` installiert den Job in `/etc/cron.d/rauteos-backup`.
Er läuft täglich um 03:30 Uhr in der Server-Zeitzone. `deploy/backup-state.sh`
legt vollständig geprüfte Bundles unter `/srv/rauteos/backups/complete/` ab und
bewahrt sie mindestens 30 Tage. Historische Sicherungen anderer Jobs werden
nicht gelöscht. Gleichzeitige Läufe warten bis zu fünf Minuten auf dieselbe
Sperre; ein nicht erlangter Lock führt zu einem Fehler, nicht zu einem falschen
Erfolgsstatus.

Der Deployment-Workflow erstellt vor dem Containerwechsel dieselbe vollständige
Sicherung. Fehler brechen das Deployment ab. Jeder neue Containerlauf installiert
den Cronjob erneut. Das private Protokoll liegt unter
`/var/log/rauteos-backup.log`; Fehler werden zusätzlich mit `logger` im Systemlog
markiert. Das ersetzt keine externe Alarmierung.

Die optionale Drive-Sicherung `deploy/backup-drive.sh` nutzt ebenfalls vollständige
Bundles und das bestehende Konzept eines verschlüsselten rclone-Ziels.
Am 26. Dezember war rclone auf dem Server nicht eingerichtet; eine automatische
externe Drive-Sicherung darf deshalb nicht als aktiv dargestellt werden.
Eine zusätzliche geprüfte Kopie auf dem Mac wird separat im privaten
Recovery-Verzeichnis aufbewahrt. Sie ist eine Momentaufnahme, keine laufende
externe Sicherung.

## Wiederherstellung üben

Das folgende Kommando benötigt Python 3.11 oder neuer und startet keine Anwendung,
keinen Scheduler, keine KI-Aufträge und keinen Versand:

```sh
python3 newspulse/src/newspulse/state_backup.py verify --archive /sicherer/pfad/state.tar.gz
python3 newspulse/src/newspulse/state_backup.py restore \
  --archive /sicherer/pfad/state.tar.gz --destination /neues/testverzeichnis
```

Das Ziel darf noch nicht existieren. Die Prüfung umfasst das vollständige Archiv,
die exakt erlaubten Dateinamen, Typen und Größen, alle Prüfsummen, beide
SQLite-Integritätsprüfungen und einen vorhandenen aktuellen Guide-Snapshot.
Pfade außerhalb des Ziels, Links, doppelte Einträge und zusätzliche Dateien werden
abgewiesen. Erst nach erfolgreicher Prüfung wird das neue Ziel angelegt.

Anschließend mit der passenden RauteOS-Version Modelle aus der wiederhergestellten
Datenbank lesen, den Guide-Status prüfen und den VAPID-Schlüssel mit der etablierten
Kryptografie-Bibliothek laden und vergleichen. Dabei keine Schlüssel ausgeben.
Keine Produktivkonfiguration auf die Testdaten zeigen lassen und keine Test-Pushs
an reale Geräte auslösen.

## Tatsächlicher Notfall

Zuerst ein neues, geprüftes Wiederherstellungsverzeichnis anlegen. Den Live-Dienst
vor einem Wechsel des Datenverzeichnisses kontrolliert stoppen; den bisherigen
Datenbestand separat erhalten. Die drei zusammengehörigen Dateien mit ihren
restriktiven Berechtigungen übernehmen. Alte WAL-/SHM-Dateien gehören nicht zur
wiederhergestellten Datenbank und dürfen nicht daneben weiterverwendet werden.

Die passende Anwendungsversion starten, Schemastand und nötige Migrationen prüfen,
Zugangsdaten wiederherstellen und zunächst mit deaktiviertem Scheduler prüfen.
Erst nach Prüfung von Datenbestand, Guides, Konten und Push-Identität den normalen
Betrieb wieder aufnehmen. Ein Rollback erhält den alten Datenbestand unverändert.

## Abnahme vom 26. Dezember 2026

Sieben automatisierte Tests bestanden: vollständiger Roundtrip einschließlich WAL,
fehlende Komponenten, Schutz vorhandener Ziele, Prüfsummenfehler, unerlaubte
Archivpfade und fehlender aktueller Guide-Snapshot.

Eine echte Sicherung wurde in `/srv/rauteos/data/recovery-test-20261226`
wiederhergestellt. RauteOS konnte dort 17 Mandanten-Datensätze, 48 Aufgaben und
450 Assets lesen. Der Guide-Cache war vollständig lesbar und nicht gesperrt.
Der private Push-Schlüssel ließ sich laden; seine öffentliche Identität und
Kurve `secp256r1` stimmten mit dem Live-Schlüssel überein. Das Live-Datenverzeichnis
wurde nicht ersetzt. Es wurde keine Nachricht versendet.
