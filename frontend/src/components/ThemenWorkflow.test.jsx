import React from 'react';
import {render,screen,fireEvent,cleanup,waitFor,within} from '@testing-library/react';
import {afterEach,it,expect,vi} from 'vitest';
import {ThemenWorkflow} from './ThemenWorkflow.jsx';
const original={id:1,revision:2,status:'active',title:'Die Zustellfrage',situation:'Ein aktueller Anlass.',storyline:'Zustellung zählt',storylines:['Wirtschaft','Betroffene','Daten'],selected_storylines:[],contact_ids:[],contacts:[{id:10,name:'Anna Redaktion',outlet:'Wirtschaftszeitung'},{id:11,name:'Tom Redaktion',outlet:'IT-Magazin'}],people:[],assets:[],letters:[],workflow:{approvals:{},followups:{}},events:[],workflow_summary:{label:'In Entwicklung'}};
function mount(step,extra={},options={}){
 window.history.replaceState(null,'',`/client/1/themen?kind=developed&context=7&step=${step}`);
 let current={...original,...extra};const calls=[];
 vi.stubGlobal('fetch',vi.fn(async(url,request={})=>{
  calls.push({url,...request});const body=request.body?JSON.parse(request.body):{};
  if(url.endsWith('/activate')&&options.activationFailure)return {ok:false,status:409,headers:{get:()=>'application/json'},json:async()=>({detail:'Thema wurde inzwischen geändert.'})};
  let data=current;
  if(url.endsWith('/activation'))data=extra.activation||{texts:[],formats:[],latest:null};
  else if(request.method==='POST'||request.method==='PUT'){
   if(url.endsWith('/workflow'))current={...current,revision:current.revision+1,workflow:{...current.workflow,...(body.action==='complete'?{completed_at:'2026-11-18',result:body.note}:{})}};
   else current={...current,...body,...(url.endsWith('/activate')?{status:'active'}:{}),revision:current.revision+1};data=current;
  }
  return {ok:true,headers:{get:()=>'application/json'},json:async()=>data};
 }));
 render(<ThemenWorkflow clientId={1} kind="developed" identity={7}/>);
 return calls;
}
afterEach(()=>{cleanup();vi.unstubAllGlobals();window.history.replaceState(null,'','/');});
it('explicitly activates a draft with the chosen angles and user input before opening Assets',async()=>{
 const calls=mount('blickwinkel',{status:'draft'});
 fireEvent.click(await screen.findByRole('button',{name:/Vorschlag 1/}));fireEvent.click(screen.getByRole('button',{name:/Vorschlag 2/}));
 expect(screen.getByRole('button',{name:/Vorschlag 3/}).disabled).toBe(true);
 fireEvent.change(screen.getByLabelText('Unser Pitch'),{target:{value:'Eigene Geschichte'}});
 fireEvent.change(screen.getByRole('textbox',{name:'Dein Input zum Thema'}),{target:{value:'Konkrete Erfahrungen unserer Kunden einbeziehen.'}});
 fireEvent.click(screen.getByRole('button',{name:'Thema aktivieren & weiter →'}));
 await screen.findByRole('heading',{name:'Assets entwickeln'});
 expect(within(screen.getByRole('navigation')).getByRole('button',{name:/Assets/}).disabled).toBe(false);
 const body=JSON.parse(calls.find(c=>c.url.endsWith('/activate')).body);
 expect(body).toMatchObject({revision:2,storyline:'Eigene Geschichte',selected_storylines:['Wirtschaft','Betroffene'],development_notes:'Konkrete Erfahrungen unserer Kunden einbeziehen.'});
 expect(window.location.search).toContain('step=assets');
});
it('saves Deep Dive input before opening Blickwinkel without activating the topic',async()=>{
 const calls=mount('anlass',{status:'draft',development_notes:'Gespeicherter Hinweis'});
 const input=await screen.findByRole('textbox',{name:'Dein Input zum Thema'});
 expect(input.value).toBe('Gespeicherter Hinweis');
 expect(within(screen.getByRole('navigation')).getByRole('button',{name:/Assets/}).disabled).toBe(true);
 fireEvent.change(input,{target:{value:'Neue Beobachtung und offene Fragen'}});
 fireEvent.click(screen.getByRole('button',{name:'Weiter zu Blickwinkel →'}));
 await screen.findByRole('heading',{name:'Welchen Blickwinkel verfolgen wir?'});
 const saved=calls.find(c=>c.method==='PUT');
 expect(saved.url).toBe('/api/v1/clients/1/opportunities/developed/7');
 expect(JSON.parse(saved.body).development_notes).toBe('Neue Beobachtung und offene Fragen');
 expect(calls.some(c=>c.url.endsWith('/activate'))).toBe(false);
 expect(window.location.search).toContain('step=blickwinkel');
 expect(screen.getByRole('textbox',{name:'Dein Input zum Thema'}).value).toBe('Neue Beobachtung und offene Fragen');
 expect(screen.getByRole('button',{name:'Thema aktivieren & weiter →'})).toBeTruthy();
});
it('preserves unsaved shared input while moving between Deep Dive and Blickwinkel',async()=>{
 mount('anlass',{status:'draft'});
 fireEvent.change(await screen.findByRole('textbox',{name:'Dein Input zum Thema'}),{target:{value:'Noch ungespeicherte Recherche'}});
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Blickwinkel/}));
 expect(screen.getByRole('textbox',{name:'Dein Input zum Thema'}).value).toBe('Noch ungespeicherte Recherche');
 fireEvent.change(screen.getByRole('textbox',{name:'Dein Input zum Thema'}),{target:{value:'Ergänzung aus dem Blickwinkel'}});
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Deep Dive/}));
 expect(screen.getByRole('textbox',{name:'Dein Input zum Thema'}).value).toBe('Ergänzung aus dem Blickwinkel');
});
it.each(['anlass','blickwinkel'])('saves development on %s while leaving the topic inactive',async step=>{
 const calls=mount(step,{status:'draft'});
 fireEvent.change(await screen.findByRole('textbox',{name:'Dein Input zum Thema'}),{target:{value:'Erst prüfen, noch nicht aktivieren.'}});
 fireEvent.click(screen.getByRole('button',{name:'Entwicklung speichern'}));
 await waitFor(()=>expect(calls.some(c=>c.method==='PUT')).toBe(true));
 expect(JSON.parse(calls.find(c=>c.method==='PUT').body).development_notes).toBe('Erst prüfen, noch nicht aktivieren.');
 expect(calls.some(c=>c.url.endsWith('/activate'))).toBe(false);
 expect(window.location.search).toContain(`step=${step}`);
});
it('saves an already active topic without activating it again',async()=>{
 const calls=mount('blickwinkel');
 fireEvent.change(await screen.findByLabelText('Unser Pitch'),{target:{value:'Geschärfte Geschichte'}});
 fireEvent.click(screen.getByRole('button',{name:'Speichern & zu Assets →'}));
 await screen.findByRole('heading',{name:'Assets entwickeln'});
 expect(JSON.parse(calls.find(c=>c.method==='PUT').body).storyline).toBe('Geschärfte Geschichte');
 expect(calls.some(c=>c.url.endsWith('/activate'))).toBe(false);
});
it('keeps the draft and input when activation fails',async()=>{
 const calls=mount('blickwinkel',{status:'draft'},{activationFailure:true});
 fireEvent.change(await screen.findByLabelText('Unser Pitch'),{target:{value:'Mein sorgfältig formulierter Pitch'}});
 fireEvent.change(screen.getByRole('textbox',{name:'Dein Input zum Thema'}),{target:{value:'Nicht verlieren'}});
 fireEvent.click(screen.getByRole('button',{name:'Thema aktivieren & weiter →'}));
 expect(await screen.findByRole('alert')).toHaveProperty('textContent',expect.stringContaining('Thema wurde inzwischen geändert.'));
 expect(screen.getByLabelText('Unser Pitch').value).toBe('Mein sorgfältig formulierter Pitch');
 expect(screen.getByRole('textbox',{name:'Dein Input zum Thema'}).value).toBe('Nicht verlieren');
 expect(window.location.search).toContain('step=blickwinkel');
 expect(calls.filter(c=>c.url.endsWith('/activate'))).toHaveLength(1);
});
it('preserves unsaved angle choices when another workflow step is inspected',async()=>{
 mount('blickwinkel');const input=await screen.findByLabelText('Unser Pitch');
 fireEvent.change(input,{target:{value:'Noch nicht gespeichert'}});
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Deep Dive/}));
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Blickwinkel/}));
 expect(screen.getByLabelText('Unser Pitch').value).toBe('Noch nicht gespeichert');
});
it('records customer approval with the exact text version and named evidence',async()=>{
 const calls=mount('freigabe',{assets:[{id:4,kind:'statement',title:'Statement',digest:'d'.repeat(64)}]});
 fireEvent.change(await screen.findByLabelText('Freigabestand'),{target:{value:'approved'}});
 fireEvent.change(screen.getByLabelText('Freigebende Person'),{target:{value:'Anna Kunde'}});
 fireEvent.change(screen.getByLabelText('Nachweis der Zustimmung'),{target:{value:'E-Mail vom 18.11.'}});
 fireEvent.click(screen.getByRole('button',{name:'Freigabestand speichern'}));
 await screen.findByText('Gespeichert.');
 expect(JSON.parse(calls.find(c=>c.url.endsWith('/workflow')).body)).toMatchObject({revision:2,action:'approval',text_id:4,digest:'d'.repeat(64),reviewer:'Anna Kunde',note:'E-Mail vom 18.11.',status:'approved'});
});
it('marks a changed approval stale without presenting it as approved',async()=>{
 mount('freigabe',{assets:[{id:4,kind:'statement',title:'Statement',digest:'d'}],workflow:{approvals:{'asset-4':{status:'approved',stale:true,reviewer:'Kunde',note:'Previous text'}}}});
 expect(await screen.findByText('Text geändert · erneut prüfen')).toBeTruthy();
 expect(screen.getByLabelText('Freigabestand').value).toBe('internal');
});
it('saves selected journalists and makes their profiles accessible',async()=>{
 const calls=mount('journalisten');
 fireEvent.click(await screen.findByRole('checkbox',{name:/Anna Redaktion/}));
 expect(screen.getByRole('link',{name:'Profil Anna Redaktion'}).getAttribute('href')).toBe('/contacts?contact=10');
 fireEvent.click(screen.getByRole('button',{name:'Auswahl speichern & Pitches vorbereiten →'}));
 await screen.findByRole('heading',{name:'Vom Master-Pitch zum individuellen Entwurf'});
 expect(JSON.parse(calls.find(c=>c.method==='PUT').body).contact_ids).toEqual([10]);
});
it('does not invent sent pitches, replies or publications',async()=>{
 mount('followup',{letters:[{id:9,state:'entwurf',subject:'Draft',released_at:null}]});
 expect(await screen.findByRole('heading',{name:'Noch kein Versand erfasst'})).toBeTruthy();
 expect(screen.queryByRole('button',{name:'Rückmeldung bestätigen'})).toBeNull();
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Ergebnis/}));
 const metrics=document.querySelector('.topic-metrics');expect([...metrics.querySelectorAll('strong')].map(n=>n.textContent)).toEqual(['0','0','0']);
});
it('records a dated follow-up on an actually sent letter',async()=>{
 const calls=mount('followup',{letters:[{id:9,journalist:'Anna Redaktion',outlet:'Wirtschaftszeitung',subject:'Zustellfrage',state:'raus',released_at:'2026-11-16'}]});
 fireEvent.change(await screen.findByLabelText('Wiedervorlage'),{target:{value:'2026-11-20'}});
 fireEvent.change(screen.getByLabelText('Recherche & nächster Schritt'),{target:{value:'Neue Studie als Aufhänger'}});
 fireEvent.click(screen.getByRole('button',{name:'Follow-up speichern'}));await screen.findByText('Gespeichert.');
 expect(JSON.parse(calls.find(c=>c.url.endsWith('/workflow')).body)).toMatchObject({action:'followup',text_id:9,due_date:'2026-11-20',status:'planned'});
});
it('retains the final evaluation and offers reopening after completion',async()=>{
 const calls=mount('ergebnis');
 fireEvent.change(await screen.findByLabelText('Auswertung'),{target:{value:'Kein passender Zeitpunkt. Im Dezember wieder aufgreifen.'}});
 fireEvent.click(screen.getByRole('button',{name:'Auswertung speichern & Thema abschließen'}));
 await screen.findByRole('button',{name:'Thema wieder öffnen'});
 expect(screen.getByText('Kein passender Zeitpunkt. Im Dezember wieder aufgreifen.')).toBeTruthy();
 expect(JSON.parse(calls.find(c=>c.url.endsWith('/workflow')).body).action).toBe('complete');
});

