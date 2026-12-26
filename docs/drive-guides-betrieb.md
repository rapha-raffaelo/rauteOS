# Verbindliche Google-Docs-Guides in RauteOS

Google Docs ist die zentrale Bearbeitungsquelle. Der feste Ordner ist
https://drive.google.com/drive/folders/1to8VHmFnjzdyJeA5fkHNs5EECGJ8DqNf.
Die 17 zugelassenen Dokument-IDs stehen in `newspulse.drive_guides.REGISTRY`.
Gleichnamige fremde Dokumente und Archiv-Unterordner werden nicht als Anweisungen übernommen.

## Einrichtung auf dem Server

1. Im Google-Cloud-Projekt der vorhandenen Drive-OAuth-Verbindung müssen Drive API und Google Docs API aktiviert sein.
2. Unter Einstellungen Google Drive mit einem Konto verbinden, das den Guide-Ordner bearbeiten darf. Der vorhandene OAuth-Flow fordert `https://www.googleapis.com/auth/drive` an und unterstützt Lesen und Schreiben. OAuth erweitert keine bestehenden Ordnerfreigaben: Das verbundene Google-Konto braucht dort Editor-Rechte.
3. Unter Einstellungen → RAUTE-Guides „Jetzt synchronisieren“ aufrufen. Alle zehn ausgearbeiteten Guides müssen aktiv und die sieben neuen Dokumente als Platzhalter sichtbar sein. Ein erfolgreicher Abgleich und eine Fassung müssen angezeigt werden.
4. Einen Themenvorschlag, einen Asset-Entwurf mit Gegenprüfung und eine Journalistenrecherche prüfen. Die Serverlogs nennen unter `drive_guides` Kanal, Fassung und tatsächlich angehängte Guide-Schlüssel, keine Dokumentinhalte oder Tokens.

Der Serverzugriff wurde am 23.12.2026 verifiziert: Das vorhandene OAuth-Konto hat den vollständigen Drive-Scope sowie Bearbeitungsrechte für den Ordner und alle 17 Dokumente. Die Google Docs API ist erreichbar. Der erste vollständige Abgleich übernahm zehn aktive Guides und sieben Platzhalter ohne Fehler (Fassung `cf0b2c8630c3065c92599ef7bfd444c15315653d3f0a0bb7abd839a777b4db7a`). Die ChatGPT-Drive-Verbindung ist von der OAuth-Verbindung des RauteOS-Servers unabhängig. Zugangsdaten werden nicht aus ChatGPT auf den Server übertragen. Die Synchronisierung selbst liest ausschließlich; Änderungen an den Guides erfolgen über die verlinkten Google Docs.

## Verhalten

- DNA, Language und Quality werden bei jedem angeschlossenen Kommunikations-/Modellaufruf vollständig mitgegeben, auch an das Reviewer-Modell. Zusätzliche Guides werden anhand der Aufgabe gewählt; bei nicht zuordenbaren Aufgaben werden alle aktiven Guides mitgegeben.
- Opportunity gilt für Themen, Matching für die Bewertung recherchierter Journalisten und Datenbankkandidaten. Die Recherche bleibt auf die vorhandenen Anbieter, Zeitfenster und Kandidatenbegrenzungen beschränkt.
- Die zentralen Modelladapter binden die Guides auch dann ein, wenn die optionale Suche nach Referenzmaterial deaktiviert ist. Die reine externe Marken-Sichtbarkeitsmessung bleibt davon ausgenommen.
- Der Scheduler prüft alle fünf Minuten. Vor einem Modellaufruf wird ein fälliger Abgleich nachgeholt. Änderungen innerhalb dieser fünf Minuten können daher noch nicht übernommen sein; „Jetzt synchronisieren“ erzwingt den Abruf.
- Ein vollständiger Stand wird atomar gespeichert. Textproduktion und Gegenprüfung innerhalb eines Asset-/Aktivierungsablaufs verwenden dieselbe Fassung. Unvollständige Abrufe ersetzen keinen gültigen Stand.
- Ohne initialen Stand wird die Produktion gesperrt. Vorübergehende Netzwerkfehler erlauben den zuletzt vollständig geladenen Stand, mit sichtbarer Fehlermeldung. Fehlende Dokumente, explizit verweigerter Zugriff, getrennte/widerrufene OAuth-Verbindung oder leere Dokumente sperren die Produktion nach Erkennung bis zu einem erfolgreichen Abgleich.
- Alte globale Brain-Overrides bleiben historisch in der Datenbank, sind aber nicht mehr wirksam oder editierbar. Technische Ausgabeschemas und Schutzmaßnahmen für Quellenmaterial bleiben bestehen. Mandantenspezifische Briefings bleiben nutzbar.
- Der bestehende ganzzahlige `brain_version`-Stempel ist keine Drive-Fassung. Drive-Fassungen sind SHA-256-Kennungen; sie stehen in den Modelllogs und in neuen Aktivierungs-/Matching-Ergebnissen. Bestehende Asset-Tabellen wurden nicht migriert.

## Platzhalter und Freigabe

Neu angelegt: Krisenkommunikation, Q&A, Gastbeitrag, Interview-Briefing, Talking Points, LinkedIn und PR-Marktanalyse. Titel mit `[PLATZHALTER]`, `[ENTWURF]` oder `[DRAFT]` beziehungsweise entsprechende `Status:`-Zeilen gelten als inaktiv. Solange ein Format-Guide fehlt, gelten die allgemeinen Guides und das konkrete Briefing; RauteOS darf keine formatspezifische Prüfung behaupten.

Zur Aktivierung Inhalt ausarbeiten, prüfen und sowohl den Titelzusatz als auch die Statuszeile entfernen. Das nächste vollständige Sync übernimmt ihn. Neue Dokumente mit neuer ID müssen bewusst in der Registry registriert werden. Bestehende Dokumente bitte im selben Dokument bearbeiten.

