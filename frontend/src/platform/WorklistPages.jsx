import React, { useRef, useState } from "react";
import { PageHeading } from "../components/PageHeading.jsx";
import { Action, Field, Notice, t } from "./shared.jsx";
import { SalesActivities } from "./SalesActivities.jsx";
import { SalesIcon } from "./SalesIcon.jsx";
import { SalesDialog } from "./SalesDialog.jsx";
import { SalesDateField } from "./SalesDateField.jsx";
import { clip } from "../text.js";

// Spec 10: Aufgaben, LinkedIn and Sales CRM. Plain forms that post and come
// back; the server checks every value (newspulse.worklists).

const day = (value) =>
  value ? new Date(value + (value.length === 10 ? "T12:00:00" : "")).toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" }) : "";
const today = () => new Date().toISOString().slice(0, 10);
const euro = (n) => `${(n || 0).toLocaleString("de-DE")} €`;

function Toggle({ open, onClick, children }) {
  return (
    <button type="button" className="btn btn--ghost" aria-expanded={open} onClick={onClick}>
      {t(children)}
    </button>
  );
}

function Form({ action, fields, submit, onCancel }) {
  return (
    <form method="post" action={action} className="wl-form">
      <div className="wl-form__grid">{fields}</div>
      <div className="wl-form__acts">
        <button type="submit" className="btn btn--go">{t(submit)}</button>
        {onCancel && <button type="button" className="btn btn--quiet" onClick={onCancel}>{t("Abbrechen")}</button>}
      </div>
    </form>
  );
}

const clientOptions = (clients, empty) => [["", t(empty)], ...clients.map((c) => [String(c.id), c.name])];

// --- Aufgaben ----------------------------------------------------------------------

// --- LinkedIn ----------------------------------------------------------------------

function postFields(d, v = {}) {
  return (
    <>
      <Field name="title" label="Arbeitstitel" value={v.title} required maxLength={200} />
      <Field name="client_id" label="Mandant" value={v.client?.id ?? v.client_id ?? ""} options={clientOptions(d.clients, "Mandant wählen")} required />
      <Field name="author" label="Autor / Sprecher" value={v.author} maxLength={120} />
      <Field name="status" label="Status" value={v.status || "idee"} options={d.states} />
      <Field name="planned_on" label="Geplant für" type="date" value={v.planned_on || ""} />
      <Field name="published_url" label="Link nach Veröffentlichung" value={v.published_url} maxLength={500} placeholder="https://www.linkedin.com/…" />
      <Field name="body" label="Text" type="textarea" value={v.body} rows={6} maxLength={3000} autoFocus={v.id != null && !v.body} />
    </>
  );
}

function Board({ columns, render, columnProps = () => ({}) }) {
  return <div className="wl-board">{columns.map((c) => (
    <section key={c.key} className="wl-col" aria-label={c.label} {...columnProps(c.key)}>
      <header><h2>{c.label}</h2><span>{c.note}</span></header>
      {c.items.map(render)}
      {!c.items.length && <p className="wl-empty">{t("Leer")}</p>}
    </section>
  ))}</div>;
}

// Each arrow names the column it moves to, when the board gives the names.
function Move({ action, field, keys, current, names = {} }) {
  const i = keys.indexOf(current);
  const to = (k) => names[k] ? ` ${t(names[k])}` : "";
  return (
    <div className="wl-move">
      {i > 0 && <Action action={action} label={`←${to(keys[i - 1])}`} values={{ [field]: keys[i - 1] }} />}
      {i < keys.length - 1 && <Action action={action} label={`${to(keys[i + 1]).trim()} →`.trim()} values={{ [field]: keys[i + 1] }} />}
    </div>
  );
}

