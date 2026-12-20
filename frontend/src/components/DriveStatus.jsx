import React,{useEffect,useState} from 'react';
import {journalistRequest as request} from '../journalists-api.js';

// A released asset as the client left it in Google Drive: whether the text was
// changed there, by whom and when, and the comments still open. RauteOS reads
// it back and never writes it over the released text, which stays the record.
const when=value=>value?new Date(value).toLocaleString('de-DE',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'}):'';

export function DriveStatus({base,drive,setDrive}){
 const [error,setError]=useState(''),[busy,setBusy]=useState(false),[showText,setShowText]=useState(false);
 const path=base.replace('/api/v1/','')+'/drive';
 async function load(fresh=false){setBusy(true);setError('');
  try{const answer=await request(path+(fresh?'?fresh=1':''));setDrive(answer.drive);if(answer.error)setError(answer.error);}
  catch(e){setError(e.message);}finally{setBusy(false);}}
 useEffect(()=>{load();},[path]);// eslint-disable-line react-hooks/exhaustive-deps
 if(!drive)return error?<p className="twin-error" role="alert">{error}</p>:null;
 const comments=drive.comments||[];
 return <section className="drive-status" aria-label="Stand in Google Drive">
  <p className="drive-status__line">
   {drive.gone?<strong>Das Dokument wurde in Drive gelöscht.</strong>
    :drive.changed?<strong>In Drive geändert</strong>
    :drive.touched?<strong>In Drive bearbeitet, Text gleich (etwa Vorschläge oder Formatierung)</strong>
    :<span>In Drive, unverändert</span>}
   {!drive.gone&&drive.modified_at&&<span> · zuletzt bearbeitet {drive.modified_by?`von ${drive.modified_by} `:''}am {when(drive.modified_at)}</span>}
   {!drive.gone&&<> · <a href={drive.url} target="_blank" rel="noreferrer">In Drive öffnen ↗</a></>}
   {!drive.gone&&<button type="button" className="btn btn--quiet" disabled={busy} onClick={()=>load(true)}>{busy?'Wird abgeglichen…':'Jetzt abgleichen'}</button>}
  </p>
  {error&&<p className="twin-error" role="alert">{error}</p>}
  {comments.length>0&&<div className="drive-status__comments">
   <h3>{comments.length===1?'1 offener Kommentar':`${comments.length} offene Kommentare`}</h3>
   <ul>{comments.map(c=><li key={c.id}>
    {c.quoted&&<q>{c.quoted}</q>}
    <p><strong>{c.author||'Unbekannt'}</strong> <span>{when(c.at)}</span></p>
    <p>{c.text}</p>
    {(c.replies||[]).map((r,i)=><p key={i} className="drive-status__reply"><strong>{r.author||'Unbekannt'}</strong>: {r.text}</p>)}
   </li>)}</ul>
  </div>}
  {drive.resolved>0&&<p className="drive-status__muted">{drive.resolved===1?'1 Kommentar erledigt':`${drive.resolved} Kommentare erledigt`}</p>}
  {drive.changed&&!drive.gone&&<>
   <button type="button" className="btn btn--quiet" aria-expanded={showText} onClick={()=>setShowText(!showText)}>{showText?'Fassung aus Drive ausblenden':'Fassung aus Drive anzeigen'}</button>
   {showText&&<pre className="drive-status__text">{drive.text}</pre>}
  </>}
 </section>;
}
