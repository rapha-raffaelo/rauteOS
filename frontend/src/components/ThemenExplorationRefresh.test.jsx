import React from 'react';
import {render,screen,fireEvent,cleanup,waitFor,act,within} from '@testing-library/react';
import {afterEach,it,expect,vi} from 'vitest';
import {ThemenWorkflow} from './ThemenWorkflow.jsx';
import {ThemenPage,DeepDive} from './ThemenPage.jsx';

const topic={revision:1,status:'draft',title:'Aktueller Anlass',storyline:'',storylines:[],contact_ids:[],contacts:[],assets:[],letters:[],workflow:{},deep_dive:'pending'};
const json=data=>({ok:true,headers:{get:()=>'application/json'},json:async()=>data});
afterEach(()=>{cleanup();vi.useRealTimers();vi.unstubAllGlobals();window.history.replaceState(null,'','/');});

it('refreshes a running Deep Dive, preserves typed input and stops after completion',async()=>{
 let reads=0;
 vi.stubGlobal('fetch',vi.fn(async()=>json(++reads===1?topic:{...topic,revision:2,deep_dive:'ready',situation:'Die Recherche ist abgeschlossen.',storylines:['Der neue Blickwinkel']})));
 vi.useFakeTimers();
 await act(async()=>{render(<ThemenWorkflow clientId={1} kind="developed" identity={7}/>);});
 const input=screen.getByRole('textbox',{name:'Dein Input zum Thema'});
 fireEvent.change(input,{target:{value:'Mein noch nicht gespeicherter Hinweis'}});
 await act(()=>vi.advanceTimersByTimeAsync(3000));
 expect(screen.getByText('Die Recherche ist abgeschlossen.')).toBeTruthy();
 expect(input.value).toBe('Mein noch nicht gespeicherter Hinweis');
 fireEvent.click(within(screen.getByRole('navigation')).getByRole('button',{name:/Blickwinkel/}));
 expect(screen.getByLabelText('Unser Pitch').value).toBe('Der neue Blickwinkel');
 await act(()=>vi.advanceTimersByTimeAsync(9000));expect(reads).toBe(2);
});

it('does not cache pending card previews permanently',async()=>{
 let reads=0;
 vi.stubGlobal('fetch',vi.fn(async()=>json(++reads===1?topic:{...topic,deep_dive:'ready',situation:'Frische Recherche'})));
 const row={context_kind:'developed',context_id:975};
 const view=render(<DeepDive clientId={1} clientName="Qonto" row={row}/>);
 fireEvent.mouseEnter(screen.getByRole('button',{name:'Deep Dive'}));
 await screen.findByText('RAUTE schreibt den Deep Dive noch.');
 view.unmount();
 render(<DeepDive clientId={1} clientName="Qonto" row={row}/>);
 fireEvent.mouseEnter(screen.getByRole('button',{name:'Deep Dive'}));
 expect(await screen.findByText('Frische Recherche')).toBeTruthy();expect(reads).toBe(2);
});

it('opens the new-topic form when the overview requests it',async()=>{
 window.history.replaceState(null,'','/client/1/themen?develop=1');
 vi.stubGlobal('fetch',vi.fn(async url=>json(url.endsWith('/agenda')?{items:[]}:url.endsWith('/suggestions')?{status:'empty'}:{client:{name:'Qonto'},opportunities:[]})));
 render(<ThemenPage clientId={1}/>);
 await waitFor(()=>expect(screen.getByRole('button',{name:'+ Eigenes Thema'}).getAttribute('aria-expanded')).toBe('true'));
 expect(screen.getByRole('textbox',{name:'Recherchefokus'})).toBeTruthy();
});
