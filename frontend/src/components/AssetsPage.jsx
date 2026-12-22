import React,{useCallback,useEffect,useId,useRef,useState} from 'react';
import {useAssetInstruction} from '../asset-instruction.js';
import {useAssetRunData} from '../asset-run-data.js';
import {setTopicActive} from '../topic-actions.js';
import {PageHeading} from './PageHeading.jsx';
import {journalistRequest as request} from '../journalists-api.js';
import {BriefingDialog} from './BriefingDialog.jsx';
import {EvidenceReview} from './ActivationPanel.jsx';
import {AssetTopicContext,assetTopicIds} from './AssetTopicPicker.jsx';
import {copyAsset} from '../asset-clipboard.js';
import {DriveStatus} from './DriveStatus.jsx';

// Spec 12: an activated Thema is written here. RAUTE drafts each asset from
// Thema, pitch and profile; approval and delivery continue in the topic workflow.
export const KINDS=[['kundenmail','Kundenmail','Abstimmung mit dem Kunden'],['statement','Statement','Zitierfähige Position'],
 ['pressemitteilung','Pressemitteilung','Mit Kunden-Logo'],['gastbeitrag','Gastbeitrag','Für ein Fachmedium'],
 ['pitch','Pitch','An eine:n Journalist:in'],['linkedin','LinkedIn-Post','Für Profil oder Unternehmensseite'],
 ['interviewangebot','Interviewangebot','Mit konkretem Gesprächsanlass'],['interview_briefing','Gesprächsbriefing','Vorbereitung für die Sprecherperson'],['custom','Custom','Eigene Vorgabe, eigenes Format']];
const LABEL=Object.fromEntries(KINDS.map(([k,l])=>[k,l]));
const NEEDS_CONTACT=new Set(['pitch','interviewangebot','interview_briefing']);

export function WritingProgress({kind,operation='generate',onDismiss,error,failed=false,briefing=false}){
 const dialog=useRef(null);
 const checking=operation==='check';
 useEffect(()=>{const element=dialog.current;element.showModal();return()=>{if(element.open)element.close();};},[]);
 return <dialog ref={dialog} className="asset-writing-dialog" aria-labelledby="asset-writing-title" aria-describedby="asset-writing-description"
  onCancel={event=>{event.preventDefault();onDismiss();}}>
  <div className="asset-writing-symbol" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M20 7v5h-5M4 17v-5h5"/><path d="M6.1 6.1A8 8 0 0 1 20 12M4 12a8 8 0 0 0 13.9 5.9"/></svg></div>
  <h2 id="asset-writing-title">{failed?(checking?'Prüfung konnte nicht gestartet werden':'Asset konnte nicht gestartet werden'):checking?'Aussagen werden geprüft…':briefing?'RAUTE prüft dein Briefing…':`RAUTE schreibt ${LABEL[kind]||'deinen Entwurf'}…`}</h2>
  <p id="asset-writing-description">{failed?'Bitte prüfe den folgenden Hinweis und versuche es erneut.':checking?'RAUTE gleicht die gespeicherte Fassung mit den Quellen und dem Kundenprofil ab. Dein Text bleibt unverändert.':briefing?'RAUTE prüft, ob wesentliche Angaben fehlen oder Rückfragen zum Guide und zur geplanten Aktion nötig sind.':'Dein Entwurf entsteht aus Thema, Pitch und Kundenprofil.'}</p>
  {!failed&&<div className="asset-writing-progress" role="progressbar" aria-label={checking?'Aussagen werden geprüft':briefing?'Briefing wird geprüft':'Entwurf wird erstellt'}><span/></div>}
  {error&&<p role="alert">{error}</p>}
  <button type="button" className="btn btn--quiet" onClick={onDismiss}>{failed?'Schließen':'Im Hintergrund weiterarbeiten'}</button>
 </dialog>;
}

