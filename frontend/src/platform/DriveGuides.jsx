import React from 'react';

const labels = {active: 'Aktiv', draft: 'Platzhalter / Entwurf', pending: 'Noch nicht geladen'};
const date = value => value ? new Date(value).toLocaleString('de-DE') : 'Noch nicht erfolgt';

export default function DriveGuides({data}) {
  return <section className="platform-panel" id="brain" aria-label="Verbindliche RAUTE-Guides">
    <h2>RAUTE-Guides in Google Docs</h2>
    <p>Google Docs ist die zentrale Bearbeitungsquelle. Communications DNA gilt für jede Kommunikationsaufgabe,
      Quality Standards für jede Prüfung. Themenprüfung, Journalistenrecherche und Texterstellung
      verwenden die jeweils passenden Guides.</p>
    <p><a href={data.folder_url} target="_blank" rel="noreferrer">Guide-Ordner öffnen</a></p>
    <p>Letzter erfolgreicher Abgleich: {date(data.checked_at)}<br/>
      Letzter Versuch: {date(data.attempted_at)}<br/>
      Aktive Fassung: {data.version ? data.version.slice(0, 12) : 'Noch keine'}</p>
    {data.error && <p role="alert">{data.error} {data.blocked || !data.version
      ? 'Kommunikationsaufgaben sind bis zur Wiederherstellung gesperrt.'
      : 'Die letzte erfolgreich übernommene Fassung bleibt aktiv.'}</p>}
    {!data.version && !data.error && <p role="status">Vor der ersten Texterstellung Drive verbinden und die Guides synchronisieren.</p>}
    <form method="post" action="/settings/guides/sync"><button className="btn" type="submit">Jetzt synchronisieren</button></form>
    <p><a href="/settings/guides/export">Aktiven Stand exportieren</a></p>
    <p>Änderungen werden alle fünf Minuten und bei Bedarf vor einer neuen Aufgabe geprüft.
      Dokumente mit [PLATZHALTER] oder [ENTWURF] im Titel sind nicht als Fachanweisung aktiv.
      Für diese Formate gelten die allgemeinen Guides und das konkrete Briefing.</p>
    {data.guides.map(guide => <article className="settings-rule" key={guide.key}>
      <header><h3><a href={guide.url} target="_blank" rel="noreferrer">{guide.title}</a></h3>
        <span>{labels[guide.status] || guide.status}</span></header>
      {guide.modified_at && <p>In Drive geändert: {date(guide.modified_at)}</p>}
      {guide.text && <details><summary>Übernommenen Wortlaut ansehen</summary><pre className="platform-pre">{guide.text}</pre></details>}
    </article>)}
  </section>;
}