// What RauteOS already has for LinkedIn: the posts written in a chance, and the
// open chances themselves. Taking one over puts it on the board; nothing moves
// there by itself.
function Suggestions({ texts = [], chances = [] }) {
  if (!texts.length && !chances.length) {
    return <p className="wl-hint">{t("Noch keine Vorschläge. Einen LinkedIn-Post schreibt RauteOS in einer Chance unter Umsetzung; offene Chancen erscheinen hier als Ideen.")}</p>;
  }
  return (
    <div className="wl-suggest">
      {[["Von RauteOS geschrieben", texts], ["Ideen aus offenen Chancen", chances]].map(([title, items]) => (
        <section key={title} className="wl-card" aria-label={t(title)}>
          <h2 className="wl-card__h">{t(title)}</h2>
          {items.map((x) => (
            <article key={x.id ?? x.href} className="wl-row">
              <div className="wl-row__b">
                <h2><a href={x.href}>{x.title}</a></h2>
                <p>{[x.client.name, x.speaker, x.written_at && day(x.written_at.slice(0, 10)), x.id && t(x.released ? "freigegeben" : "Entwurf")].filter(Boolean).join(" · ")}</p>
                {x.excerpt && <p className="wl-note">{x.excerpt}</p>}
              </div>
              <div className="wl-acts">
                {x.id
                  ? <Action action={`/linkedin/from-text/${x.id}`} label="Übernehmen" />
                  : <Action action="/linkedin/from-chance" label="Als Idee übernehmen" values={{ client_id: x.client.id, title: x.title.slice(0, 200), context_href: x.href }} />}
              </div>
            </article>
          ))}
          {!items.length && <p className="wl-empty">{t("Nichts Neues.")}</p>}
        </section>
      ))}
    </div>
  );
}

const moment = (iso) =>
  iso ? new Date(iso).toLocaleString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "";

// The signed-in person's own LinkedIn profile: RauteOS posts through it.
function Account({ a = {} }) {
  if (!a.configured) return <p className="wl-hint wl-hint--bar">{t("Gepostet wird in deinem eigenen LinkedIn: An jeder Karte mit Text öffnet „In LinkedIn öffnen“ den Beitrag fertig zum Posten.")}</p>;
  const connect = (label) => <a className="btn btn--go" href="/linkedin/connect">{t(label)}</a>;
  if (!a.connected) {
    return (
      <div className="wl-account">
        <p>{t(a.lost || a.expired ? "Deine LinkedIn-Verbindung ist abgelaufen." : "Verbinde dein LinkedIn-Profil, dann postet RauteOS freigegebene Beiträge direkt oder zum geplanten Zeitpunkt.")}</p>
        {connect(a.lost || a.expired ? "Neu verbinden" : "Mit LinkedIn verbinden")}
      </div>
    );
  }
  return (
    <div className="wl-account">
      <p>{t("Verbunden als")} <strong>{a.name || t("dein Profil")}</strong> · {t(a.expiring ? "läuft ab am" : "gültig bis")} {day(a.expires_at.slice(0, 10))}</p>
      {a.expiring && connect("Neu verbinden")}
      <Action action="/linkedin/disconnect" label="Trennen" className="wl-quiet" />
    </div>
  );
}

// Without a connected account: LinkedIn opens with the text, which is also on
// the clipboard in case LinkedIn leaves the field empty. The person posts in
// their own login and brings the link back.
const composeUrl = (text) => `https://www.linkedin.com/feed/?shareActive=true&text=${encodeURIComponent(text)}`;

function ByHand({ p }) {
  const [opened, setOpened] = useState(false);
  const [linking, setLinking] = useState(false);
  if (p.published_url || !p.body) return null;
  const open = () => {
    try { navigator.clipboard?.writeText(p.body).catch(() => {}); } catch { /* the field may still be filled */ }
    window.open(composeUrl(p.body), "_blank", "noopener");
    setOpened(true);
    setLinking(true);
  };
  return (
    <div className="wl-li">
      <button type="button" className="btn btn--go" onClick={open}>{t("In LinkedIn öffnen")}</button>
      {opened && <p>{t("Der Text ist auch kopiert. Bleibt das Feld auf LinkedIn leer, einfach einfügen.")}</p>}
      {linking
        ? <form method="post" action={`/linkedin/${p.id}/published`} className="wl-li__plan">
            <label><span className="sr-only">{t("Link zum Beitrag")}</span>
              <input name="published_url" type="url" required maxLength={500} placeholder="https://www.linkedin.com/…" /></label>
            <button type="submit" className="btn btn--quiet">{t("Als veröffentlicht speichern")}</button>
          </form>
        : <button type="button" className="btn btn--quiet" onClick={() => setLinking(true)}>{t("Schon gepostet? Link eintragen")}</button>}
    </div>
  );
}