// Export one asset or a whole Thema as Word or PDF. Only a released asset goes
// into the mandate's Drive folder under "5. Mandaten", as a Google Doc the
// client can comment on; a Thema stays in RauteOS (drive=null), a draft says why
// it cannot go yet (drive=false).
export function ExportBox({base,label='Exportieren',logo='keiner',drive=null,onDrive}){
 const [open,setOpen]=useState(false),[format,setFormat]=useState('docx'),[busy,setBusy]=useState(false),[result,setResult]=useState(null),[error,setError]=useState('');
 async function toDrive(){setBusy(true);setError('');setResult(null);
  try{const answer=await request(base.replace('/api/v1/','')+'/drive',{method:'POST',body:JSON.stringify({format,logo})});setResult(answer);onDrive?.(answer.drive);}
  catch(e){setError(e.message);}finally{setBusy(false);}}
 return <div className="asset-export">
  <button type="button" className="btn btn--quiet" aria-expanded={open} onClick={()=>setOpen(!open)}>{label}</button>
  {open&&<div className="asset-export__panel" role="group" aria-label={label}>
   <fieldset><legend>Format</legend>
    <label><input type="radio" name={`fmt-${base}`} checked={format==='docx'} onChange={()=>setFormat('docx')}/> Word (.docx)</label>
    <label><input type="radio" name={`fmt-${base}`} checked={format==='pdf'} onChange={()=>setFormat('pdf')}/> PDF</label>
   </fieldset>
   <div className="asset-export__acts">
    <a className="btn btn--quiet" href={`${base}/export.${format}${logo!=='keiner'?`?logo=${logo}`:''}`} download>Herunterladen</a>
    {drive===true&&<button type="button" className="btn" disabled={busy} onClick={toDrive}>{busy?'Wird abgelegt…':'In Drive ablegen'}</button>}
   </div>
   {drive===false&&<p className="drive-status__muted">In Drive erst nach der Freigabe.</p>}
   {result&&<p role="status">Abgelegt in {result.folder_url?<a href={result.folder_url} target="_blank" rel="noreferrer">{result.folder}</a>:result.folder}. <a href={result.url} target="_blank" rel="noreferrer">In Drive öffnen</a></p>}
   {error&&<p className="twin-error" role="alert">{error}{/verbunden|Einstellungen/.test(error)&&<> <a href="/settings#drive">Drive verbinden</a></>}</p>}
  </div>}
 </div>;
}

// Which logo heads a document: the client's, raute+kopf's, or none. Kept per
// asset in this browser, so the choice holds when the page is opened again.
export const LOGOS=[['keiner','Ohne'],['raute','raute+kopf'],['kunde','Kunden-Logo']];
const RAUTE_LOGO='/static/brand/raute-kopf.jpg';
function storedLogo(key,fallback){try{return window.localStorage.getItem(key)||fallback;}catch{return fallback;}}
function keepLogo(key,value){try{window.localStorage.setItem(key,value);}catch{/* a blocked storage only forgets the choice */}}

// A text field that grows with its text, so the sheet reads like a page.
function Grow({className,...props}){
 const node=useRef(null);
 useEffect(()=>{const el=node.current;if(!el)return;el.style.height='auto';el.style.height=`${el.scrollHeight}px`;},[props.value]);
 return <textarea ref={node} className={className} rows={1} {...props}/>;
}

function textStatus(text,{dirty=false,readOnly=false}={}){
 if(dirty)return 'Ungespeicherte Änderungen';
 if(text.released_at)return text.type==='outreach'?'Versendet':'Freigegeben';
 if(text.approval?.stale)return 'Freigabe erneuern';
 if(text.approval?.status==='approved')return 'Freigegeben';
 if(text.approval?.status==='waiting')return 'Kundenfreigabe offen';
 if(text.approval?.status==='changes')return 'Änderungen gewünscht';
 return readOnly?'Abgeschlossen':'Entwurf';
}
const discardChanges=()=>window.confirm('Du hast ungespeicherte Änderungen am Asset. Änderungen verwerfen und wechseln?');

export function AssetSources({items=[],title='Quellen zum Thema',empty='Keine Quellen zu diesem Thema hinterlegt.'}){
 const seen=new Set();
 const sources=items.filter(source=>{
  if(!source || typeof source!=='object')return false;
  const key=source.url||source.title;
  if(!key||seen.has(key))return false;
  seen.add(key);return true;
 });
 function sourceItem(source,index){
  let url;
  try {const parsed=new URL(source.url);if(['https:','http:'].includes(parsed.protocol))url=parsed.href;}catch{/* A missing link is shown as text. */}
  const date=source.published_at?new Date(source.published_at):null;
  const label=source.title||source.source||url||'Quelle ohne Titel';
  return <li key={source.url||index}>{url?<a href={url} target="_blank" rel="noreferrer">{label}</a>:<span>{label}</span>}
   <small>{[source.source,date&&!Number.isNaN(date.getTime())?date.toLocaleDateString('de-DE'):null,!url?'Kein Original-Link hinterlegt':null].filter(Boolean).join(' · ')}</small></li>;
 }
 return <section className="asset-sources" aria-label={title}>
  <h3>{title}{sources.length>0&&<span> {sources.length}</span>}</h3>
  {sources.length?<><ul>{sources.slice(0,3).map(sourceItem)}</ul>{sources.length>3&&<details><summary>Weitere {sources.length-3} Quellen</summary><ul>{sources.slice(3).map(sourceItem)}</ul></details>}</>:<p>{empty}</p>}
 </section>;
}

