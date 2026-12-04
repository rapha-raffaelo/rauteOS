import React from 'react';
import {ClientTitle} from './ClientLogo.jsx';
import './communication.css';

const statusNames={draft:'Entwurf',active:'Aktiviert',closed:'Abgeschlossen'};
const eventNames={idea_developed:'Thema entwickelt',activated:'Thema aktiviert',choices_saved:'Auswahl gespeichert',text_created:'Text erstellt',text_checked:'Aussagen geprüft',text_edited:'Text bearbeitet'};
const formatNames={kundenmail:'Kundenmail',pitch:'Pitch',statement:'Statement',pressemitteilung:'Pressemitteilung',linkedin:'LinkedIn',qa:'Q&A'};
// An opportunity can be months old, so its date names the year when it is not this one.
const longDate=value=>{const d=new Date(value);return d.toLocaleDateString('de-DE',{day:'numeric',month:'long',...(d.getFullYear()===new Date().getFullYear()?{}:{year:'numeric'})});};
const date=value=>value?new Date(value).toLocaleDateString('de-DE',{day:'2-digit',month:'short'}):'';

export function ClientOverview({data,clientId}){
 const base=`/client/${clientId}`;
 const summary=data.summary;
 const twin=summary?.twin;
 const opportunities=data.opportunities||[];
 const texts=(data.texts||[]).slice(0,4);
 const parts=twin?.parts||{};
 const part=(label,p,note)=>p&&<div className="co-part"><div><span>{label}</span><strong>{p.filled}<small> / {p.total} {note}</small></strong></div><div className="co-bar"><span style={{width:`${p.total?Math.round(100*p.filled/p.total):0}%`}}/></div></div>;
 const open=[parts.R&&parts.R.total-parts.R.filled&&`${parts.R.total-parts.R.filled} Recherche-Themen ohne Angabe`,
  parts.Q&&parts.Q.total-parts.Q.filled&&`${parts.Q.total-parts.Q.filled} Kundenfragen offen`].filter(Boolean);
 const company=data.company||{};
 const steps=data.next_steps||[];
 const running=opportunities.filter(o=>o.status!=='closed');
 const topicHref=o=>`${base}/${o.status==='active'?'assets':'themen'}?${new URLSearchParams({kind:o.context_kind,context:o.context_id,...(o.status==='active'?{}:{step:'anlass'})})}`;
 const quarter=summary?.actions_quarter;
 const promised=summary?.promised_quarter;
 const bar=(label,value,of)=><div className="co-deliv" key={label}><span>{label}</span><span className="co-bar"><span style={{width:`${of?Math.min(100,Math.round(100*value/of)):0}%`}}/></span><strong>{value}{of!=null?`/${of}`:''}</strong></div>;
 const impact=[['Veröffentlichungen',data.released_texts?.length??0],['Berichte',data.released_reports?.length??0],['Offene Chancen',summary?.opportunities??0],['Profil',twin?`${twin.percent} %`:'–']];
 const stepNames={aufgabe:'Aufgabe',kundenfreigabe:'Kundenfreigabe',freigabe:'Freigabe',impuls:'Thema',profil:'Profil'};
 return <section className="client-overview">
  <header className="co-header"><div><p className="co-eyebrow">CLIENT WORKSPACE</p><h1><ClientTitle client={data.client}/></h1><p className="co-subtitle">{company.legal_name&&<>Unternehmen dahinter: {company.legal_name}{company.tags?.length?' · ':''}</>}{company.tags?.length?company.tags.join(' · '):company.legal_name?'':'Chancen, Wissen und Ergebnisse für dieses Mandat.'}</p></div>
   <div className="co-actions"><a className="btn btn--ghost" href={`/ask?client_id=${clientId}`}>Zu {data.client.name} fragen</a><a className="btn btn--go" href={`${base}/themen?develop=1`}>+ Eigenes Thema</a></div></header>
  <div className="co-layout"><div className="co-main">
   <News news={data.today_news} base={base}/>
   <section className="co-panel co-company"><header className="co-panel-head"><h2>Das Unternehmen</h2><span className="badge">Client Intelligence</span></header>
    <div className="co-company-body">
     {company.description?<p className="co-desc">{company.description}</p>:<p className="co-quiet">Noch keine Unternehmensbeschreibung recherchiert. <a href={`${base}/twin`}>Im Profil ergänzen →</a></p>}
     <p className="co-eyebrow">ZENTRALES GESCHÄFTSZIEL</p>
     {company.goal?<p className="co-goal">{company.goal}</p>:<p className="co-quiet">Hat der Kunde noch nicht beantwortet (Kundenfrage 2). <a href={`${base}/twin`}>Zum Fragebogen →</a></p>}
     {!!company.tags?.length&&<div className="co-tags">{company.tags.map(t=><span className="badge" key={t}>{t}</span>)}</div>}
    </div></section>
   <section className="co-panel"><header className="co-panel-head"><h2>Laufende Themen <span className="co-count">{running.length}</span></h2><a href={`${base}/themen`}>Alle Themen →</a></header>
    <div className="co-opportunities">{running.length?running.slice(0,6).map(o=><a className="co-opportunity" key={`${o.context_kind}-${o.context_id}`} href={topicHref(o)}><div className="co-card-meta"><span>{o.context_kind==='detected'?'Anlass aus dem Radar':'Themenvorschlag'}{o.created_at&&<> · <time dateTime={o.created_at}>{longDate(o.created_at)}</time></>}</span><span className={`co-status co-status--${o.status}`}>{statusNames[o.status]||o.status}</span></div><h3>{o.title}</h3><span>{o.status==='active'?'Zu den Assets →':'Thema erkunden →'}</span></a>):<div className="co-empty"><span className="co-empty-icon" aria-hidden="true">↗</span><h3>Raum für die nächste gute Idee</h3><p>Entwickle ein Thema aus dem Profil und aktueller Recherche.</p><a href={`${base}/themen`}>Themen erkunden →</a></div>}</div>
   </section>
   <section className="co-panel"><header className="co-panel-head"><h2>Aktuelle Texte</h2></header>
    {texts.length?<div className="co-texts">{texts.map(t=><a className="co-text" key={`${t.type}-${t.id}`} href={t.href}><span className="co-document" aria-hidden="true">≡</span><div><small>{t.format_name||formatNames[t.format]||t.format} · {date(t.generated_at)}</small><h3>{t.title||'Ohne Titel'}</h3></div><span className="co-status">{t.released_at?'Freigegeben':'Entwurf'}</span><span aria-hidden="true">↗</span></a>)}</div>:<div className="co-empty co-empty--text"><span className="co-empty-icon" aria-hidden="true">≡</span><div><h3>Noch keine Texte erstellt</h3><p>Erkunde ein Thema und entwickle einen Blickwinkel. Nach der Aktivierung kannst du dazu Assets erstellen. Deine Entwürfe erscheinen anschließend hier.</p><a href={`${base}/themen`}>Zu den Themen →</a></div></div>}
   </section>
  </div><aside className="co-aside">
   <section className="co-panel co-delivery"><header className="co-panel-head"><h2>Leistungen · Quartal</h2><a href={`${base}/actions`}>Nachweis →</a></header>
    <div className="co-delivery-body">{quarter?<>{bar('Actions gesamt',quarter.total,promised)}{bar('Aus RauteOS',quarter.released,promised)}{bar('Nachgetragen',quarter.logged,promised)}</>:<p className="co-quiet">Noch keine Leistungen erfasst.</p>}
     {promised==null&&<p className="co-quiet">Noch keine Zusage hinterlegt.</p>}</div></section>
   <section className="co-panel"><header className="co-panel-head"><h2>Monitoring im Überblick</h2><a href={`${base}/ki`}>KI-Sichtbarkeit ansehen →</a></header>
    <div className="co-impact">{impact.map(([label,value])=><div className="co-tile" key={label}><small>{label}</small><strong>{value}</strong></div>)}</div></section>
   <section className="co-panel co-steps"><header className="co-panel-head"><h2>Nächste Schritte</h2></header>
    {steps.length?<div className="co-step-list">{steps.map((d,i)=><a className="co-step" href={d.href} key={`${d.href}-${i}`}><span className="co-step-box" aria-hidden="true"/><div><h3>{d.title}</h3><small>{d.detail||stepNames[d.kind]}</small></div><span className="badge">{stepNames[d.kind]||d.kind}</span></a>)}</div>:<p className="co-quiet">Gerade wartet nichts auf eine Entscheidung.</p>}</section>
   <section className="co-panel co-twin"><p className="co-eyebrow">WISSENSBASIS</p><h2>Profil</h2>
    {twin?<div className="co-twin-body"><div className="co-ring" style={{'--p':twin.percent}} role="progressbar" aria-label="Vollständigkeit des Profils" aria-valuenow={twin.percent} aria-valuemin={0} aria-valuemax={100}><strong>{twin.percent} %</strong><span>vollständig</span></div>
     <div className="co-parts">{part('Steckbrief',parts.R,'recherchiert')}{part('Fragebogen',parts.Q,'beantwortet')}</div></div>:<p>Für dieses Mandat liegt noch keine Zusammenfassung vor.</p>}
    {open.length>0&&<div className="co-gap"><h3>Profil vervollständigen</h3><ul>{open.map(g=><li key={g}>{g}</li>)}</ul></div>}
    <a className="btn" href={`${base}/twin`}>Profil bearbeiten <span aria-hidden="true">→</span></a></section>
   <section className="co-panel co-activity"><header className="co-panel-head"><h2>Letzte Aktivität</h2>{data.activity?.length>4&&<a href={`${base}/actions`}>Alle →</a>}</header>{data.activity?.length?<ol>{data.activity.slice(0,4).map(e=><li key={e.id}><span className="co-activity-dot" aria-hidden="true"/><div><a href={e.href}>{eventNames[e.kind]||e.kind}</a><small>{date(e.happened_at)}{e.actor&&` · ${e.actor}`}</small></div></li>)}</ol>:<p className="co-quiet">Noch keine Arbeitsschritte erfasst. Entwicklung und Textarbeit werden hier sichtbar.</p>}</section>
  </aside></div>
 </section>;
}

