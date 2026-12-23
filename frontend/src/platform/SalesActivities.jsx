import React, { useState } from "react";
import { Action, Field, t } from "./shared.jsx";
import { SalesDateField, SalesMeetingDate } from "./SalesDateField.jsx";

const date = (value) => value ? value.slice(0, 10).split("-").reverse().join(".") : "";
const labels = { geplant: "Geplant", erledigt: "Durchgeführt", abgesagt: "Abgesagt" };

export function SalesActivities({ deal, data, initialKind = null }) {
  const draft = data.activity_draft?.deal_id === deal.id ? data.activity_draft : null;
  const [editor, setEditor] = useState(draft ? { kind: draft.kind, id: draft.id, ...draft.values } : initialKind ? {kind: initialKind} : null);
  const reminders = deal.reminders || [];
  const meetings = deal.meetings || [];
  const active = reminders.filter(r => r.status !== "erledigt");
  const [history, setHistory] = useState(false);
  const path = `/sales/${deal.id}`;
  const edit = (kind, row = {}) => setEditor({ kind, ...row });
  const reminder = editor?.kind === "reminders";
  const team = data.team || [["lucas", "Lucas"], ["raphael", "Raphael"]];
  const people = Object.fromEntries(team);
  const reminderRow = (r) => <div key={r.id} className="sales-activity">
    <strong>{r.title}</strong>
    <p>{date(r.due_on)} · {(r.assignees || []).map(k => people[k] || k).join(", ")}</p>
    {r.status !== "erledigt" && r.due_on && r.due_on <= data.today && <span className="sales-activity__due">{t(r.due_on < data.today ? "Überfällig" : "Heute fällig")}</span>}
    {r.note && <p className="wl-note">{r.note}</p>}
    <div className="wl-acts">
      <Action action={`/aufgaben/${r.id}`} label={r.status === "erledigt" ? "Wieder öffnen" : "Erledigt"} values={{ status: r.status === "erledigt" ? "offen" : "erledigt", redirect_to: `/sales#deal-${deal.id}` }} />
      <button type="button" className="btn btn--quiet" onClick={() => edit("reminders", r)}>{t("Erinnerung bearbeiten")}</button>
    </div>
  </div>;
  return <section className="sales-activities" aria-label={`${t("Erinnerungen und Meetings")} · ${deal.company}`}>
    <div className="wl-acts">
      <button type="button" className="btn btn--quiet" onClick={() => edit("reminders")}>{t("+ Erinnerung")}</button>
      <button type="button" className="btn btn--quiet" onClick={() => edit("meetings")}>{t("+ Meeting")}</button>
    </div>
    {!editor && <>
    {active.map(reminderRow)}
    {meetings.filter(m => m.status === "geplant").map(m => <div key={m.id} className="sales-activity">
      <strong>{m.title}</strong><p>{date(m.starts_at)} · {m.starts_at.slice(11, 16)} ({t("Zürich")}) · {t(labels[m.status])}</p>
      {m.participants && <p>{m.participants}</p>}{m.location && <p>{m.location}</p>}
      {m.note && <p className="wl-note">{m.note}</p>}
      <div className="wl-acts"><Action action={`${path}/meetings/${m.id}`} label="Durchgeführt" values={{title:m.title,starts_at:m.starts_at,participants:m.participants||"",location:m.location||"",note:m.note||"",status:"erledigt"}} />
      <button type="button" className="btn btn--quiet" onClick={() => edit("meetings", m)}>{t("Meeting bearbeiten")}</button></div>
    </div>)}
    {(reminders.length > active.length || meetings.some(m => m.status !== "geplant")) && <>
      <button type="button" className="btn btn--quiet" aria-expanded={history} onClick={() => setHistory(!history)}>{t(history ? "Verlauf ausblenden" : "Verlauf anzeigen")}</button>
      {history && <div>{reminders.filter(r => r.status === "erledigt").map(reminderRow)}
        {meetings.filter(m => m.status !== "geplant").map(m => <div key={m.id} className="sales-activity">
          <strong>{m.title}</strong><p>{date(m.starts_at)} · {m.starts_at.slice(11, 16)} ({t("Zürich")}) · {t(labels[m.status])}</p>
          {m.participants && <p>{m.participants}</p>}{m.location && <p>{m.location}</p>}
          {m.note && <p className="wl-note">{m.note}</p>}
          <button type="button" className="btn btn--quiet" onClick={() => edit("meetings", m)}>{t("Meeting bearbeiten")}</button>
        </div>)}
      </div>}
    </>}
    </>}
    {editor && <div key={`${editor.kind}-${editor.id || "new"}`}>
      <form method="post" action={`${path}/${editor.kind}${editor.id ? `/${editor.id}` : ""}`} className="wl-form">
        <h4>{t(reminder ? "Erinnerung" : "Meeting")}</h4>
        <div className="wl-form__grid">
          <Field name="title" label="Titel" value={editor.title} required maxLength={200} />
          {reminder ? <>
            <SalesDateField name="due_on" label="Fällig am" value={editor.due_on} required />
            <fieldset className="sales-assignees"><legend>{t("Zuständig")}</legend>{team.map(([key, name]) => <label key={key}>
              <input type="checkbox" name="assignees" value={key} defaultChecked={(editor.assignees || [data.me || "lucas"]).includes(key)} /> {name}
            </label>)}</fieldset>
            <Field name="status" label="Status" value={editor.status || "offen"} options={[["offen", "Offen"], ["in_arbeit", "In Arbeit"], ["review", "Review"], ["erledigt", "Erledigt"]]} />
            <input type="hidden" name="priority" value={editor.priority || "mittel"} />
            <input type="hidden" name="owner" value={editor.owner || ""} />
          </> : <>
            <SalesMeetingDate value={editor.starts_at} />
            <Field name="participants" label="Teilnehmer" value={editor.participants} maxLength={300} />
            <Field name="location" label="Ort / Meeting-Link" value={editor.location} maxLength={300} />
            <Field name="status" label="Status" value={editor.status || "geplant"} options={Object.entries(labels)} />
          </>}
          <Field name="note" label={reminder ? "Notiz" : "Gesprächsnotizen / Ergebnis"} type="textarea" value={editor.note} rows={3} maxLength={5000} />
        </div>
        <div className="wl-form__acts"><button type="submit" className="btn btn--go">{t("Speichern")}</button><button type="button" className="btn btn--quiet" onClick={() => setEditor(null)}>{t("Abbrechen")}</button></div>
      </form>
      {editor.id && <Action action={`${path}/${editor.kind}/${editor.id}/delete`} label={reminder ? "Erinnerung löschen" : "Meeting löschen"} className="wl-del" />}
    </div>}
  </section>;
}
