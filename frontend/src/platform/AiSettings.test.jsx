import React from 'react';
import {render, screen, fireEvent, cleanup, waitFor} from '@testing-library/react';
import {afterEach, it, expect, vi} from 'vitest';
import {AiSettings} from './AiSettings.jsx';
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
const data={secret_ready:true,providers:[{key:'claude',label:'Claude',connected:true,model:'sonnet',models:['sonnet','opus'],how:'Claude-Abo'},{key:'gemini',label:'Gemini',connected:false,models:['gemini-test']}],roles:[{key:'designer',label:'Designer',description:'Schreibt Texte',order:['claude'],models:{claude:'opus'}}]};
it('saves role model and provider together and supports a custom model',()=>{
 render(<AiSettings data={data} roles/>);
 const form=screen.getByRole('button',{name:'Modelle und Reihenfolge speichern'}).closest('form');
 expect(new FormData(form).get('designer_model_1')).toBe('opus');
 fireEvent.change(screen.getByLabelText('Designer Modell 1'),{target:{value:'__custom'}});
 fireEvent.change(screen.getByLabelText('Designer Modell 1 – eigene Modell-ID'),{target:{value:'my-model'}});
 expect(new FormData(form).get('designer_model_1')).toBe('my-model');
 fireEvent.change(screen.getByLabelText('Designer Anbieter 1'),{target:{value:'gemini'}});
 expect(new FormData(form).get('designer_model_1')).toBe('');
});
it('shows testing and success inline, then handles failure on retry',async()=>{
 let resolve;
 const fetch=vi.fn(()=>new Promise(r=>resolve=r));vi.stubGlobal('fetch',fetch);
 render(<AiSettings data={data}/>);
 fireEvent.click(screen.getAllByRole('button',{name:'Verbindung testen'})[0]);
 expect(screen.getByRole('button',{name:'Wird getestet…'}).disabled).toBe(true);
 resolve({ok:true,json:async()=>({ok:true,message:'Claude antwortet',model:'sonnet',seconds:1.2})});
 await screen.findByText(/Claude antwortet/);
 expect(screen.getByText('sonnet · 1.2 s')).toBeTruthy();
 fetch.mockResolvedValueOnce({ok:false,json:async()=>({ok:false,message:'Anmeldung prüfen'})});
 fireEvent.click(screen.getAllByRole('button',{name:'Verbindung testen'})[0]);
 await screen.findByText(/Anmeldung prüfen/);
 expect(screen.queryByText('Geprüft')).toBeNull();
});
it('says Verbunden or Getrennt and shows what is left of each subscription or budget',()=>{
 const usage={secret_ready:true,roles:[],providers:[
  {key:'claude',label:'Claude',connected:true,models:[],usage:{kind:'windows',seen_at:'2026-11-12T08:00:00Z',
   windows:[{name:'5 Stunden',used_percent:20,resets_at:1794487200},{name:'7 Tage',used_percent:95,resets_at:1794571200}]}},
  {key:'openai',label:'OpenAI',connected:false,models:[],usage:{kind:'windows'}},
  {key:'gemini',label:'Gemini',connected:true,models:[],usage:{kind:'budget',month:'2026-11',calls:12,input_tokens:9000,output_tokens:1000,searches:4,billing_url:'https://aistudio.google.com/usage'}}]};
 render(<AiSettings data={usage}/>);
 expect(screen.getAllByText('Verbunden')).toHaveLength(2);
 expect(screen.getByText('Getrennt')).toBeTruthy();
 expect(screen.getByText('80 % frei')).toBeTruthy();
 expect(screen.getByText('5 % frei')).toBeTruthy();
 expect(screen.getByText('Verbrauch durch RauteOS im November')).toBeTruthy();
 expect(screen.getByText('10.000')).toBeTruthy();
 expect(screen.getByRole('link',{name:'Google AI Studio'}).getAttribute('href')).toBe('https://aistudio.google.com/usage');
});
it('only offers login when Claude is disconnected and reacts to successful login',()=>{
 render(<AiSettings data={data}/>);
 expect(screen.queryByRole('button',{name:'Anmelden',exact:true})).toBeNull();
 fireEvent(window,new CustomEvent('raute:claude-status',{detail:'login_required'}));
 expect(screen.getByRole('button',{name:'Anmelden',exact:true})).toBeTruthy();
 fireEvent(window,new CustomEvent('raute:claude-status',{detail:'connected'}));
 expect(screen.queryByRole('button',{name:'Anmelden',exact:true})).toBeNull();
});

it('refreshes allowance and extra-credit status after testing the connection',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>({ok:true,json:async()=>({ok:true,message:'Claude antwortet',usage:{windows:[{name:'5 Stunden',used_percent:7}],extra_usage_exhausted:true}})})));
 render(<AiSettings data={data}/>);
 fireEvent.click(screen.getAllByRole('button',{name:'Verbindung testen'})[0]);
 await screen.findByText('93 % frei');
 expect(screen.getByText(/Zusatzguthaben laut Claude aufgebraucht/)).toBeTruthy();
});

it('shows the signed-in account and disconnects only after the button is clicked',async()=>{
 const fetch=vi.fn().mockResolvedValue({ok:true,json:async()=>({state:'login_required'})});vi.stubGlobal('fetch',fetch);
 render(<AiSettings data={{...data,providers:[{...data.providers[0],account:{state:'connected',email:'lucas@example.test',subscriptionType:'pro'}}]}}/>);
 expect(screen.getByText(/Angemeldet als lucas@example.test/)).toBeTruthy();
 expect(fetch).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:'Verbindung trennen'}));
 await screen.findByText('Getrennt');
 expect(fetch.mock.calls[0][0]).toBe('/settings/ai/claude/disconnect');
 expect(fetch.mock.calls[0][1].method).toBe('POST');
 expect(screen.queryByText(/Angemeldet als/)).toBeNull();
 expect(screen.getByRole('button',{name:'Anmelden',exact:true})).toBeTruthy();
});
it('keeps the connected state when disconnecting fails',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:false,json:async()=>({message:'Abmeldung fehlgeschlagen'})}));
 render(<AiSettings data={data}/>);
 fireEvent.click(screen.getByRole('button',{name:'Verbindung trennen'}));
 await screen.findByText(/Abmeldung fehlgeschlagen/);
 expect(screen.getByText('Verbunden')).toBeTruthy();
});
it('does not offer subscription logout for an API key',()=>{
 render(<AiSettings data={{...data,providers:[{...data.providers[0],how:'Server-Konfiguration',account:{state:'api_key'}}]}}/>);
 expect(screen.queryByRole('button',{name:'Verbindung trennen'})).toBeNull();
});
