# High-Alert-Push auf dem iPhone

## Aktivieren

Ab iOS 16.4: `https://os.raute-kopf.com` in Safari öffnen, Teilen → Zum Home-Bildschirm wählen, RauteOS über dieses Icon starten und anmelden. Unter Einstellungen → Allgemein → High Alerts auf dem Handy „Auf diesem Gerät aktivieren“ wählen und die iOS-Mitteilungsabfrage erlauben. Anschließend „Testnachricht senden“ wählen. Jedes Gerät wird separat angemeldet und kann dort wieder deaktiviert werden.

## Welche Meldungen werden verschickt?

Die bestehende RauteOS-Einstufung `Analysis.is_alert` gilt: Wichtigkeit ab dem eingestellten Alert-Schwellenwert oder Treffer auf hinterlegte Alarmbegriffe. Ein vom Modell niedrig bewerteter Alarmbegriff wird nicht still unterdrückt. Berücksichtigt werden aktive Mandanten, keine Wettbewerber oder verworfenen Meldungen. Nachrichten müssen innerhalb der letzten 24 Stunden veröffentlicht und nach der Geräteaktivierung analysiert worden sein. Das Aktivieren löst keinen historischen Nachversand aus.

Der Server prüft jede Minute auf neue Alerts. Push beginnt nach Erkennung und Speicherung durch den News-Scan, nicht schon beim Erscheinen eines Artikels im Internet. Bestehende Scan-Intervalle bleiben unverändert. Eine Nachricht enthält den Mandantennamen, die Überschrift und einen Link zu dessen Medienübersicht. iPhone-Fokus, Mitteilungseinstellungen und Netzverbindung beeinflussen die tatsächliche Anzeige.

## Betrieb

- `pywebpush` übernimmt die standardisierte Web-Push-Verschlüsselung und VAPID-Authentifizierung. Der Schlüssel wird einmalig als `webpush-vapid.pem` neben der Hauptdatenbank mit Dateimodus 0600 erzeugt; über Neustarts und Deployments bleibt er erhalten. Diesen Schlüssel in der privaten Zugangsdaten-Sicherung erhalten. Er darf nicht ins Repository oder in öffentliche Exporte.
- Geräte und Zustellwarteschlange liegen in der Hauptdatenbank (Migration `0089_web_push`) und werden durch bestehende Datenbank-Backups erfasst. Nach Verlust des VAPID-Schlüssels müssen Geräte neu angemeldet werden.
- Der Push-Worker läuft mit dem bestehenden Scheduler. `NEWSPULSE_SCHEDULER=0` stoppt auch Push. Der E-Mail/Desktop-Schalter beeinflusst den ausdrücklich aktivierten Push-Kanal nicht.
- Ein stabiler Schlüssel je Geräteanmeldung und identischer Publisher-Meldung verhindert wiederholten Versand. Netzwerk-/429-/5xx-Fehler werden maximal fünfmal mit wachsendem Abstand versucht. 404/410 schalten die betroffene Anmeldung ab. Zustellannahme durch den Push-Dienst ist keine Empfangsbestätigung des iPhones. Ein Worker-Abbruch unmittelbar nach Annahme kann einen erneuten Versuch auslösen; identische Notification-Tags fassen die Anzeige zusammen.
- Abgelaufene Worker-Leases werden wieder aufgenommen. Vor dem Versand werden Mandant, Alert-Status, Geräteaktivierung und aktuelle Kontoberechtigung erneut geprüft. Keine Sperre der SQLite-Datenbank während des Netzwerkaufrufs.
- Nur authentifizierte, gegen fremde Origins geschützte Geräte-Endpunkte können abonnieren oder Testnachrichten auslösen. Testnachrichten sind auf eine pro Minute und Gerät begrenzt. Ausgehende Endpunkte sind auf bekannte Apple-, Google- und Mozilla-Push-Dienste begrenzt; Redirects werden nicht verfolgt.
- Manifest und Service Worker sind öffentlich, enthalten aber keine Mandantendaten. Der Service Worker speichert keine Seiten offline und öffnet ausschließlich Links auf derselben RauteOS-Origin.

Ein realer iPhone-Empfang lässt sich erst nach der persönlichen Geräteaktivierung prüfen. Die Testnachricht dient genau dieser abschließenden Prüfung.

## Live-Stand vom 23.12.2026

Veröffentlicht mit Commit `6e34eac90cca5a2af0ed46d2870b3fb5217b07ef`; reguläres Deployment erfolgreich. Migration `0089_web_push`, aktiver Scheduler und dauerhafter VAPID-Schlüssel wurden auf dem laufenden Server geprüft. Manifest und Service Worker liefern HTTP 200; die Anmeldung enthält die Installationsmetadaten. Die private Push-API bleibt ohne Anmeldung mit HTTP 401 geschützt.

Validierung: 24 gezielte Push-Tests, 108 Backend-Regressionstests einschließlich dieser Push-Tests, zusätzlich 22 Authentifizierungstests; sieben gezielte UI-/Service-Worker-Tests und erfolgreicher Frontend-Build. Die vollständige CI-Suite läuft zum Zeitpunkt dieser Notiz noch. Eine physische iPhone-Zustellung ist erst nach der persönlichen Aktivierung und Testnachricht bestätigt.

## Sicherung der Geräteidentität am 26. Dezember 2026

Der vollständige Backup-Job sichert jetzt zusätzlich `webpush-vapid.pem` mit beiden
Datenbanken. Im isolierten Restore-Test wurde die identische öffentliche
Push-Identität bestätigt, ohne Nachrichten zu senden. Siehe
[Backups und Wiederherstellung](backups-und-wiederherstellung.md).
