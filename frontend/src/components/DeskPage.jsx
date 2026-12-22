import React, { useEffect, useState } from 'react';
import {NewsRefresh} from './NewsRefresh.jsx';
import { fetchDesk, fetchDeskNews, writeBriefing } from '../api.js';

// What the Desk calls each kind of decision, in a list and in the briefing.
const PRIORITY = {niedrig:'Niedrig',mittel:'Mittel',hoch:'Hoch',urgent:'Urgent'};
const STATUS = {offen:'Offen',in_arbeit:'In Arbeit',review:'Review',erledigt:'Done'};
const KIND = {kundenfreigabe: 'Kundenfreigabe', freigabe: 'Freigabe', impuls: 'Thema', profil: 'Profil'};
const WAITS = {kundenfreigabe: 'wartet auf eine Kundenfreigabe', freigabe: 'wartet auf die Freigabe',
  impuls: 'hat ein neues Thema', profil: 'braucht eine Profil-Entscheidung'};

// The first name Google gave at sign-in. Failing that, one read off the
// address only when it starts with one ("lucas@…"): never initials
// ("r.mankopf@…") and never a run-on full name ("raphaelmankopf@…").
const ORIGIN = { medien: '★ Aus Medien', anlass: 'Anlass aus dem Radar', pitch: 'Themen-Pitch', plan: 'Aus der Agenda' };
export function firstName(email, given = '') {
  if (given) return given;
  const head = (email || '').split('@')[0].split(/[._-]/)[0];
  return head.length > 1 && head.length <= 12 && /^[a-zäöüß]+$/i.test(head) ? head[0].toUpperCase() + head.slice(1) : '';
}

function shellUser() {
  try { return JSON.parse(document.getElementById('react-shell-data')?.textContent || '{}'); }
  catch { return {}; }
}

function greeting(hour) {
  return hour < 11 ? 'Guten Morgen' : hour < 18 ? 'Guten Tag' : 'Guten Abend';
}

// The briefing is assembled from the Desk's own figures: nothing in it that the
// page below does not show.
export function briefing(board, t) {
  const n = board.decisions_open;
  const lead = n ? `${n} ${t(n === 1 ? 'offene Entscheidung' : 'offene Entscheidungen')}` : t('Keine offene Entscheidung');
  const named = [];
  for (const item of board.decisions) {
    if (named.find((d) => d.client.id === item.client.id)) continue;
    named.push(item);
    if (named.length === 2) break;
  }
  const crises = board.rows.filter((r) => r.status === 'krise').map((r) => r.client.name);
  const sentences = named.map((d) => `${d.client.name} ${t(WAITS[d.kind] || 'wartet auf eine Entscheidung')}.`);
  if (crises.length) sentences.unshift(`${t('Krise offen bei')} ${crises.join(', ')}.`);
  const today = new Intl.DateTimeFormat('en-CA', {timeZone: board.timezone || undefined}).format(new Date());
  const due = (board.tasks || []).filter((x) => x.due_on && x.due_on <= today).length;
  if (due) sentences.push(`${due} ${t(due === 1 ? 'Aufgabe ist heute fällig oder überfällig.' : 'Aufgaben sind heute fällig oder überfällig.')}`);
  return {lead, rest: sentences.join(' ')};
}

// The last Desk this browser saw, per signed-in person. It paints at once and
// the fresh one replaces it a moment later, instead of "Desk wird geladen…" on
// every visit. Older than a day it is not shown: that is a different morning.
const CACHE_HOURS = 24;
export function deskCacheKey(user = shellUser().user) {
  return user ? `rauteos:desk:${user.toLowerCase()}` : '';
}
export function readCachedDesk(key = deskCacheKey(), now = Date.now()) {
  if (!key) return null;
  try {
    const saved = JSON.parse(window.localStorage.getItem(key) || 'null');
    return saved && now - saved.at < CACHE_HOURS * 3600e3 ? saved.board : null;
  } catch { return null; }
}
export function cacheDesk(board, key = deskCacheKey(), now = Date.now()) {
  if (!key) return;
  try { window.localStorage.setItem(key, JSON.stringify({at: now, board})); } catch { /* full or blocked */ }
}