// Posting one card: now, or at a moment the scheduler keeps.
function OnLinkedIn({ p, a = {} }) {
  if (p.on_linkedin) return null;
  const error = p.post_error && <p className="wl-error" role="alert">{p.post_error}</p>;
  if (p.post_at) {
    return (
      <div className="wl-li">
        <p>{t("Geht am")} {moment(p.post_at)} {t("auf LinkedIn raus")}{p.post_as ? ` · ${p.post_as}` : ""}</p>
        <Action action={`/linkedin/${p.id}/unschedule`} label="Nicht mehr einplanen" className="wl-quiet" />
      </div>
    );
  }
  if (!a.connected) return <ByHand p={p} />;
  if (!p.body) return error || null;
  return (
    <div className="wl-li">
      {error}
      <form method="post" action={`/linkedin/${p.id}/publish`} className="platform-action"
        onSubmit={(e) => { if (!window.confirm(t("Diesen Beitrag jetzt öffentlich auf deinem LinkedIn-Profil posten?"))) e.preventDefault(); }}>
        <button type="submit">{t("Jetzt auf LinkedIn posten")}</button>
      </form>
      <form method="post" action={`/linkedin/${p.id}/schedule`} className="wl-li__plan">
        <label><span className="sr-only">{t("Zeitpunkt")}</span>
          <input type="datetime-local" name="post_at" required defaultValue={p.planned_on ? `${p.planned_on}T09:00` : ""} /></label>
        <button type="submit" className="btn btn--quiet">{t("Einplanen")}</button>
      </form>
    </div>
  );
}

export function LinkedInPage({ data: d }) {
  const [adding, setAdding] = useState(!!d.error && !!Object.keys(d.draft || {}).length);
  const [editing, setEditing] = useState(null);
  const keys = d.states.map(([k]) => k);
  const names = Object.fromEntries(d.states);
  const columns = d.states.map(([key, label]) => ({ key, label: t(label), note: "", items: d.posts.filter((p) => p.status === key) }));
  return (
    <section className="worklist">
      <PageHeading eyebrow="KOMMUNIKATION" title="LinkedIn" description="Redaktionsarbeit für die Sprecher der Mandanten. Geplant und freigegeben wird hier, gepostet im eigenen LinkedIn." />
      <Notice>{d.error || d.notice}</Notice>
      <div className="wl-bar"><Account a={d.account} /><Toggle open={adding} onClick={() => setAdding(!adding)}>+ Neuer Beitrag</Toggle></div>
      {adding && <div className="wl-card"><Form action="/linkedin" fields={postFields(d, d.draft)} submit="Beitrag anlegen" onCancel={() => setAdding(false)} /></div>}
      <Suggestions {...(d.suggestions || {})} />
      <Board columns={columns} render={(p) => (
        <article key={p.id} id={`post-${p.id}`} className="wl-item">
          <h3>{p.source_href ? <a href={p.source_href}>{p.title}</a> : p.title}</h3>
          <p>{[p.client.name, p.author, p.planned_on && day(p.planned_on)].filter(Boolean).join(" · ")}</p>
          {p.body ? <p className="wl-note">{clip(p.body, 140)}</p>
            : editing !== p.id && <div className="wl-li">
                <p>{t("Noch kein Text. Sobald er steht, öffnet die Karte ihn fertig in LinkedIn.")}</p>
                <button type="button" className="btn btn--go" onClick={() => setEditing(p.id)}>{t("Text schreiben")}</button>
              </div>}
          {p.published_url && <a href={p.published_url} target="_blank" rel="noreferrer">{t("Auf LinkedIn ansehen")}</a>}
          <OnLinkedIn p={p} a={d.account} />
          <div className="wl-item__acts">
            <Move action={`/linkedin/${p.id}`} field="status" keys={keys} current={p.status} names={names} />
            <button type="button" className="btn btn--quiet" onClick={() => setEditing(editing === p.id ? null : p.id)}>{t("Bearbeiten")}</button>
          </div>
          {editing === p.id && <><Form action={`/linkedin/${p.id}`} fields={postFields(d, p)} submit="Speichern" onCancel={() => setEditing(null)} />
            <Action action={`/linkedin/${p.id}/delete`} label="Beitrag löschen" className="wl-del" /></>}
        </article>
      )} />
    </section>
  );
}

// --- Sales CRM ---------------------------------------------------------------------

function dealFields(d, v = {}) {
  return (
    <>
      <Field name="company" label="Unternehmen" value={v.company} required maxLength={200} />
      <Field name="stage" label="Phase" value={v.stage || "lead"} options={d.stages} />
      <Field name="contact_name" label="Ansprechpartner" value={v.contact_name} maxLength={120} />
      <Field name="contact_email" label="E-Mail" type="email" value={v.contact_email} maxLength={200} />
      <Field name="value_eur" label="Potenzial pro Monat (€)" type="number" min={0} value={v.value_eur ?? ""} />
      <Field name="owner" label="Betreut von" value={v.owner} maxLength={120} />
      <Field name="next_step" label="Nächster Schritt" value={v.next_step} maxLength={300} />
      <SalesDateField name="next_step_on" label="Am" value={v.next_step_on || ""} />
      <Field name="note" label="Notiz" type="textarea" value={v.note} rows={3} />
    </>
  );
}

