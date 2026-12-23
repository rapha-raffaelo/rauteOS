import React, {useEffect, useState} from 'react';
const iso = date => `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`;
function selectedRange(from, to, today) {
  if (!from && !to) return {days: [], error: ''};
  const valid = value => /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(new Date(value+'T12:00:00').getTime()) && iso(new Date(value+'T12:00:00')) === value;
  if (!valid(from) || !valid(to) || from > to || to > today) {
    return {days: [], error: 'Bitte einen gültigen Zeitraum bis heute wählen'};
  }
  const days = [], cursor = new Date(from+'T12:00:00');
  while (iso(cursor) <= to && days.length <= 90) {
    days.push(iso(cursor));
    cursor.setDate(cursor.getDate()+1);
  }
  return days.length > 90 ? {days: [], error: 'Bitte höchstens 90 Tage auswählen'} : {days, error: ''};
}
// Each term on its own: the name or any one keyword is a hit. Quoting them all
// side by side asked Google for pages that carry every keyword at once, which
// on most days is none.
function googleLink(client, pref, days) {
  const terms = [...(pref.company ? [client.name] : []), ...pref.keywords].map(term => `"${term}"`);
  const range = days.length ? [`after:${days[0]}`, `before:${iso(new Date(new Date(days[days.length - 1] + 'T12:00:00').getTime() + 86400000))}`] : [];
  return 'https://www.google.com/search?q=' + encodeURIComponent([terms.length > 1 ? `(${terms.join(' OR ')})` : terms.join(''), ...range].join(' ').trim());
}
export function MediaReload({data:d}) {
 const today=iso(new Date());
 const clients=d.clients.filter(c=>c.active && !c.is_competitor);
 const [bounds,setBounds]=useState({from:today,to:today});
 const [anchor,setAnchor]=useState(null);
 const {from,to}=bounds;
 const {days,error:rangeError}=selectedRange(from,to,today);
 const [month,setMonth]=useState(new Date());
 const [selected,setSelected]=useState(clients.map(c=>c.id));
 const [prefs,setPrefs]=useState(Object.fromEntries(clients.map(c=>[c.id,{company:d.reload_preferences?.[c.id]?.company ?? true, keywords:(d.reload_preferences?.[c.id]?.keywords || c.keywords || []).filter(k=>(c.keywords || []).includes(k))}])));
 const [status,setStatus]=useState(d.reload_status);
 const [busy,setBusy]=useState(!!d.run_active);
 const [error,setError]=useState('');
 useEffect(()=>{
  if(!busy)return;
  const id=setInterval(async()=>{try{const r=await fetch('/settings/reload/status');if(r.ok){const data=await r.json();setStatus(data.status);setBusy(data.active);}}catch{}},3000);
  return ()=>clearInterval(id);
 },[busy]);
 const change=(id,patch)=>setPrefs(p=>({...p,[id]:{...p[id],...patch}}));
 function selectDay(day){
  setError('');
  if(anchor===null){setBounds({from:day,to:day});setAnchor(day);}
  else {setBounds({from:day<anchor?day:anchor,to:day<anchor?anchor:day});setAnchor(null);}
 }
 function changeBound(key,value){
  const next={...bounds,[key]:value};
  setBounds(next);setAnchor(null);setError('');
  if(selectedRange(next.from,next.to,today).days.length) setMonth(new Date(value+'T12:00:00'));
 }
 function reset(value){
  setBounds({from:value,to:value});setAnchor(null);setError('');
  if(value) setMonth(new Date(value+'T12:00:00'));
 }
 const first=new Date(month.getFullYear(),month.getMonth(),1);
 const offset=(first.getDay()+6)%7,count=new Date(month.getFullYear(),month.getMonth()+1,0).getDate();
 return <section id="media-reload" className="media-reload">
  <p>Unternehmensmeldungen und Suchbegriffe über Google News für ausgewählte Tage nachladen</p>
  <form method="post" action="/settings/reload" onSubmit={e=>{if(!days.length||!selected.length){e.preventDefault();setError('Bitte Tage und Kunden auswählen');}}}>
   <input type="hidden" name="choices" value={JSON.stringify(selected.map(id=>({id,...prefs[id]})))}/>
   {days.map(day=><input type="hidden" key={day} name="days" value={day}/>)}
   <div className="media-reload-grid">
    <div className="media-reload-calendar" aria-label="Zeitraum für den Nachlauf">
     <div className="media-calendar-head"><button type="button" aria-label="Vorheriger Monat" onClick={()=>setMonth(new Date(month.getFullYear(),month.getMonth()-1,1))}>←</button><strong>{month.toLocaleDateString('de-DE',{month:'long',year:'numeric'})}</strong><button type="button" aria-label="Nächster Monat" onClick={()=>setMonth(new Date(month.getFullYear(),month.getMonth()+1,1))}>→</button></div>
     <div className="media-calendar-days">{['Mo','Di','Mi','Do','Fr','Sa','So'].map(x=><span key={x}>{x}</span>)}{Array.from({length:offset},(_,i)=><span key={'blank'+i}/>)}{Array.from({length:count},(_,i)=>{const day=iso(new Date(month.getFullYear(),month.getMonth(),i+1));return <button type="button" key={day} aria-label={day} aria-pressed={days.includes(day)} disabled={day>today} onClick={()=>selectDay(day)}>{i+1}</button>;})}</div>
     <p role="status">{anchor===null?'Im Kalender zuerst den Anfang, dann das Ende wählen.':'Anfang gewählt. Jetzt das Ende der Zeitspanne wählen.'}</p>
     <p>{days.length} von maximal 90 Tagen ausgewählt</p>
     <button type="button" className="btn btn--quiet" onClick={()=>reset(today)}>Heute</button><button type="button" className="btn btn--quiet" onClick={()=>reset('')}>Auswahl leeren</button>
     <div className="media-range"><label>Von<input type="date" max={today} value={from} onChange={e=>changeBound('from',e.target.value)}/></label><label>Bis<input type="date" max={today} value={to} onChange={e=>changeBound('to',e.target.value)}/></label></div>
    </div>
    <div>
     <details className="media-client-picker"><summary>Kunden auswählen · {selected.length} von {clients.length}</summary><button type="button" className="btn btn--quiet" onClick={()=>setSelected(clients.map(c=>c.id))}>Alle auswählen</button><button type="button" className="btn btn--quiet" onClick={()=>setSelected([])}>Alle abwählen</button>{clients.map(c=><label key={c.id}><input type="checkbox" checked={selected.includes(c.id)} onChange={e=>setSelected(p=>e.target.checked?[...p,c.id]:p.filter(id=>id!==c.id))}/>{c.name}</label>)}</details>
     {clients.filter(c=>selected.includes(c.id)).map(c=><details key={c.id} className="media-client-config"><summary>{c.name} · Suche anpassen</summary><label><input type="checkbox" checked={prefs[c.id].company} onChange={e=>change(c.id,{company:e.target.checked})}/>Unternehmensname und Aliasse</label><p>Suchbegriffe aus dem Kundenprofil</p>{(c.keywords || []).map(keyword=><label key={keyword}><input type="checkbox" checked={prefs[c.id].keywords.includes(keyword)} onChange={e=>change(c.id,{keywords:e.target.checked?[...prefs[c.id].keywords,keyword]:prefs[c.id].keywords.filter(k=>k!==keyword)})}/>{keyword}</label>)}<a href={`/client/${c.id}/twin`}>Suchbegriffe im Profil bearbeiten →</a><p><a target="_blank" rel="noreferrer" href={googleLink(c, prefs[c.id], days)}>Auch direkt bei Google ansehen ↗</a></p></details>)}
    </div>
   </div>
   {(rangeError||error)&&<p role="alert">{rangeError||error}</p>}
   <button type="submit" className="btn btn--go" disabled={busy || !selected.length || !days.length}>{busy?'Lauf aktiv…':'Auswahl nachladen'}</button>
  </form>
  <p>Die Suchauswahl wird pro Kunde gespeichert. Nur Artikel mit einem Veröffentlichungsdatum an den ausgewählten Tagen werden übernommen; vorhandene Artikel werden nicht doppelt gespeichert.</p>
  {status&&<div role="status"><strong>{busy?'Nachlauf läuft':status.state==='done'?'Nachlauf abgeschlossen':status.state==='partial'?'Nachlauf mit Fehlern abgeschlossen':status.state==='failed'?'Nachlauf fehlgeschlagen':'Nachlauf unterbrochen'}</strong>{status.results?.map((r,i)=><p key={i}>{r.client} · {r.day}: {r.found} Treffer, {r.stored} neue Artikel{r.errors?.length>0&&` · ${r.errors.join('; ')}`}</p>)}</div>}
 </section>;
}