export function DeskPage({ translations = {}, language = 'de' }) {
  const [board, setBoard] = useState(() => readCachedDesk());
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const [newsActive, setNewsActive] = useState(false);
  const [ai, setAi] = useState(null), [writing, setWriting] = useState(false), [aiError, setAiError] = useState('');
  const t = (text) => translations[text] ?? text;
  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    fetchDesk(controller.signal).then(async (fresh) => {
      setBoard(fresh); cacheDesk(fresh); setAi(null); setAiError(''); setWriting(false);
      if (fresh.briefing_ai?.kind === 'decision_support' || !(fresh.decisions_open || fresh.tasks?.length)) return;
      setWriting(true);
      try {
        const result = await writeBriefing(controller.signal);
        if (!controller.signal.aborted && result?.kind === 'decision_support') {
          setAi(result); cacheDesk({...fresh, briefing_ai: result});
        }
      } catch (err) {
        if (!controller.signal.aborted) setAiError('Die automatische Entscheidungsvorlage ist gerade nicht verfügbar. Die offenen Vorgänge bleiben unten sichtbar.');
      } finally { if (!controller.signal.aborted) setWriting(false); }
    }).catch((err) => {
      if (controller.signal.aborted) return;
      if (err.message === 'auth') { try { window.localStorage.removeItem(deskCacheKey()); } catch { /* blocked */ } }
      setError(err.message);
    });
    return () => controller.abort();
  }, [attempt]);

  useEffect(() => {
    if (!newsActive || error === 'auth') return;
    const controller = new AbortController();
    let pending = false;
    async function updateNews() {
      if (pending) return;
      pending = true;
      try {
        const items = await fetchDeskNews(controller.signal);
        if (!controller.signal.aborted) setBoard(current => current ? {...current, top_news: items} : current);
      } catch (err) {
        if (!controller.signal.aborted && err.message === 'auth') setError('auth');
        // A temporary failure must not clear articles already on screen.
      } finally { pending = false; }
    }
    updateNews();
    const timer = setInterval(updateNews, 10000);
    return () => { controller.abort(); clearInterval(timer); };
  }, [newsActive, error]);

  // A signed-out session must not keep showing the saved Desk.
  if (error === 'auth' || (error && !board)) return <div role="alert">
    <p>{t(error === 'auth' ? 'Sitzung abgelaufen.' : 'Der Desk konnte nicht geladen werden.')}</p>
    {error === 'auth' ? <a href="/login?next=/desk">{t('Anmelden')}</a> :
      <button className="btn" onClick={() => setAttempt(attempt + 1)}>{t('Erneut versuchen')}</button>}
    <p><a href="/desk?view=classic">{t('Klassischen Desk öffnen')}</a></p>
  </div>;
  if (!board) return <p role="status">{t('Desk wird geladen…')}</p>;

  const zone = board.timezone;
  const date = (value) => value ? new Intl.DateTimeFormat(language, {
    day: '2-digit', month: '2-digit', timeZone: zone,
  }).format(new Date(value)) : '';
  const now = new Date();
  const hour = Number(new Intl.DateTimeFormat('en-GB', {hour: 'numeric', hourCycle: 'h23', timeZone: zone}).format(now));
  const today = new Intl.DateTimeFormat(language, {weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', timeZone: zone}).format(now);
  const shell = shellUser();
  const name = firstName(shell.user, shell.user_name);
  const customer = board.decisions.filter((d) => d.kind === 'kundenfreigabe');
  const waiting = board.in_flight.filter((item) => item.state === 'raus');
  const chances = board.chances || [];
  // Spec 12: what could become communication and is not activated yet.
  const potential = chances.filter((c) => c.status !== 'active');
  const brief = briefing(board, t);
  const written = ai || (board.briefing_ai?.kind === 'decision_support' ? board.briefing_ai : null);
  const tasks = board.tasks || [];
  const isoToday = new Intl.DateTimeFormat('en-CA', {timeZone: zone}).format(now);
  // Counted on the server over every open task; the list shows only the first few.
  const due = board.tasks_due ?? tasks.filter((x) => x.due_on && x.due_on <= isoToday).length;
  // Every figure opens the list it counts.
  const stats = [
    ['Offene Aufgaben', board.tasks_open || 0, `${due} ${t('heute fällig')}`, due > 0, '/aufgaben?board=all'],
    ['Entscheidungen offen', board.decisions_open,
      customer.length ? `${customer.length} ${t('davon beim Kunden')}` : t('Nichts blockiert'), customer.length > 0,
      '/aufgaben?workspace=decisions'],
    ['Actions diesen Monat', board.actions_month, t('abgeliefert und nachgetragen'), false, '#mandanten'],
  ];

  return <>
    <header className="desk__h">
      <div>
        <p className="desk__eyebrow">{t('Dein Arbeitsplatz')}</p>
        <h1 className="desk__t">{t(greeting(hour))}{name ? `, ${name}` : ''}.</h1>
        <p className="desk__sub">{today} · {t('Alle Kunden und Aufgaben im Blick.')}</p>
      </div>
      <div className="desk__acts">
        <a className="btn btn--ghost" href="/aufgaben?board=all">{t('Alle Aufgaben')}</a>
        <a className="btn btn--go" href="/mandant/neu">+ {t('Neuer Mandant')}</a>
      </div>
    </header>

    <section className="desk-focus" aria-label={t('Dein Briefing von RAUTE')}>
      <div className="desk-focus__copy">
        <h2>{brief.lead}</h2>
        {written ? <div className="desk-decision" aria-label="Entscheidungsvorlage">
          <p className="desk-decision__preview">{written.recommendation}</p>
          <details>
            <summary>Details zur Entscheidung</summary>
            <p>{written.decision}</p>
            <dl><dt>Empfehlung</dt><dd>{written.recommendation}</dd>
            <dt>Optionen</dt><dd><ul>{written.options.map((option,index)=><li key={index}>{option}</li>)}</ul></dd>
            <dt>Noch zu klären</dt><dd>{written.missing}</dd></dl>
            <small>Automatisch erstellt · Die Entscheidung bleibt bei dir.</small>
          </details>
        </div> : <><p>{brief.rest}</p>{writing && <p role="status">RAUTE erstellt die Entscheidungsvorlage…</p>}</>}
        {aiError && <p role="alert">{aiError}</p>}
        <div className="desk-focus__actions">
          <a className="btn btn--ghost" href="/aufgaben?workspace=decisions">{t('Entscheidungen ansehen')}</a>
        </div>
      </div>
      <div className="desk-focus__figures">{stats.map(([label, value, hint, bad, href]) => <a className="desk-focus__row" href={href} key={label}>
        <strong>{value}</strong><span><b>{t(label)}</b><small className={bad ? 'is-due' : undefined}>{hint}</small></span>
      </a>)}</div>
    </section>

    <div className="desk-grid">
      <div className="desk-col">
        <Card title={t('Heute priorisiert')} link={['/aufgaben?board=all', t('Alle Aufgaben')]}>
          {tasks.map((x) => <div className="task" key={`task-${x.id}`}>
            <a className="task__b task__link" href={x.href}><span className="task__t" title={x.title}>{x.title}</span>
              <span className="task__m">{x.client?.name || t('Intern')}{(x.assignees || []).length ? ` · ${x.assignees.map((a) => '@' + a).join(', ')}` : ''}{x.due_on ? ` · ${t('fällig')} ${date(x.due_on + 'T12:00:00Z')}` : ''} · {t('Aufgabe')}</span></a>
            <div className="task__badges"><span className={`task__priority task__priority--${x.priority}`}>⚑ {t(PRIORITY[x.priority] || x.priority)}</span><span className="task__status">{t(STATUS[x.status] || 'Offen')}</span></div>
          </div>)}
          {board.decisions.slice(0, Math.max(0, 6 - tasks.length)).map((item, index) => <a className="task" href={item.href} key={`${item.href}-${index}`}>
            <span className="task__b"><span className="task__t" title={item.title}>{item.title}</span>
              <span className="task__m">{item.client.name} · {item.since ? `${t('seit')} ${date(item.since)}` : t(KIND[item.kind])}{item.detail ? ` · ${item.detail}` : ''}</span></span>
            <span className="task__review">{t('Prüfen')}</span>
          </a>)}
          {!board.decisions.length && !tasks.length && <p className="pane__empty">{t('Nichts wartet auf eine Entscheidung.')}</p>}
        </Card>
        <Card actions={<NewsRefresh onFinished={()=>setAttempt(v=>v+1)} onActiveChange={setNewsActive}/>} title={t((board.top_news || []).every(n => new Intl.DateTimeFormat('en-CA',{timeZone:zone}).format(new Date(n.published_at)) === isoToday) ? 'Top-Meldungen · Heute' : 'Top-Meldungen · Zuletzt verfügbar')} link={['/medien', t('Alle Medien')]}>
          {(board.top_news || []).map((n) => <div className="info-row" key={n.url}>
            <span className="info-row__ico" aria-hidden="true"><svg className="ico"><use href="#ico-media" /></svg></span>
            <span className="task__b"><a className="task__t" href={n.url} target="_blank" rel="noreferrer" title={n.title}>{n.title}</a>
              <span className="task__m"><a href={n.href}>{n.client.name}</a> · {n.source} · {t('Wichtigkeit')} {n.importance}/10</span></span>
            <span className="info-row__age">{date(n.published_at)}</span>
          </div>)}
          {!(board.top_news || []).length && <p className="pane__empty">{newsActive ? 'Nachrichtenabruf läuft. Neue Meldungen erscheinen nach der Auswertung.' : 'Noch keine relevanten Meldungen für aktive Mandanten vorhanden. Unter Alle Medien findest du das vollständige Archiv.'}</p>}
        </Card>
      </div>
      <div className="desk-col">
        <section className="desk-agenda" aria-label="Heute im Kalender">
          <h2>Heute im Kalender</h2>
          {(board.meetings || []).map(meeting => <a className="desk-agenda__row" href={meeting.href} key={meeting.id}>
            <time dateTime={meeting.starts_at}>{new Date(meeting.starts_at).toLocaleTimeString('de-DE',{timeZone:zone,hour:'2-digit',minute:'2-digit'})}</time>
            <span><strong>{meeting.company}</strong><small>{meeting.title}</small></span>
          </a>)}
          {!(board.meetings || []).length && <p>Heute sind keine geplanten CRM-Meetings eingetragen.</p>}
          <a className="btn btn--ghost" href="/sales">Im CRM öffnen</a>
        </section>
        <Card title={t('Potenzielle Themen')}>
          {!!potential.length && <p className="chance-list__hint">{potential.length} {t('Themen')} · {t('Neueste zuerst')}</p>}
          <div className="chance-list" role="region" aria-label={t('Potenzielle Themen – neueste zuerst')} tabIndex={0}>
          {potential.map((c) => <a className="chance" href={c.href} key={c.href}>
            <span className="chance__ico" aria-hidden="true"><svg className="ico"><use href="#ico-intel" /></svg></span>
            <span className="task__b"><span className="task__t" title={c.title}>{c.title}</span>
              <span className="task__m">{c.client.name} · {t(ORIGIN[c.origin] || (c.kind === 'detected' ? 'Anlass aus dem Radar' : 'Vorschlag von RAUTE'))}</span></span>
            {c.since && <time className="info-row__age" dateTime={c.since} title={`${t('Erkannt am')} ${date(c.since)}`}>{date(c.since)}</time>}
          </a>)}
          {!potential.length && <p className="pane__empty">{t('Gerade kein offenes Thema. Unter Medien macht der Stern einen Artikel zum Thema.')}</p>}
          </div>
        </Card>
        <Tile icon="profil" title={t('Kundenfreigaben')} note={t('Warten auf Abstimmungen')}
          count={customer.length} unit={t('offen')} href="/aufgaben?workspace=decisions" />
        <Tile icon="clients" title={t('Profile mit Wissenslücken')} note={`${t('Schnitt')} ${board.twin_average} %`}
          count={board.twins_with_gaps} unit={t('Profile')} href="/clients" />
        {waiting.length ? <details className="desk-waiting">
          <Tile as="summary" icon="media" title={t('Warten auf Antwort')} note={t('Alle offenen Rückmeldungen anzeigen')}
            count={waiting.length} unit={t(waiting.length === 1 ? 'Vorgang' : 'Vorgänge')} />
          <div className="dcard"><div className="dcard__b" role="region" aria-label={t('Offene Rückmeldungen')}>
            {waiting.map((item,index)=><a className="task" href={item.href} key={`${item.href}-${index}`}>
              <span className="task__b"><span className="task__t">{item.title}</span>
                <span className="task__m">{item.client.name}{item.since&&` · ${t('seit')} ${date(item.since)}`}</span></span>

            </a>)}
          </div></div>
        </details> : <Tile icon="media" title={t('Warten auf Antwort')} note={t('Keine offenen Rückmeldungen')}
          count={0} unit={t('Vorgänge')} />}
      </div>
    </div>

    <div className="board" id="mandanten">
      <div className="board__h"><h2 className="board__t">{t('Mandantenüberblick')}</h2>
        <span className="board__d">{t('Alle aktiven Mandanten auf einen Blick.')}</span></div>
      {board.rows.length ? <>
        <div className="board__wrap"><table><thead><tr>
          {['Mandant', 'Profil', 'Actions (Monat)', 'Vertrag / geliefert', 'Opportunities', 'Status'].map((label) =>
            <th scope="col" key={label}>{t(label)}</th>)}
        </tr></thead><tbody>{board.rows.map((row) => <tr key={row.client.id}>
          <td><a className="board__nm" href={`/client/${row.client.id}/overview`}>{row.client.name}</a>
            {row.client.industry && <div className="board__sec" title={row.client.industry}>{row.client.industry}</div>}</td>
          <td><div className="twin" title={row.twin.required_total != null ? `${row.twin.required_filled}/${row.twin.required_total} Pflichtfelder beantwortet` : `${t('Profil')} ${row.twin.profile_filled}/${row.twin.profile_total}`}>
            <span className="twin__n">{row.twin.percent} %</span>
            <span className="twin__bar" aria-hidden="true"><span className="twin__fill" style={{width: `${row.twin.percent}%`}} /></span>
          </div></td>
          <td className="num" title={`${row.actions_month.released} ${t('aus RauteOS')} · ${row.actions_month.logged} ${t('nachgetragen')}`}>{row.actions_month.total}</td>
          <td className="num">{row.promised_quarter === null ? <span className="deal deal--none">{t('nicht hinterlegt')}</span> :
            <span className={`deal deal--${row.on_track ? 'met' : 'behind'}`}>{row.promised_quarter} / {row.actions_quarter.total}</span>}</td>
          <td className="num">{row.opportunities || '—'}</td>
          <td><span className={`st st--${row.status}`}><span className="dot" />
            {t(row.status === 'krise' ? 'Krise offen' : row.status === 'aktiv' ? 'Etwas passiert gerade' : 'Aktuell nichts Relevantes')}</span></td>
        </tr>)}</tbody></table></div>
        <details className="log"><summary>{t('Action nachtragen: Gespräch, Briefing, Redaktionsbesuch')}</summary>
          <form className="log__f" method="post" action="/desk/action">
            <select name="client_id" aria-label={t('Mandant')}>{board.rows.map(({client}) =>
              <option key={client.id} value={client.id}>{client.name}</option>)}</select>
            <input type="text" name="title" required maxLength={200} aria-label={t('Was war es? z. B. Hintergrundgespräch Handelsblatt')} placeholder={t('Was war es? z. B. Hintergrundgespräch Handelsblatt')} />
            <input type="date" name="happened_on" aria-label={t('Wann')} />
            <input type="hidden" name="redirect_to" value="/desk" />
            <button type="submit" className="btn">{t('Eintragen')}</button>
          </form>
        </details>
      </> : <p className="pane__empty">{t('Noch kein Mandant angelegt.')} <a href="/mandant/neu">{t('Mandant hinzufügen')}</a></p>}
    </div>
  </>;
}

function Card({ title, link, children, actions }) {
  return <section className="dcard"><div className="dcard__h"><h2>{title}</h2>
    <div style={{display:"flex",alignItems:"center",gap:12}}>{link && <a className="inline-link" href={link[0]}>{link[1]}</a>}{actions}</div></div>
    <div className="dcard__b">{children}</div></section>;
}

function Tile({ icon, title, note, count, unit, href, as: Tag = 'div' }) {
  const body = <><span className="info-row__ico" aria-hidden="true"><svg className="ico"><use href={`#ico-${icon}`} /></svg></span>
    <span className="task__b"><span className="task__t">{title}</span><span className="task__m">{note}</span></span>
    <span className={`badge${count ? ' badge--kunde' : ''}`}>{count} {unit}</span></>;
  return href ? <a className="mini-tile" href={href}>{body}</a> : <Tag className="mini-tile">{body}</Tag>;
}