const clock=value=>new Date(value).toLocaleTimeString('de-DE',{hour:'2-digit',minute:'2-digit',timeZone:'Europe/Berlin'});
const day=value=>new Date(value).toLocaleDateString('de-DE',{day:'2-digit',month:'2-digit',timeZone:'Europe/Berlin'});
const weight=score=>score>=7?'high':score>=4?'mid':'low';
const cap=text=>text?text[0].toUpperCase()+text.slice(1):text;

// The client's newest coverage, as the archive (Monitoring · News) shows it.
// Today first; a quiet day is topped up with the latest earlier articles.
function News({news,base}){
 const today=news?.items||[];
 const earlier=(news?.earlier||[]).slice(0,Math.max(0,5-today.length));
 const back=`${base}/overview#kundennews`;
 const row=(item,dated)=><article className="co-news-item" key={item.id}>
  <div className="co-card-meta"><span>{dated?`${day(item.published_at)} · `:''}{clock(item.published_at)} · {item.source}{item.category&&<span className="co-news-cat"> {cap(item.category)}</span>}</span>
   <span className="co-news-side">{item.important&&<span className="tag tag--alert">Alert</span>}{item.importance!=null&&<span className={`co-score co-score--${weight(item.importance)}`} title="Wichtigkeit für diesen Mandanten, 0–10">{item.importance}/10</span>}</span></div>
  <h3><a href={/^https?:\/\//i.test(item.url)?item.url:undefined} target="_blank" rel="noreferrer">{item.title} ↗</a></h3>
  {item.summary&&<p>{item.summary}</p>}
  {item.analysis_id&&<form method="post" action={`/coverage/${item.analysis_id}/dismiss`} className="co-news-dismiss"><input type="hidden" name="redirect_to" value={back}/><button type="submit" className="btn btn--quiet">nicht relevant</button></form>}
 </article>;
 return <section className="co-panel co-news" id="kundennews"><header className="co-panel-head"><h2>Kundennews <span className="co-count">{news?.total??0} heute</span></h2><a href={`${base}/medien`}>Alle Medien →</a></header>
  {today.map(item=>row(item,false))}
  {!today.length&&<p className="co-quiet">Heute wurden noch keine relevanten Kundenmeldungen erfasst.{earlier.length?' Zuletzt berichtet:':''}</p>}
  {earlier.length>0&&today.length>0&&<p className="co-news-sep">Zuvor</p>}
  {earlier.map(item=>row(item,true))}
 </section>;
}