export function SalesPage({ data: d }) {
  const [adding, setAdding] = useState(!!d.error && !d.editing_deal_id && !!Object.keys(d.draft || {}).length);
  const [editing, setEditing] = useState(d.activity_draft?.deal_id || d.editing_deal_id || null);
  const [tab, setTab] = useState(d.activity_draft ? "activities" : "details");
  const [activityKind, setActivityKind] = useState(null);
  const [deals, setDeals] = useState(() => d.pipeline.flatMap(c => c.deals));
  const [dragging, setDragging] = useState(null);
  const [target, setTarget] = useState(null);
  const [saving, setSaving] = useState(false);
  const [moveError, setMoveError] = useState("");
  const [message, setMessage] = useState("");
  const dragId = useRef(null), savingRef = useRef(false);
  function openDeal(id, section="details", kind=null) { setEditing(id); setTab(section); setActivityKind(kind); }
  const current = deals.find(x => x.id === editing);
  const columns = d.stages.map(([key, label]) => {
    const items = deals.filter(x => x.stage === key);
    const value = items.reduce((sum, x) => sum + (x.value_eur || 0), 0);
    return { key, label: t(label), note: value ? euro(value) : "", items };
  });
  const openValue = deals.filter(x => !["gewonnen", "verloren"].includes(x.stage)).reduce((sum, x) => sum + (x.value_eur || 0), 0);
  function endDrag() { dragId.current = null; setDragging(null); setTarget(null); }
  async function moveDeal(id, stage) {
    const deal = deals.find(x => x.id === id);
    if (!deal || deal.stage === stage || savingRef.current) return;
    savingRef.current = true; setSaving(true); setMoveError("");
    setMessage(`${deal.company}: Phase wird gespeichert …`);
    setDeals(rows => rows.map(x => x.id === id ? { ...x, stage } : x));
    try {
      const response = await fetch(`/sales/${id}`, { method: "POST", headers: { Accept: "application/json", "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams({ stage }) });
      const result = await response.json();
      if (!response.ok || result.id !== id || result.stage !== stage) throw new Error(result.error || "Die neue Phase konnte nicht bestätigt werden. Bitte erneut versuchen oder die Seite neu laden.");
      setMessage(`${deal.company}: ${t(d.stages.find(([key]) => key === stage)[1])} gespeichert.`);
    } catch (error) {
      setDeals(rows => rows.map(x => x.id === id ? { ...x, stage: deal.stage } : x));
      setMoveError(error.message || "Die Phase konnte nicht gespeichert werden."); setMessage("");
    } finally { savingRef.current = false; setSaving(false); }
  }
  const dropProps = stage => ({
    className: `wl-col${target === stage ? " wl-col--drop" : ""}`,
    onDragOver: event => { if (dragId.current == null || savingRef.current) return; event.preventDefault(); event.dataTransfer.dropEffect = "move"; setTarget(stage); },
    onDragLeave: event => { if (!event.currentTarget.contains(event.relatedTarget)) setTarget(current => current === stage ? null : current); },
    onDrop: event => {
      event.preventDefault();
      const id = dragId.current;
      endDrag();
      if (id != null && event.dataTransfer.getData("application/x-raute-deal") === String(id)) moveDeal(id, stage);
    },
  });
  return (
    <section className="worklist sales-crm">
      <PageHeading eyebrow="WACHSTUM" title="Sales CRM" description={`${t("Offenes Potenzial")}: ${euro(openValue)} ${t("pro Monat")}`} />
      <Notice>{d.error || moveError}</Notice>
      <p className="wl-hint">{t("Deal öffnen zum Bearbeiten. Die Phase direkt auf der Karte wählen oder die Karte verschieben.")}</p>
      <p className="sales-move-status" role="status" aria-live="polite">{message}</p>
      <div className="wl-bar"><span /><Toggle open={adding} onClick={() => setAdding(!adding)}>+ Neuer Deal</Toggle></div>
      {adding && <SalesDialog title="Neuer Deal" onClose={() => setAdding(false)}><Form action="/sales" fields={dealFields(d, d.draft)} submit="Deal anlegen" onCancel={() => setAdding(false)} /></SalesDialog>}
      <Board columns={columns} columnProps={dropProps} render={(x) => (
        <article key={x.id} id={`deal-${x.id}`} className={`wl-item sales-deal${dragging === x.id ? " sales-deal--dragging" : ""}`} draggable={!saving && editing !== x.id}
          onDragStart={event => {
            if (savingRef.current || event.target.closest("button, a, input, select, textarea") || event.currentTarget.querySelector(".wl-form")) { event.preventDefault(); return; }
            dragId.current = x.id; event.dataTransfer.setData("application/x-raute-deal", String(x.id)); event.dataTransfer.effectAllowed = "move"; setDragging(x.id); setMoveError("");
          }} onDragEnd={endDrag}>
          <span className="sales-deal__grip" aria-hidden="true">⠿</span>
          <h3><button type="button" className="sales-deal__title" onClick={() => openDeal(x.id)}>{x.company}</button></h3>
          <p>{[x.contact_name, x.value_eur != null && `${euro(x.value_eur)}/Monat`, x.owner].filter(Boolean).join(" · ")}</p>
          {x.next_step && <p className="wl-note">{t("Nächster Schritt")}: {x.next_step}{x.next_step_on ? ` (${day(x.next_step_on)})` : ""}</p>}
          <label className="sales-deal__stage"><span>Phase</span><select aria-label={`Phase · ${x.company}`} value={x.stage} disabled={saving} onChange={e => moveDeal(x.id, e.target.value)}>{d.stages.map(([key,label])=><option key={key} value={key}>{t(label)}</option>)}</select></label>
          <div className="sales-deal__actions">
            <button type="button" aria-label="Bearbeiten" title="Deal bearbeiten" onClick={() => openDeal(x.id)}><SalesIcon name="edit" /></button>
            <button type="button" aria-label="+ Erinnerung" title="Erinnerung hinzufügen" onClick={() => openDeal(x.id,"activities","reminders")}><SalesIcon name="bell" /></button>
            <button type="button" aria-label="+ Meeting" title="Meeting hinzufügen" onClick={() => openDeal(x.id,"activities","meetings")}><SalesIcon name="calendar" /></button>
          </div>
          <SalesActivityPreview deal={x} today={d.today} onOpen={() => openDeal(x.id,"activities")} />
        </article>
      )} />
      {current && <SalesDialog title={current.company} onClose={() => setEditing(null)}>
        <nav className="sales-dialog__tabs" aria-label="Deal-Ansicht">
          <button type="button" aria-pressed={tab==="details"} onClick={()=>setTab("details")}>Details</button>
          <button type="button" aria-pressed={tab==="activities"} onClick={()=>setTab("activities")}>Erinnerungen & Meetings</button>
        </nav>
        {d.error && <p role="alert">{d.error}</p>}
        <div hidden={tab!=="details"}><Form action={`/sales/${current.id}`} fields={dealFields(d, d.editing_deal_id===current.id ? d.draft : current)} submit="Speichern" onCancel={() => setEditing(null)} />
          <Action action={`/sales/${current.id}/delete`} label="Deal löschen" className="wl-del" /></div>
        <div hidden={tab!=="activities"}><SalesActivities key={`${current.id}-${activityKind || "all"}`} deal={current} data={d} initialKind={activityKind} /></div>
      </SalesDialog>}
    </section>
  );
}

function SalesActivityPreview({deal,today,onOpen}) {
  const reminders=(deal.reminders||[]).filter(r=>r.status!=="erledigt").sort((a,b)=>(a.due_on||"9999").localeCompare(b.due_on||"9999"));
  const meetings=(deal.meetings||[]).filter(m=>m.status==="geplant");
  const next=reminders[0];
  return <div className="sales-preview">
    {next && <div className="sales-preview__next"><div><strong>{next.title}</strong><span className={next.due_on<today?"sales-activity__due":""}>{day(next.due_on)}{next.due_on<today?" · Überfällig":""}</span></div>
      <form method="post" action={`/aufgaben/${next.id}`} className="platform-action"><input type="hidden" name="status" value="erledigt"/><input type="hidden" name="redirect_to" value={`/sales#deal-${deal.id}`}/><button type="submit" aria-label="Erledigt" title="Erinnerung erledigen"><SalesIcon name="check" /></button></form></div>}
    <button type="button" className="sales-preview__open" aria-label={`${reminders.length} offene Erinnerungen · ${meetings.length} Meetings`} title="Erinnerungen und Meetings öffnen" onClick={onOpen}><span><SalesIcon name="bell" />{reminders.length}</span><span><SalesIcon name="calendar" />{meetings.length}</span></button>
  </div>;
}
