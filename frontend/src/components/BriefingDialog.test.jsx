import React, {useState} from 'react';
import {render,screen,fireEvent,cleanup,waitFor,within} from '@testing-library/react';
import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {BriefingDialog} from './BriefingDialog.jsx';
import {Workspace} from './AssetsPage.jsx';
const response=body=>({ok:true,headers:{get:()=> 'application/json'},json:async()=>body});
const run={id:9,attempt:0,status:'clarification',kind:'kundenmail',briefing:{status:'needs_input',questions:[
 {id:'q1',category:'missing',question:'Wann ist der Launch?',reason:'Das Datum fehlt.',recommendation:'',guide_quote:''},
 {id:'q2',category:'guideline',question:'Neutral formulieren?',reason:'Der Superlativ ist werblich.',recommendation:'Den Superlativ streichen.',guide_quote:'Keine Superlative.'},
 {id:'q3',category:'customer',question:'Welche Zahlen sind freigegeben?',reason:'Belege fehlen.',recommendation:'',guide_quote:''}],answers:[]}};
beforeEach(()=>{HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','');};HTMLDialogElement.prototype.close=function(){this.removeAttribute('open');};});
afterEach(()=>{cleanup();vi.restoreAllMocks();vi.unstubAllGlobals();});
it('submits answers, adopted recommendations and skipped questions distinctly',async()=>{
 const fetch=vi.fn().mockResolvedValue(response({...run,status:'running',attempt:1}));vi.stubGlobal('fetch',fetch);
 const update=vi.fn();render(<BriefingDialog run={run} path="clients/1/opportunities/developed/7/activation" onUpdate={update}/>);
 fireEvent.change(screen.getByLabelText('Wann ist der Launch?'),{target:{value:'15. Januar'}});
 fireEvent.click(screen.getByRole('button',{name:'Empfehlung übernehmen'}));
 fireEvent.click(screen.getByRole('button',{name:'Mit vorhandenen Informationen erstellen'}));
 await waitFor(()=>expect(update).toHaveBeenCalledOnce());
 expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({action:'continue',attempt:0,answers:[
  {id:'q1',decision:'answer',answer:'15. Januar'},{id:'q2',decision:'adopt',answer:''},{id:'q3',decision:'skip',answer:''}]});
 expect(fetch.mock.calls[0][0]).toContain('/briefing/9');
});
it('saves a paused conversation and restores it when reopened',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(url,options)=>{const body=JSON.parse(options.body);return response({...run,attempt:1,briefing:{...run.briefing,answers:body.answers}});}));
 function Harness(){const [value,setValue]=useState(run);return <BriefingDialog run={value} path="p" onUpdate={setValue}/>;}
 render(<Harness/>);
 fireEvent.change(screen.getByLabelText('Wann ist der Launch?'),{target:{value:'Noch beim Kunden erfragen'}});
 fireEvent.click(screen.getByRole('button',{name:'Für später speichern'}));
 await waitFor(()=>expect(screen.queryByRole('dialog')).toBeNull());
 fireEvent.click(screen.getByRole('button',{name:'Briefing-Klärung fortsetzen'}));
 expect(screen.getByLabelText('Wann ist der Launch?').value).toBe('Noch beim Kunden erfragen');
});
it('keeps answers on errors and copies customer questions',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockRejectedValue(Error('Offline')));
 const writeText=vi.fn().mockResolvedValue();Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText}});
 render(<BriefingDialog run={run} path="p" onUpdate={()=>{}}/>);
 fireEvent.change(screen.getByLabelText('Wann ist der Launch?'),{target:{value:'Im Januar'}});
 fireEvent.click(screen.getByRole('button',{name:'Kundenfragen kopieren'}));
 await waitFor(()=>expect(writeText).toHaveBeenCalledWith('1. Welche Zahlen sind freigegeben?'));
 fireEvent.click(screen.getByRole('button',{name:'Mit vorhandenen Informationen erstellen'}));
 await screen.findByRole('alert');expect(screen.getByLabelText('Wann ist der Launch?').value).toBe('Im Januar');
});
it('restores the pending dialog on the asset page and reserves generation',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(url)=>response(url.endsWith('/activation')?{texts:[],latest:run,topics:[{id:7,title:'Launch'}],default_topic_id:7}:
  {id:7,revision:1,status:'active',title:'Launch',storyline:'Produktlaunch',contact_ids:[],contacts:[],people:[]})));
 render(<Workspace clientId={1} kind="developed" identity={7}/>);
 const dialog=await screen.findByRole('dialog',{name:'Bevor RAUTE den Entwurf erstellt'});
 expect(within(dialog).getByText('Keine Superlative.')).toBeTruthy();
 expect(screen.queryByRole('dialog',{name:/RAUTE schreibt/})).toBeNull();
 expect(screen.getAllByRole('button',{name:/^Kundenmail/,hidden:true})[0].disabled).toBe(true);
});
it('shows a distinct briefing progress message after reload',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(url)=>response(url.endsWith('/activation')?{texts:[],latest:{...run,status:'running',started_at:new Date().toISOString(),briefing:{status:'checking'}}}:
  {id:7,revision:1,status:'active',title:'Launch',storyline:'Produktlaunch',contact_ids:[],contacts:[],people:[]})));
 render(<Workspace clientId={1} kind="developed" identity={7}/>);
 expect(await screen.findByRole('dialog',{name:'RAUTE prüft dein Briefing…'})).toBeTruthy();
 expect(screen.getByRole('progressbar',{name:'Briefing wird geprüft'})).toBeTruthy();
});
