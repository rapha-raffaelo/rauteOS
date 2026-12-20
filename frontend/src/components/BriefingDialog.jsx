import React, { useEffect, useRef, useState } from 'react';
import { journalistRequest as request } from '../journalists-api.js';
import './BriefingDialog.css';

const labels = {missing:'Fehlende Information',guideline:'Communications Guide',strategy:'Strategische Empfehlung',customer:'Rückfrage an den Kunden'};
const initialAnswers = run => Object.fromEntries((run.briefing?.answers || []).map(a => [a.id, a]));

export function BriefingDialog({run,path,onUpdate,disabled=false}) {
 const dialog=useRef(null);
 const [open,setOpen]=useState(true),[answers,setAnswers]=useState(()=>initialAnswers(run));
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
 const check=run.briefing || {}, questions=check.questions || [];
 useEffect(()=>{setAnswers(initialAnswers(run));},[run.id,run.attempt]);
 useEffect(()=>{if(!open)return;const el=dialog.current;el.showModal();el.querySelector('h2')?.focus({preventScroll:true});return()=>{if(el.open)el.close();};},[open]);
 function choose(id,changes){setAnswers(prev=>({...prev,[id]:{id,decision:'skip',answer:'',...prev[id],...changes}}));}
 async function submit(action){
  if(busy)return;
  setBusy(true);setError('');setNotice('');
  try{
   const result=await request(`${path}/briefing/${run.id}`,{method:'POST',body:JSON.stringify({action,attempt:run.attempt || 0,
    answers:questions.map(q=>answers[q.id] || {id:q.id,decision:'skip',answer:''})})});
   onUpdate(result);
   if(action==='save')setOpen(false);
  }catch(e){setError(e.message);}finally{setBusy(false);}
 }
 async function copyQuestions(){
  const customer=questions.filter(q=>q.category==='customer');
  const text=(customer.length?customer:questions).map((q,i)=>`${i+1}. ${q.question}`).join('\n\n');
  try{await navigator.clipboard.writeText(text);setNotice('Fragen kopiert.');}catch{setError('Kopieren ist nicht verfügbar. Bitte die Fragen im Fenster markieren und kopieren.');}
 }
 const resolved=questions.every(q=>['answer','adopt'].includes(answers[q.id]?.decision));
 return <section className="briefing-pending" aria-label="Offene Briefing-Klärung">
  <p><strong>Vor der Erstellung gibt es etwas zu klären.</strong> Antworten bleiben für diesen Entwurf gespeichert.</p>
  {!open&&<button type="button" className="btn btn--go" onClick={()=>setOpen(true)}>Briefing-Klärung fortsetzen</button>}
  {open&&<dialog ref={dialog} className="briefing-dialog" aria-labelledby={`briefing-title-${run.id}`}
   onCancel={e=>{e.preventDefault();if(!busy)submit('save');}}>
   <header><p className="twin-eyebrow">BRIEFING PRÜFEN</p><h2 id={`briefing-title-${run.id}`} tabIndex={-1}>Bevor RAUTE den Entwurf erstellt</h2>
    <p>Beantworte die wichtigen Punkte oder übernimm eine Empfehlung. Du kannst einzelne Fragen offenlassen. Fehlende Fakten werden nicht erfunden.</p></header>
   {check.error&&<p className="briefing-warning" role="status">{check.error}</p>}
   {questions.map((q,index)=>{const answer=answers[q.id] || {decision:'skip',answer:''};return <fieldset key={q.id} className="briefing-question" disabled={busy||disabled}>
    <legend>{index+1}. {labels[q.category] || 'Rückfrage'}</legend>
    <div className="briefing-question__body">
    <label htmlFor={`briefing-${run.id}-${q.id}`}><strong>{q.question}</strong></label>
    <p>{q.reason}</p>
    {q.guide_quote&&<blockquote><span>Regel aus dem Guide:</span> {q.guide_quote}</blockquote>}
    {q.recommendation&&<p className="briefing-recommendation"><strong>Empfehlung:</strong> {q.recommendation}</p>}
    <textarea id={`briefing-${run.id}-${q.id}`} rows={3} maxLength={4000} placeholder="Deine Antwort oder eine bewusste Abweichung für diesen Entwurf …"
     value={answer.answer} onChange={e=>choose(q.id,{answer:e.target.value,decision:e.target.value.trim()?'answer':'skip'})}/>
    <div className="briefing-choices">
     {q.recommendation&&<button type="button" className="btn btn--quiet" aria-pressed={answer.decision==='adopt'} onClick={()=>choose(q.id,{decision:'adopt'})}>Empfehlung übernehmen</button>}
     <button type="button" className="btn btn--quiet" aria-pressed={answer.decision==='skip'} onClick={()=>choose(q.id,{decision:'skip'})}>Offenlassen / überspringen</button>
     <span>{answer.decision==='answer'?'Antwort wird berücksichtigt':answer.decision==='adopt'?'Empfehlung übernommen':'Bleibt offen'}</span>
    </div>
    </div>
   </fieldset>;})}
   {error&&<p className="twin-error" role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
   <footer>
    {questions.length>0&&<button type="button" className="btn btn--quiet" disabled={busy} onClick={copyQuestions}>Kundenfragen kopieren</button>}
    <button type="button" className="btn btn--quiet" disabled={busy} onClick={()=>submit('save')}>Für später speichern</button>
    <button type="button" className="btn btn--quiet" disabled={busy||disabled} onClick={()=>submit('retry')}>Erneut prüfen</button>
    <button type="button" className="btn btn--quiet" disabled={busy} onClick={()=>submit('cancel')}>Erstellung verwerfen</button>
    <button type="button" className="btn btn--go" disabled={busy||disabled} onClick={()=>submit('continue')}>{busy?'Wird gespeichert…':resolved&&questions.length?'Mit Antworten erstellen':'Mit vorhandenen Informationen erstellen'}</button>
   </footer>
   <small>Die Klärung gilt nur für diesen Entwurf. Profil und Communications Guide werden dadurch nicht geändert.</small>
  </dialog>}
 </section>;
}
