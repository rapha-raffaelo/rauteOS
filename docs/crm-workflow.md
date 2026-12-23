# CRM: Karten und Bearbeitung

Die Pipeline behält ihre Phasen und Drag-and-drop-Funktion. Karten zeigen Kontakt, Potenzial, nächsten Schritt und die nächste offene Erinnerung. Die Phase kann auch direkt über eine Auswahl auf der Karte geändert werden. Ein Fehler stellt die ursprüngliche Phase wieder her.

Bearbeiten sowie „+ Erinnerung“ und „+ Meeting“ öffnen einen modalen Arbeitsbereich außerhalb der Pipeline-Karten. Details und Aktivitäten haben getrennte Ansichten. Die vollständigen Erinnerungen, Meetings und der Verlauf bleiben dort erreichbar. „Erledigt“ für die nächste Erinnerung ist direkt auf der Karte verfügbar; geplante Meetings können im Arbeitsbereich direkt als durchgeführt markiert werden.

CRM-Datumsfelder akzeptieren TT.MM.JJJJ. Der Kalender bietet Monatswahl und direkte Jahreseingabe, daneben stehen Heute, Morgen und In 1 Woche bereit. Meeting-Datum und Uhrzeit werden getrennt eingegeben und unverändert als lokale Europe/Zurich-Zeit an die bestehende Servervalidierung übergeben. Ungültige Datumsangaben verhindern das Absenden. Bei serverseitiger Ablehnung bleiben Deal- und Aktivitätsentwürfe erhalten.

## Referenzen

- Salesforce: kompakte Kanban-Karten, Bearbeitung im Popup und Aktivitätsaktionen: https://trailhead.salesforce.com/content/learn/modules/moves-management-with-nonprofit-success-pack/visualize-the-solicitation-process-with-path-and-kanban
- Salesforce: offene Aufgaben, geplante Meetings und Verlauf: https://trailhead.salesforce.com/content/learn/modules/sales_admin_maximize_productivity/sales_admin_maximize_productivity_unit_1

Übernommen wird die Bedienstruktur in der bestehenden RauteOS-Gestaltung. Die konkrete Datumsauswahl ist eine Anpassung an die gewünschte direkte Tages-, Monats- und Jahreswahl. Mobbin lieferte wegen fehlendem kostenpflichtigen Tarif keine Bildreferenzen.

## Prüfung

19 gezielte Frontendtests einschließlich Medienkalender, 53 Backendtests für Worklists und Sales-Aktivitäten sowie Produktionsbuild erfolgreich. Die Browserprüfung konnte wegen nicht verfügbarem Browserhost und Timeout beim nativen Browserzugriff nicht abgeschlossen werden. Noch nicht live veröffentlicht.