it('requires explicit confirmation before documenting an already sent pitch',async()=>{
 const calls=mount('pitches',{letters:[{id:9,journalist:'Anna Redaktion',outlet:'Zeitung',subject:'Pitch',message:'Gespeicherter Text',digest:'abc',released_at:null}],workflow:{pitch_approvals:{9:{digest:'abc',reviewer:'Kundin',updated_at:'2026-11-18'}}}});
 const button=await screen.findByRole('button',{name:'Bereits erfolgten Versand erfassen'});
 expect(button.disabled).toBe(true);
 fireEvent.change(screen.getByLabelText('Versandnachweis'),{target:{value:'Gmail, 18.11. um 10:30'}});
 fireEvent.click(screen.getByRole('checkbox',{name:'Ich habe genau diese Fassung an diesen Empfänger versendet.'}));
 fireEvent.click(button);await screen.findByText('Gespeichert.');
 expect(JSON.parse(calls.find(c=>c.url.endsWith('/workflow')).body)).toMatchObject({action:'sent',text_id:9,digest:'abc'});
 expect(calls.some(c=>c.url.includes('/mailbox/send'))).toBe(false);
});
it('preserves unsaved asset text while switching between workflow steps',async()=>{
 mount('assets',{assets:[{id:4,title:'Statement',kind:'statement',digest:'d'}],activation:{texts:[{id:4,type:'asset',title:'Statement',body:'Gespeicherte Fassung',kind:'statement',digest:'d'}],formats:[],latest:null}});
 fireEvent.click(within(await screen.findByRole('region',{name:'Assets zu diesem Thema'})).getByRole('button',{pressed:false}));
 fireEvent.change(screen.getByLabelText('Text'),{target:{value:'Noch nicht gespeicherte Änderung'}});
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Freigabe/}));
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Assets/}));
 await waitFor(()=>expect(screen.getByLabelText('Text').value).toBe('Noch nicht gespeicherte Änderung'));
});
it('requires a confirmed exact recipient for Gmail delivery',async()=>{
 const calls=mount('pitches',{letters:[{id:9,subject:'Pitch',message:'Approved',journalist:'Anna',email:'anna@example.org',digest:'abc'}],workflow:{pitch_approvals:{9:{digest:'abc',reviewer:'Client'}}}});
 const button=await screen.findByRole('button',{name:'Jetzt verbindlich senden'});
 expect(button.disabled).toBe(true);
 fireEvent.change(screen.getByLabelText('Empfängeradresse zur Bestätigung eingeben'),{target:{value:'anna@example.org'}});
 fireEvent.click(screen.getByRole('checkbox',{name:/Ich habe Empfänger/}));
 expect(button.disabled).toBe(false);fireEvent.click(button);
 await screen.findByText('Gespeichert.');
 expect(JSON.parse(calls.find(c=>c.url.endsWith('/workflow')).body)).toMatchObject({action:'send',text_id:9,digest:'abc',note:'anna@example.org'});
});
it('withholds other recipients during an exclusive phase',async()=>{
 mount('pitches',{letters:[{id:9,subject:'Pitch',journalist:'Anna',digest:'abc'}],workflow:{exclusive:{text_id:8,until:'2099-12-01'},pitch_approvals:{9:{digest:'abc'}}}});
 expect(await screen.findByText('Während der Exklusivphase zurückgehalten.')).toBeTruthy();
 expect(screen.queryByRole('button',{name:'Jetzt verbindlich senden'})).toBeNull();
});
it('hands researched evidence and the intended recipient to follow-up creation',async()=>{
 mount('followup',{contact_ids:[10],letters:[{id:9,contact_id:10,journalist:'Anna Redaktion',subject:'Pitch',state:'raus',released_at:'2026-11-16'}],workflow:{research:{9:{status:'ready',at:'2026-11-18',sources:[{title:'New study',url:'https://example.org/study',snippet:'New evidence',published_at:'2026-11-17'}],queries:[]}}}});
 fireEvent.click(await screen.findByRole('button',{name:'Diesen Bezug für den Entwurf übernehmen →'}));
 const instruction=await screen.findByLabelText('Auftrag');
 expect(instruction.value).toContain('https://example.org/study');
 expect(screen.getByLabelText('Journalist:in').value).toBe('10');
});
it('lets a pitch be written before any journalist is selected',async()=>{
 HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','');};HTMLDialogElement.prototype.close=function(){this.removeAttribute('open');};
 const calls=mount('pitches',{activation:{texts:[],formats:[],latest:null}});
 expect(await screen.findByText(/Noch keine Journalisten ausgewählt/)).toBeTruthy();
 fireEvent.click(await screen.findByRole('button',{name:/^Pitch/}));
 expect(screen.getByLabelText('Journalist:in').required).toBe(false);
 fireEvent.click(screen.getByRole('button',{name:'Pitch schreiben lassen'}));
 await waitFor(()=>expect(calls.some(c=>c.method==='POST'&&c.url.endsWith('/activation'))).toBe(true));
 expect(JSON.parse(calls.find(c=>c.method==='POST'&&c.url.endsWith('/activation')).body)).toMatchObject({kind:'pitch',contact_id:null});
});