Die Bereitstellung der Guides ersetzt keine menschliche Freigabe. Zusätzliche im Guide beschriebene Arbeitsprodukte (etwa mehrere Varianten oder separate Begleitmails) sind nicht automatisch neue Oberflächen oder Asset-Typen.

## Speicherung und Sicherung

`drive-guides.db` liegt neben der Hauptdatenbank im persistenten Datenverzeichnis, Dateimodus 0600. Sie enthält vollständige, unveränderliche Fassungen und den aktuellen Status. Vorhandene Datensicherungen müssen diese zusätzliche SQLite-Datenbank mit der SQLite-Backup-API sichern; laufende Datenbanken nicht per einfachem Dateikopieren sichern.

Unter Einstellungen kann die aktuelle Fassung als JSON exportiert werden. Historische Fassungen sind authentifiziert unter `/settings/guides/versions/{version}` abrufbar. Die Hauptdatenbank bleibt unverändert. Ein Verlust der Guide-Datenbank verliert die historische Nachvollziehbarkeit; aktuelle Inhalte können neu aus Drive geladen werden.

`python -m newspulse.drive_guides` erzwingt einen Abgleich, zeigt Status ohne Dokumenttexte und liefert bei Fehlern einen Exitcode ungleich null. `NEWSPULSE_DRIVE_GUIDES=0` aktiviert ausschließlich für Tests oder einen bewussten technischen Rollback das bisherige Verhalten; im gewünschten Regelbetrieb bleibt die Funktion eingeschaltet (Standard).

## Lokale Validierung am 23.12.2026

Frontend-Build und sieben Tests der Guide-/Journalistenoberflächen erfolgreich. Im erweiterten Backend-Lauf: 798 bestanden, drei bestehende Abweichungen zwischen den bereits veränderten Themen-Prompts (`angle`, `newsjack`, `topic_suggestions`) und ihren Golden-Dateien. Diese fremden Änderungen und Vergleichsdateien wurden nicht überschrieben. Die gezielten neuen Guide-Tests prüfen vollständige Tabs/Tabellen, atomare Übernahme, Zugriffsausfälle, Platzhalter, Versionsbindung, Reviewer-Einbindung, Streaming und unveränderte Kontaktdaten. Der isolierte Deployment-Stand wurde zusätzlich mit 227 gezielten Backend-Tests und sieben UI-Tests erfolgreich geprüft. Das Docker-Image wurde auf dem Produktivserver gebaut und der vollständige Guide-Abgleich mit der bestehenden Serveranmeldung erfolgreich ausgeführt. Es wurden keine Kundenentwürfe testweise erzeugt oder versendet.

## Produktivabnahme am 23.12.2026

Deployment `7efa29ea2c78f1f66aac611fe8361e5f014234fd` wurde erfolgreich über den regulären GitHub-Workflow veröffentlicht. Der laufende Container ist gesund. Im Produktivprozess wurden zehn aktive Guides und sieben Platzhalter sowie die vollständigen Guide-Texte für Themenprüfung, Pressemitteilung, Review und Journalisten-Matching verifiziert. Die Settings liefern den synchronisierten Stand und keine editierbaren alten Brain-Blöcke. Der öffentliche statische Abruf liefert HTTP 200; Guide-Export ohne Anmeldung bleibt mit HTTP 401 geschützt.

Die vorherige Anwendung ist als `rauteos-before-drive-guides:20261223` auf dem Server für einen Rollback verfügbar. Die Veröffentlichung erfolgte aus einem separaten Checkout; die übrigen lokalen Änderungen wurden nicht mit veröffentlicht. Die umfassende GitHub-Suite läuft zum Zeitpunkt dieser Abnahme noch; die gezielten 227 Backend- und sieben UI-Tests sind bestanden.

## Ausarbeitung und Aktivierung am 26. Dezember 2026

Die sieben ursprünglichen Platzhalter wurden im ausdrücklichen Nutzerauftrag in
bestehenden Google Docs ausgearbeitet: Krisenkommunikation, Q&A, Gastbeitrag,
Interview-Briefing, Talking Points, LinkedIn und PR-Marktanalyse. Sie enthalten
jeweils Geltung und Vorrangregeln, Auftrag, Informationsbedarf, Ablauf, Ausgabe,
ein ausdrücklich fiktives Beispiel und formatspezifische Abschlussprüfung.
Communications DNA, Language und Quality sowie relevante bestehende Format-Guides
wurden als Grundlage verwendet und verlinkt. Die zehn bestehenden Guides wurden
nicht geändert. Es wird keine persönliche Durchsicht durch Lucas und keine
zusätzliche unabhängige Modellprüfung dieser neuen Guide-Texte behauptet.

Alle sieben Dokumente wurden mit Revisionsschutz geschrieben und vollständig
zurückgelesen; erst danach wurde der Platzhalter-Präfix entfernt. Die Live-
Synchronisierung bestätigte 17 aktive Guides, keine Sperre und keinen Fehler.
Fassung: `f2e409d7b6139d43d1855c4b076631bb54e6705c57824d1a26fd0760e499791c`.
Die Aktivierung der Arbeitsstandards ist keine Freigabe künftiger Kundentexte.

Die komplette Guide-Historie wird jetzt vom neuen vollständigen Backup erfasst;
Wiederherstellung und Betriebsgrenzen stehen in
[Backups und Wiederherstellung](backups-und-wiederherstellung.md).
Die Abschnitte mit sieben Platzhaltern weiter oben dokumentieren den früheren
Stand vom 23. Dezember; für den aktuellen Aktivierungsstand gilt dieser Abschnitt.