export function Editor({text,path,onSaved,exportBase,onCheck,checking=false,busy=false,client={},readOnly=false,onDirtyChange,workflowHref}){
 const logoImage=useRef(null);
 const [title,setTitle]=useState(text.title),[body,setBody]=useState(text.body);
 const [error,setError]=useState(''),[notice,setNotice]=useState(''),[saving,setSaving]=useState(false),[copying,setCopying]=useState(false);
 const [driveDoc,setDriveDoc]=useState(null);
 const logoKey=`asset-logo:${text.type}-${text.id}`;
 const [logo,setLogo]=useState(()=>storedLogo(logoKey,text.kind==='pressemitteilung'?(client.logo?'kunde':'raute'):'keiner'));
 const dirty=title!==text.title||body!==text.body;
 useEffect(()=>{onDirtyChange?.(dirty);return()=>onDirtyChange?.(false);},[dirty,onDirtyChange]);
 useEffect(()=>{if(!dirty)return;const warn=event=>{event.preventDefault();event.returnValue='';};window.addEventListener('beforeunload',warn);return()=>window.removeEventListener('beforeunload',warn);},[dirty]);
 const released=Boolean(text.released_at),locked=released||readOnly;
 const status=textStatus(text,{dirty,readOnly});
 const label=LABEL[text.kind]||text.kind_label||text.kind;
 async function save(){setSaving(true);setError('');setNotice('');try{onSaved(await request(`${path}/${text.type}/${text.id}`,{method:'PUT',body:JSON.stringify({digest:text.digest,title,body})}));setNotice('Gespeichert.');}catch(e){setError(e.message);}finally{setSaving(false);}}
 async function changeStage(stage){setError('');try{onSaved(await request(`${path}/${text.type}/${text.id}/stage`,{method:'PUT',body:JSON.stringify({stage})}));}catch(e){setError(e.message);}}
 async function copy(){setCopying(true);setNotice('');try{
  const result=await copyAsset({title,body,logoSrc,logoAlt:logo==='kunde'?`Logo ${client.name||''}`:'raute+kopf',logoSize:{width:logoImage.current?.naturalWidth,height:logoImage.current?.naturalHeight}});
  setNotice(result.withLogo?'Text mit Logo kopiert.':logo!=='keiner'?'Text kopiert. Das Logo konnte nicht mitkopiert werden. Nutze dafür den Word- oder PDF-Export.':result.rich?'Formatierter Text kopiert.':'Text kopiert.');
 }catch{setNotice('Kopieren nicht möglich. Bitte den Text im Feld markieren und kopieren.');}finally{setCopying(false);}}
 function pickLogo(value){setLogo(value);keepLogo(logoKey,value);}
 const logoSrc=logo==='kunde'?client.logo:logo==='raute'?RAUTE_LOGO:'';
 return <article className="asset-editor" aria-label={`${label} bearbeiten`}>
  <header className="asset-editor__bar">
   <div><h2>{label}</h2>
    <span className={`themen-tag${['Freigegeben','Versendet'].includes(status)?' themen-tag--on':' themen-tag--star'}`}>{status}</span></div>
   <div className="asset-editor__acts">
    <label className="asset-stage">Stadium <select aria-label="Stadium des Assets" value={text.stage||'offen'} disabled={saving||checking||busy} onChange={e=>changeStage(e.target.value)}><option value="offen">Offen</option><option value="in_arbeit">In Arbeit</option><option value="review">Review</option><option value="erledigt">Done</option></select></label>
    <div className="asset-logo-switch" role="group" aria-label="Logo">{LOGOS.map(([key,name])=>
     <button key={key} type="button" aria-pressed={logo===key} onClick={()=>pickLogo(key)}>{name}</button>)}</div>
    {exportBase&&<ExportBox base={exportBase} logo={logo} drive={released} onDrive={setDriveDoc}/>}
    {!locked&&onCheck&&<button type="button" className="btn btn--quiet" disabled={dirty||checking||busy} title={dirty?'Erst speichern, dann prüfen':''} onClick={()=>onCheck(text)}>{checking?'Wird geprüft…':'Aussagen prüfen'}</button>}
    <button type="button" className="btn btn--quiet" disabled={copying} onClick={copy}>{copying?'Wird kopiert…':'Kopieren'}</button>
    {workflowHref&&<a className="btn" href={workflowHref}>{text.type==='outreach'?'Zu Pitches & Versand':'Zur Freigabe'}</a>}
    <button type="button" className="btn btn--go" disabled={locked||!dirty||saving} onClick={save}>{saving?'Wird gespeichert…':'Speichern'}</button>
   </div>
  </header>
  {error&&<p className="twin-error" role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
  {exportBase&&released&&<DriveStatus base={exportBase} drive={driveDoc} setDrive={setDriveDoc}/>}
  <AssetSources items={text.evidence_sources||[]} title="Quellen zum Asset" empty="Für dieses Asset ist keine eigene Quellenliste gespeichert."/>
  <div className="asset-doc">
   <div className="asset-doc__head">
    {logo==='keiner'?<span/>:logoSrc?<img ref={logoImage} className="asset-doc__logo" src={logoSrc} alt={logo==='kunde'?`Logo ${client.name||''}`:'raute+kopf'}/>
     :<span className="asset-doc__logo-missing">Kein Kunden-Logo hinterlegt</span>}
    <span className="asset-doc__kicker">{label.toUpperCase()} · {new Date().toLocaleDateString('de-DE')}</span>
   </div>
   <Grow className="asset-doc__title" aria-label="Titel" placeholder="Titel" value={title} onChange={e=>setTitle(e.target.value)} disabled={locked}/>
   <Grow className="asset-doc__body" aria-label="Text" placeholder="Text" value={body} onChange={e=>setBody(e.target.value)} disabled={locked}/>
  </div>
  {text.quality&&<aside className="asset-editor__evidence" aria-label="Belegprüfung"><EvidenceReview text={{...text,quality_stale:text.quality_stale||dirty}}/></aside>}
 </article>;
}

function NewAsset({scope,detail,topics,defaultTopicId,running,pending=false,operation='generate',onCreate,error,allowedKinds,initialInstruction='',initialContact='',existing=0,anchorId}){
 const headingId=useId();
 const [kind,setKind]=useState(''),[contact,setContact]=useState(''),[startFailed,setStartFailed]=useState(false);
 const [instruction,setInstruction,clearInstruction]=useAssetInstruction({scope,format:kind,contact,initialInstruction,initialContact});
 const topicIds=assetTopicIds(topics,defaultTopicId);
 useEffect(()=>{if(initialContact){setContact(String(initialContact));setKind('pitch');}},[initialContact,initialInstruction]);
 const needsContact=NEEDS_CONTACT.has(kind);
 const requiresContact=needsContact&&kind!=='pitch';
 return <section className="asset-new" id={anchorId} aria-labelledby={headingId}>
  <h2 id={headingId}>{existing?'Weiteres Asset zu diesem Thema':'Neues Asset zu diesem Thema'}</h2>
  {startFailed&&<WritingProgress kind={kind} failed error={error||'Die Erstellung konnte nicht gestartet werden. Bitte erneut versuchen.'} onDismiss={()=>setStartFailed(false)}/>}
  <p>RAUTE schreibt einen Entwurf aus Thema, Pitch und Kundenprofil. Jedes Asset wird als eigener Entwurf gespeichert, auch mehrere vom selben Format. Du bearbeitest ihn direkt im Fenster.</p>
  <div className="asset-kinds" role="group" aria-label="Asset wählen">{KINDS.filter(([key])=>!allowedKinds||allowedKinds.includes(key)).map(([key,label,note])=>
   <button key={key} type="button" className={`asset-kind${key==='custom'?' asset-kind--custom':''}`} aria-pressed={kind===key} disabled={running||pending} onClick={()=>setKind(key)}>
    <strong>{label}</strong><span>{note}</span></button>)}</div>
  {kind&&<form className="asset-new__form" onSubmit={async e=>{e.preventDefault();if(!topicIds.length)return;setStartFailed(false);if(await onCreate({kind,contact_id:needsContact&&contact?Number(contact):null,instruction,topic_ids:topicIds}))clearInstruction();else setStartFailed(true);}}>
   <AssetTopicContext topics={topics} selected={topicIds}/>
   {needsContact&&<label>Journalist:in{kind==='pitch'?' (optional)':''}<select aria-label="Journalist:in" disabled={running||pending} required={requiresContact} value={contact} onChange={e=>setContact(e.target.value)}>
    <option value="">{kind==='pitch'?'Ohne Journalist:in':'Bitte wählen'}</option>{(detail.contacts||[]).filter(c=>!allowedKinds||detail.contact_ids.includes(c.id)||String(c.id)===String(initialContact)).map(c=><option key={c.id} value={c.id}>{c.name}{c.outlet?` · ${c.outlet}`:''}</option>)}</select></label>}
   <label>{kind==='custom'?'Dein Auftrag':'Zusätzlicher Auftrag (optional)'}<textarea aria-label="Auftrag" disabled={running||pending} required={kind==='custom'} value={instruction} onChange={e=>setInstruction(e.target.value)}
    placeholder={kind==='custom'?'Was soll der Text sagen, und für wen?':'Zum Beispiel: kürzer, mit Fokus auf Apotheken'}/></label>
   <button className="btn btn--go" disabled={running||pending||!topicIds.length||(requiresContact&&!contact)}>{pending?'Briefing-Klärung offen':running?(operation==='check'?'Aussagen werden geprüft…':'RAUTE schreibt…'):`${LABEL[kind]} schreiben lassen`}</button>
   {error&&!startFailed&&<p className="twin-error" role="alert">{error}</p>}
   <small>Der zusätzliche Auftrag gilt nur für diesen Entwurf.</small>
  </form>}
 </section>;
}

export function AssetsPage({clientId,params=new URLSearchParams(window.location.search)}){
 const [board,setBoard]=useState(null),[error,setError]=useState(''),[changing,setChanging]=useState(false);
 const dirty=useRef(false),trackDirty=useCallback(value=>{dirty.current=value;},[]);
 const [selected,setSelected]=useState(params.get('context')?{kind:params.get('kind')||'developed',id:Number(params.get('context'))}:null);
 useEffect(()=>{request(`clients/${clientId}/opportunities`).then(v=>{setBoard(v);
  if(!selected){const first=v.opportunities.find(r=>r.status==='active'&&!r.workflow_summary?.completed);if(first)setSelected({kind:first.context_kind,id:first.context_id});}}).catch(e=>setError(e.message));},[clientId]);
 const active=(board?.opportunities||[]).filter(r=>r.status==='active'&&!r.workflow_summary?.completed);
 function pick(row,discardConfirmed=false){if(selected?.kind===row.context_kind&&selected?.id===row.context_id)return true;if(!discardConfirmed&&dirty.current&&!discardChanges())return false;setSelected({kind:row.context_kind,id:row.context_id});history.replaceState(null,'',`?kind=${row.context_kind}&context=${row.context_id}`);return true;}
 return <section className="themen-page assets-page">
  <PageHeading eyebrow={board?.client.name} title="Assets" description="Aktivierte Themen ausarbeiten: Kundenmail, Statement, Pressemitteilung, Gastbeitrag, Pitch oder eigenes Format."/>
  {error&&<p className="twin-error" role="alert">{error}</p>}
  {!board&&!error&&<p role="status">Assets werden geladen…</p>}
  {board&&<div className="assets-layout">
   <div className="assets-themes" aria-labelledby="assets-themes-title"><h2 id="assets-themes-title">Aktivierte Themen</h2>
    <div className="assets-theme-tabs" role="tablist" aria-label="Aktivierte Themen">{active.map((row,index)=>{const chosen=selected?.kind===row.context_kind&&selected?.id===row.context_id;const key=`${row.context_kind}-${row.context_id}`;return <button type="button" role="tab" id={`theme-tab-${key}`} aria-controls={chosen?`theme-panel-${key}`:undefined} aria-selected={chosen} tabIndex={chosen?0:-1} key={key} onClick={()=>pick(row)} onKeyDown={e=>{const offset=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;if(offset||e.key==='Home'||e.key==='End'){e.preventDefault();const next=e.key==='Home'?0:e.key==='End'?active.length-1:(index+offset+active.length)%active.length;if(pick(active[next]))document.getElementById(`theme-tab-${active[next].context_kind}-${active[next].context_id}`)?.focus();}}}>
     <strong>{row.title}</strong><span>{chosen?'✓ Aktuell geöffnet':'Aktiviertes Thema'}</span></button>;})}</div>
    {!active.length&&<p className="themen-empty">Noch kein Thema aktiviert.</p>}
    <a href={`/client/${clientId}/themen`}>Themen aktivieren</a>
   </div>
   <main>{selected?<>
    {active.some(r=>r.context_kind===selected.kind&&r.context_id===selected.id)&&<div className="assets-current-topic"><div><span>Du arbeitest an</span><strong>{active.find(r=>r.context_kind===selected.kind&&r.context_id===selected.id)?.title}</strong><p>Neue Assets werden diesem Thema zugeordnet.</p></div><button className="btn btn--quiet" disabled={changing} onClick={async()=>{if(dirty.current&&!discardChanges())return;setChanging(true);setError('');try{const result=await setTopicActive(clientId,active.find(r=>r.context_kind===selected.kind&&r.context_id===selected.id),false);if(!result)return;const next=await request(`clients/${clientId}/opportunities`);setBoard(next);const first=next.opportunities.find(r=>r.status==='active'&&!r.workflow_summary?.completed);if(first)pick(first,true);else{setSelected(null);history.replaceState(null,'',`/client/${clientId}/assets`);}}catch(e){setError(e.message);}finally{setChanging(false);}}}>{changing?'Wird deaktiviert…':'Thema deaktivieren'}</button></div>}
    <div role="tabpanel" id={`theme-panel-${selected.kind}-${selected.id}`} aria-labelledby={active.some(r=>r.context_kind===selected.kind&&r.context_id===selected.id)?`theme-tab-${selected.kind}-${selected.id}`:undefined}><Workspace key={`${selected.kind}-${selected.id}`} clientId={clientId} client={board.client} kind={selected.kind} identity={selected.id} showTitle={!active.some(r=>r.context_kind===selected.kind&&r.context_id===selected.id)} initialText={params.get('text')||''} onDirtyChange={trackDirty}/></div></>
    :<p className="themen-empty">Aktiviere ein Thema unter Themen. Es erhält hier einen eigenen Reiter.</p>}</main>
  </div>}
 </section>;
}

export function Workspace({clientId,client={},kind,identity,initialText='',embedded=false,allowedKinds,onCompleted,initialInstruction='',initialContact='',visible=true,contextRevision,showTitle=true,onDirtyChange}){
 const listId=useId();
 const base=`clients/${clientId}/opportunities/${kind}/${identity}`,path=`${base}/activation`;
 const [detail,setDetail]=useState(null),[error,setError]=useState(''),[creationError,setCreationError]=useState(''),[busy,setBusy]=useState(false);
 const [data,setData,acceptRead]=useAssetRunData(path);
 const [open,setOpen]=useState(initialText);
 const [progressHidden,setProgressHidden]=useState(false),[writingKind,setWritingKind]=useState(''),[startingOperation,setStartingOperation]=useState(''),[notice,setNotice]=useState('');
 const dirty=useRef(false),trackDirty=useCallback(value=>{dirty.current=value;onDirtyChange?.(value);},[onDirtyChange]);
 const waiting=useRef(false);
 useEffect(()=>{if(!visible)return;let active=true;request(base).then(v=>{if(active)setDetail(v);}).catch(e=>{if(active)setError(e.message);});request(path).then(v=>{if(active)acceptRead(v);}).catch(e=>{if(active)setError(e.message);});return()=>{active=false;};},[base,path,visible,contextRevision,acceptRead]);
 const pending=data?.latest?.status==='clarification';
 const running=data?.latest?.status==='running'&&Date.now()-new Date(data.latest.started_at).getTime()<1200000;
 useEffect(()=>{if(!running)return;let active=true;const timer=setInterval(()=>request(path).then(v=>{
  if(!active||!acceptRead(v))return;
  if(v.latest?.status!=='running'&&waiting.current){waiting.current=false;if(v.latest?.status==='complete'&&v.texts[0]){if(dirty.current)setNotice('Das neue Asset ist fertig. Deine ungespeicherten Änderungen bleiben geöffnet. Du findest den neuen Entwurf oben bei den Assets.');else setOpen(`${v.texts[0].type}-${v.texts[0].id}`);}onCompleted?.();}}).catch(e=>{if(active)setError(e.message);}),2500);return()=>{active=false;clearInterval(timer);};},[path,running,acceptRead]);
 function pickText(key){if(dirty.current&&!discardChanges())return;setOpen(open===key?'':key);setNotice('');}
 async function choose(changes){
  const next={revision:detail.revision,storyline:detail.storyline,speaker_statement_id:null,speaker_person_id:detail.speaker_person_id,contact_ids:detail.contact_ids,...changes};
  const value=await request(base,{method:'PUT',body:JSON.stringify(next)});setDetail(value);onCompleted?.();return value;
 }
 async function trashText(text){
  if(!window.confirm(`„${text.title||'Dieses Asset'}“ in den Papierkorb verschieben? Die gespeicherte Fassung bleibt zwölf Wochen wiederherstellbar.`))return;
  setBusy(true);setError('');
  try{const value=await request(`${path}/${text.type}/${text.id}`,{method:'DELETE',body:JSON.stringify({digest:text.digest})});setData(value);if(open===`${text.type}-${text.id}`)setOpen('');onCompleted?.();}
  catch(e){setError(e.message);}finally{setBusy(false);}
 }
 async function create(input){setBusy(true);setError('');setCreationError('');setWritingKind(input.kind);setStartingOperation('generate');setProgressHidden(false);try{
  if(input.contact_id&&!detail.contact_ids.includes(input.contact_id))await choose({contact_ids:input.contact_id?[...new Set([...detail.contact_ids,input.contact_id])]:detail.contact_ids});
  waiting.current=true;
  const job=await request(path,{method:'POST',body:JSON.stringify(input)});
  setData(v=>({...v,latest:{...job,kind:input.kind,operation:'generate',started_at:new Date().toISOString()}}));
  return true;
 }catch(e){waiting.current=false;setCreationError(e.message);return false;}finally{setBusy(false);setStartingOperation('');}}
 if(!detail||!data)return error?<p className="twin-error" role="alert">{error}</p>:<p role="status">Thema wird geladen…</p>;
 const inactive=detail.status==='draft',closed=Boolean(detail.workflow?.completed_at);
 const current=data.texts.find(t=>`${t.type}-${t.id}`===open);
 const shown=data.texts.filter(text=>!allowedKinds||allowedKinds.includes(text.kind));
 const topicId=data.default_topic_id??detail.id??identity,newId=`${listId}-neu`.replace(/:/g,'');
 const exportBase=text=>`/api/v1/clients/${clientId}/assets/${text.type}/${text.id}`;
 const workflowBase=`/client/${clientId}/themen?kind=${kind}&context=${identity}`;
 const operation=startingOperation||data.latest?.operation||'generate',working=Boolean(startingOperation)||running;
 return <div className="assets-workspace">
  {!embedded&&<header className="assets-workspace__head">
   <div>{showTitle&&<><span className="themen-tag themen-tag--on">{closed?'Abgeschlossen':inactive?'Thema deaktiviert':'Thema aktiv'}</span><h2>{detail.title}</h2></>}{detail.storyline&&<p>Pitch: {detail.storyline}</p>}</div>
   <div className="assets-workspace__side">
   <ExportBox base={`/api/v1/clients/${clientId}/themen/${kind}/${identity}`} label="Thema exportieren"/>
   <a className="btn btn--quiet" href={`${workflowBase}&step=${closed?'ergebnis':'anlass'}`}>Themenworkflow</a>
   {!inactive&&!closed&&<><a className="btn" href={`${workflowBase}&step=freigabe`}>Freigaben</a><a className="btn" href={`${workflowBase}&step=pitches`}>Pitches & Versand</a></>}
   </div>
  </header>}
  <AssetSources items={detail.sources||[]}/>
  {error&&<p className="twin-error" role="alert">{error}</p>}
  {notice&&<p role="status" className="topic-notice">{notice}</p>}
  {visible&&working&&!progressHidden&&<WritingProgress kind={startingOperation?writingKind:data.latest.kind} operation={operation} briefing={startingOperation==='generate'||data.latest?.briefing?.status==='checking'} error={error} onDismiss={()=>setProgressHidden(true)}/>}
  {working&&progressHidden&&<p role="status">{operation==='check'?'Aussagen werden geprüft…':data.latest?.briefing?.status==='checking'?'RAUTE prüft dein Briefing…':`RAUTE schreibt ${LABEL[startingOperation?writingKind:data.latest.kind]||'den Text'}…`} <button className="btn btn--quiet" onClick={()=>setProgressHidden(false)}>Fortschritt anzeigen</button></p>}
  {visible&&pending&&<BriefingDialog key={data.latest.id} run={data.latest} path={path} disabled={inactive||closed} onUpdate={job=>{setData(v=>({...v,latest:job}));if(job.status==='running'){waiting.current=true;setProgressHidden(false);}}}/>}
  {data.latest?.status==='failed'&&<p role="alert" className="twin-error">{data.latest.note||(operation==='check'?'Die Aussagenprüfung ist fehlgeschlagen. Dein Text bleibt erhalten.':'Der Entwurf ist fehlgeschlagen.')}</p>}
  {shown.length>0&&<section aria-labelledby={listId}><div className="assets-section-head"><h2 id={listId} className="assets-section-title">Assets zu diesem Thema</h2><span className="assets-count">{shown.length===1?'1 Asset':`${shown.length} Assets`}</span>{!inactive&&!closed&&<a className="btn btn--quiet" href={`#${newId}`}>+ Weiteres Asset</a>}</div>
   <div className="assets-list">{shown.map(text=>{const key=`${text.type}-${text.id}`;const status=textStatus(text);const others=(text.topics||[]).filter(t=>Number(t.id)!==Number(topicId));const foreign=others.length>0&&others.length===(text.topics||[]).length;return <div key={key} className="asset-card-wrap"><button type="button" className="asset-card" aria-pressed={open===key} onClick={()=>pickText(key)}>
    <span>{LABEL[text.kind]||text.kind}<em className={`themen-tag${['Freigegeben','Versendet'].includes(status)?' themen-tag--on':''}`}>{status}</em></span>
    <strong>{text.title||'Ohne Titel'}</strong>{others.length>0&&<small className={`asset-card__topics${foreign?' asset-card__topics--foreign':''}`}>{foreign?'Geschrieben aus: ':'Auch aus: '}{others.map(t=>t.title).join(' · ')}</small>}<small>{({offen:'Offen',in_arbeit:'In Arbeit',review:'Review',erledigt:'Done'})[text.stage||'offen']}</small></button><button type="button" className="asset-trash" aria-label={`${text.title||'Asset'} in den Papierkorb`} title="In den Papierkorb" disabled={busy||running} onClick={()=>trashText(text)}><svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 10v7m4-7v7"/></svg></button></div>;})}</div></section>}
  {current&&<Editor key={`${open}-${current.digest}`} client={client} readOnly={closed||inactive} text={current} path={path} exportBase={exportBase(current)} onSaved={value=>{setData(value);onCompleted?.();}} onDirtyChange={trackDirty} workflowHref={!inactive&&!closed?`${workflowBase}&step=${current.type==='outreach'?'pitches':'freigabe'}&text=${current.type}-${current.id}`:undefined}
   busy={running||busy||pending} checking={working&&operation==='check'} onCheck={async t=>{setError('');setBusy(true);setWritingKind(t.kind);setStartingOperation('check');setProgressHidden(false);try{const job=await request(`${path}/${t.type}/${t.id}/check`,{method:'POST'});setData(v=>({...v,latest:{...job,kind:t.kind,operation:'check',started_at:new Date().toISOString()}}));}catch(e){setError(e.message);}finally{setBusy(false);setStartingOperation('');}}}/>}
  {inactive?<p className="topic-notice">Das Thema ist deaktiviert. Assets und Verlauf bleiben erhalten. <a href={`/client/${clientId}/themen`}>Unter Themen wieder aktivieren</a></p>:closed?<p className="topic-notice">Dieses Thema ist abgeschlossen. <a href={`/client/${clientId}/themen?kind=${kind}&context=${identity}&step=ergebnis`}>Ergebnis ansehen oder wieder öffnen</a></p>:<NewAsset scope={base} detail={detail} topics={data.topics??[{id:detail.id||identity,title:detail.title,summary:detail.storyline||detail.situation}]} defaultTopicId={data.default_topic_id??detail.id??identity} running={running||busy} pending={pending} operation={operation} error={creationError} onCreate={create} allowedKinds={allowedKinds} initialInstruction={initialInstruction} initialContact={initialContact} existing={shown.length} anchorId={newId}/>}
 </div>;
}