it('lets an exclusive choice be changed or cancelled before the first send',async()=>{
 const calls=mount('pitches',{letters:[{id:9,journalist:'Anna',subject:'Erster Pitch'},{id:10,journalist:'Tom',subject:'Zweiter Pitch'}],workflow:{exclusive:{text_id:9,until:null}}});
 const select=await screen.findByLabelText('Exklusiv an');
 expect(select.value).toBe('9');
 fireEvent.change(select,{target:{value:'10'}});
 fireEvent.click(screen.getByRole('button',{name:'Exklusiven Empfänger ändern'}));
 await screen.findByText('Gespeichert.');
 expect(JSON.parse(calls.find(c=>c.url.endsWith('/workflow')).body)).toMatchObject({action:'exclusive',text_id:10});
 fireEvent.click(screen.getByRole('button',{name:'Auf direkte Einzelansprache wechseln'}));
 await waitFor(()=>expect(calls.filter(c=>c.url.endsWith('/workflow'))).toHaveLength(2));
 expect(JSON.parse(calls.filter(c=>c.url.endsWith('/workflow'))[1].body)).toMatchObject({action:'exclusive',text_id:null});
});

it('locks the exclusive choice once a send has started',async()=>{
 mount('pitches',{letters:[{id:9,journalist:'Anna',subject:'Pitch'}],workflow:{exclusive:{text_id:9,until:null},sending:{9:{status:'uncertain'}}}});
 await screen.findByText('Die 24-Stunden-Frist beginnt mit dem Versand.');
 expect(screen.queryByLabelText('Exklusiv an')).toBeNull();
 expect(screen.queryByRole('button',{name:'Auf direkte Einzelansprache wechseln'})).toBeNull();
});

