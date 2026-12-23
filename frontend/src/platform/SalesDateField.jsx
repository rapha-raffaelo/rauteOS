import React, {useEffect, useId, useRef, useState} from 'react';

const iso = d => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
const display = s => s ? s.slice(0,10).split('-').reverse().join('.') : '';
function parse(text) {
  const parts = /^(\d{1,2})\.(\d{1,2})\.(\d{4})$/.exec(text.trim());
  if (!parts) return '';
  const [,day,month,year] = parts;
  const value = `${year}-${month.padStart(2,'0')}-${day.padStart(2,'0')}`;
  const d = new Date(value+'T12:00:00');
  return !Number.isNaN(d.getTime()) && iso(d)===value ? value : '';
}

// CRM-local date entry: direct typing, month/year jump and one-click shortcuts.
export function SalesDateField({name, label, value='', required=false, onChange}) {
  const [text,setText] = useState(display(value));
  const [open,setOpen] = useState(false);
  const [month,setMonth] = useState(() => new Date((parse(display(value)) || iso(new Date()))+'T12:00:00'));
  const input = useRef(null), id=useId(), selected=parse(text);
  useEffect(() => { input.current?.setCustomValidity(text && !selected ? 'Bitte ein gültiges Datum als TT.MM.JJJJ eingeben.' : ''); }, [text,selected]);
  function update(raw) {
    const next=parse(raw); setText(raw);
    input.current?.setCustomValidity(raw && !next ? 'Bitte ein gültiges Datum als TT.MM.JJJJ eingeben.' : '');
    if(next) setMonth(new Date(next+'T12:00:00'));
    onChange?.(next);
  }
  function pick(d) {update(display(iso(d))); setOpen(false); input.current?.focus();}
  const offset=(new Date(month.getFullYear(),month.getMonth(),1).getDay()+6)%7;
  const count=new Date(month.getFullYear(),month.getMonth()+1,0).getDate();
  return <div className="sales-date platform-field">
    <label htmlFor={id}>{label}</label>
    <input type="hidden" name={name} value={selected}/>
    <div className="sales-date__entry"><input ref={input} id={id} type="text" placeholder="TT.MM.JJJJ" value={text} required={required}
      onChange={e=>update(e.target.value)} onBlur={()=>{if(selected)setText(display(selected));}} />
      <button type="button" aria-label={`${label}: Kalender öffnen`} aria-expanded={open} onClick={()=>setOpen(!open)}>Kalender</button></div>
    <div className="sales-date__quick">{[['Heute',0],['Morgen',1],['In 1 Woche',7]].map(([label,days])=><button type="button" key={label} onClick={()=>{const d=new Date();d.setDate(d.getDate()+days);pick(d);}}>{label}</button>)}</div>
    {open && <div className="sales-date__calendar" role="group" aria-label={`${label}: Datum auswählen`}>
      <div className="sales-date__month"><button type="button" aria-label="Vorheriger Monat" onClick={()=>setMonth(new Date(month.getFullYear(),month.getMonth()-1,1))}>←</button>
        <select aria-label="Monat" value={month.getMonth()} onChange={e=>setMonth(new Date(month.getFullYear(),Number(e.target.value),1))}>{Array.from({length:12},(_,i)=><option value={i} key={i}>{new Date(2026,i,1).toLocaleDateString('de-DE',{month:'long'})}</option>)}</select>
        <input aria-label="Jahr" type="number" min="1900" max="9999" value={month.getFullYear()} onChange={e=>{const y=Number(e.target.value);if(y>=1900&&y<=9999)setMonth(new Date(y,month.getMonth(),1));}}/>
        <button type="button" aria-label="Nächster Monat" onClick={()=>setMonth(new Date(month.getFullYear(),month.getMonth()+1,1))}>→</button></div>
      <div className="sales-date__days">{['Mo','Di','Mi','Do','Fr','Sa','So'].map(x=><span key={x}>{x}</span>)}{Array.from({length:offset},(_,i)=><span key={'space'+i}/>)}{Array.from({length:count},(_,i)=>{const d=new Date(month.getFullYear(),month.getMonth(),i+1);return <button type="button" key={i} aria-label={display(iso(d))} aria-pressed={selected===iso(d)} onClick={()=>pick(d)}>{i+1}</button>;})}</div>
    </div>}
  </div>;
}

export function SalesMeetingDate({value=''}) {
  const [date,setDate]=useState(value.slice(0,10)),[time,setTime]=useState(value.slice(11,16));
  return <><SalesDateField name="meeting_date" label="Datum" value={date} required onChange={setDate}/>
    <label className="platform-field"><span>Uhrzeit (Europe/Zurich)</span><input type="time" required value={time} onChange={e=>setTime(e.target.value)}/></label>
    <input type="hidden" name="starts_at" value={date&&time?`${date}T${time}`:''}/></>;
}
