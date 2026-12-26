# Abgleich und getrennte Arbeitsstände

Der ursprüngliche lokale `main` stand auf `d97feb6`. 21 veränderte Dateien waren
bytegleich mit dem bereits veröffentlichten Stand `1113a90`. Nach Sicherung und
Dateivergleich wurde `main` ohne History-Umschreibung auf diesen Stand vorgezogen.

Vorher wurde ein privates Recovery-Archiv mit allen 404 lokal geänderten oder
unversionierten Dateien erstellt und geprüft:
`/Users/raphaelmankopf/Documents/09 Projects/rauteOS-recovery-20261226/`.
Es enthält `tracked.patch`, `status.txt`, `local-files.tar.gz` und die Liste der
verschobenen unveröffentlichten Dateien. Das Archiv hat 478.726.480 Bytes.

381 unveröffentlichte Dateien wurden nach Vergleich mit dieser Sicherung in den
separaten lokalen Worktree verschoben:
`/Users/raphaelmankopf/Documents/09 Projects/rauteOS-local-work-20261226/`.
Der lokale Branch heißt `local/unpublished-20261226` und besitzt bewusst keinen
Remote-Upstream. Designvarianten, Website-Entwürfe und der bisherige Guide-Abgleich
liegen dort weiterhin unveröffentlicht. Sie wurden weder gelöscht noch pauschal
in Git aufgenommen. Große Designartefakte sind weiterhin unversioniert; vor einer
Veröffentlichung müssen die tatsächlich benötigten Dateien ausgewählt werden.

Die beiden lokalen Ergänzungen zu `drive-guides-betrieb.md` und `iphone-push.md`
wurden in den Wartungszweig übernommen. App-Code, Betriebsdokumentation und
unveröffentlichte Website-Arbeit bleiben so unterscheidbar.

Für neue Arbeiten einen eigenen Branch verwenden, nur betroffene Dateien stagen
und vor Veröffentlichung gegen `origin/main` abgleichen. `main` bleibt der Stand
der veröffentlichten Anwendung; der separate lokale Worktree ist kein Release.