it('gives a generic pitch a route to contact selection instead of an unusable Gmail form',async()=>{
 mount('pitches',{letters:[{id:9,subject:'Allgemeiner Pitch',digest:'abc'}],workflow:{pitch_approvals:{9:{digest:'abc'}}}});
 const notice=await screen.findByText(/Diesem Entwurf fehlt eine Empfängeradresse/);
 expect(screen.queryByRole('button',{name:'Jetzt verbindlich senden'})).toBeNull();
 fireEvent.click(within(notice).getByRole('button',{name:'Journalisten auswählen →'}));
 expect(screen.getByRole('heading',{name:'Wen sprechen wir an?'})).toBeTruthy();
});

it('keeps completed assets and pitch history accessible without asking for activation',async()=>{
 mount('assets',{status:'closed',assets:[{id:4,title:'Freigegebenes Statement'}],letters:[{id:9,journalist:'Anna',subject:'Versendeter Pitch',message:'Gespeicherte Fassung',released_at:'2026-11-18',digest:'abc'}],workflow:{completed_at:'2026-11-19',result:'Abgeschlossen'}});
 expect(await screen.findByRole('link',{name:'Freigegebenes Statement'})).toBeTruthy();
 expect(screen.queryByRole('heading',{name:'Zuerst das Thema erkunden und aktivieren'})).toBeNull();
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Pitches/}));
 expect(screen.getByRole('heading',{name:'Anna · Versendeter Pitch'})).toBeTruthy();
 expect(screen.queryByRole('heading',{name:'Thema noch nicht aktiviert'})).toBeNull();
 expect(screen.queryByRole('button',{name:'Jetzt verbindlich senden'})).toBeNull();
});

it('protects unsaved asset edits when completing a topic from another step',async()=>{
 vi.stubGlobal('confirm',vi.fn(()=>false));
 const calls=mount('assets',{assets:[{id:4,title:'Statement',kind:'statement',digest:'d'}],activation:{texts:[{id:4,type:'asset',title:'Statement',body:'Gespeichert',kind:'statement',digest:'d'}],formats:[],latest:null}});
 fireEvent.click(within(await screen.findByRole('region',{name:'Assets zu diesem Thema'})).getByRole('button',{pressed:false}));
 fireEvent.change(screen.getByLabelText('Text'),{target:{value:'Nicht verlieren'}});
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Ergebnis/}));
 fireEvent.click(screen.getByRole('button',{name:'Auswertung speichern & Thema abschließen'}));
 expect(window.confirm).toHaveBeenCalled();
 expect(calls.some(c=>c.url.endsWith('/workflow'))).toBe(false);
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Assets/}));
 expect(screen.getByLabelText('Text').value).toBe('Nicht verlieren');
});

it('opens the exact asset requested from approval after an internal editor switch',async()=>{
 vi.stubGlobal('confirm',vi.fn(()=>false));
 const texts=[{id:4,type:'asset',title:'Asset A',body:'Fassung A',kind:'statement',digest:'a'},{id:5,type:'asset',title:'Asset B',body:'Fassung B',kind:'statement',digest:'b'}];
 mount('freigabe',{assets:texts,activation:{texts,formats:[],latest:null}});
 const editA=within((await screen.findByRole('heading',{name:'Asset A'})).closest('article')).getByRole('button',{name:'Text ansehen & bearbeiten →'});
 fireEvent.click(editA);
 expect((await screen.findByLabelText('Text')).value).toBe('Fassung A');
 fireEvent.click(within(screen.getByRole('region',{name:'Assets zu diesem Thema'})).getByRole('button',{name:/Asset B/,pressed:false}));
 fireEvent.change(screen.getByLabelText('Text'),{target:{value:'Ungespeicherte Fassung B'}});
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Freigabe/}));
 fireEvent.click(editA);
 expect(window.confirm).toHaveBeenCalled();
 expect(window.location.search).toContain('step=freigabe');
 vi.mocked(window.confirm).mockReturnValue(true);
 fireEvent.click(editA);
 await waitFor(()=>expect(screen.getByLabelText('Text').value).toBe('Fassung A'));
});
