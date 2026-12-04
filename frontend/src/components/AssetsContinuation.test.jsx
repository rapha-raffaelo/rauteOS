import React from 'react';
import {act,cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {AssetsPage,Editor,Workspace} from './AssetsPage.jsx';

const json=body=>({ok:true,headers:{get:()=>'application/json'},json:async()=>body});
const text=(id,extra={})=>({id,type:'asset',kind:'statement',title:`Asset ${id}`,body:`Gespeicherter Text ${id}`,digest:String(id).repeat(64),...extra});
const detail={id:7,status:'active',title:'Thema A',revision:1,storyline:'Ein konkreter Ansatz',contacts:[],contact_ids:[]};
const board={client:{id:1,name:'Kunde'},opportunities:[7,8].map(id=>({context_id:id,context_kind:'developed',title:`Thema ${id}`,status:'active'}))};
function requests(data={texts:[text(1),text(2)],latest:null}){
 vi.stubGlobal('fetch',vi.fn(async url=>json(url.endsWith('/opportunities')?board:url.endsWith('/activation')?data:detail)));
}
beforeEach(()=>{
 vi.stubGlobal('confirm',vi.fn(()=>false));
 HTMLDialogElement.prototype.showModal=function(){this.setAttribute('open','');};
 HTMLDialogElement.prototype.close=function(){this.removeAttribute('open');};
});
afterEach(()=>{cleanup();vi.restoreAllMocks();vi.unstubAllGlobals();window.history.replaceState(null,'','/');});

it('opens an exact pitch bookmark and exposes the same topic delivery workflow',async()=>{
 requests({texts:[text(9,{type:'outreach',kind:'pitch'})],latest:null});
 render(<AssetsPage clientId={1} params={new URLSearchParams('kind=developed&context=7&text=outreach-9')}/>);
 expect((await screen.findByLabelText('Text')).value).toBe('Gespeicherter Text 9');
 expect(screen.getByRole('link',{name:'Zu Pitches & Versand →'}).getAttribute('href')).toBe('/client/1/themen?kind=developed&context=7&step=pitches&text=outreach-9');
 expect(screen.getByRole('link',{name:'Themenworkflow →'}).getAttribute('href')).toBe('/client/1/themen?kind=developed&context=7&step=anlass');
 expect(screen.queryByRole('button',{name:'Senden · bald'})).toBeNull();
});

it('keeps edited text when switching assets is cancelled and only discards after confirmation',async()=>{
 requests();render(<Workspace clientId={1} kind="developed" identity={7} initialText="asset-1"/>);
 fireEvent.change(await screen.findByLabelText('Text'),{target:{value:'Meine ungespeicherte Fassung'}});
 const other=within(screen.getByRole('region',{name:'Assets zu diesem Thema'})).getByRole('button',{name:/Asset 2.*Offen/});
 fireEvent.click(other);
 expect(confirm).toHaveBeenCalledOnce();
 expect(screen.getByLabelText('Text').value).toBe('Meine ungespeicherte Fassung');
 const unload=new Event('beforeunload',{cancelable:true});window.dispatchEvent(unload);expect(unload.defaultPrevented).toBe(true);
 confirm.mockReturnValue(true);fireEvent.click(other);
 expect(screen.getByLabelText('Text').value).toBe('Gespeicherter Text 2');
});

it('guards switching active topics when an asset has unsaved changes',async()=>{
 requests();render(<AssetsPage clientId={1} params={new URLSearchParams('kind=developed&context=7&text=asset-1')}/>);
 fireEvent.change(await screen.findByLabelText('Text'),{target:{value:'Noch nicht speichern'}});
 const other=screen.getByRole('tab',{name:/Thema 8/});fireEvent.click(other);
 expect(other.getAttribute('aria-selected')).toBe('false');
 expect(screen.getByLabelText('Text').value).toBe('Noch nicht speichern');
 confirm.mockReturnValue(true);fireEvent.click(other);
 await waitFor(()=>expect(other.getAttribute('aria-selected')).toBe('true'));
 expect(screen.getByLabelText('Text').value).toBe('Gespeicherter Text 1');
});

it('does not replace unsaved edits when a new generation finishes',async()=>{
 let poll,latest=null,texts=[text(1)];
 const interval=globalThis.setInterval;
 vi.spyOn(globalThis,'setInterval').mockImplementation((fn,delay,...args)=>{if(delay===2500){poll=fn;return 0;}return interval(fn,delay,...args);});
 vi.stubGlobal('fetch',vi.fn(async(url,options={})=>{
  if(options.method==='POST'){latest={id:4,status:'running',kind:'statement',operation:'generate',started_at:new Date().toISOString()};return json(latest);}
  return json(url.endsWith('/activation')?{texts,latest}:detail);
 }));
 render(<Workspace clientId={1} kind="developed" identity={7} initialText="asset-1"/>);
 fireEvent.change(await screen.findByLabelText('Text'),{target:{value:'Nicht verlieren'}});
 fireEvent.click(within(screen.getByRole('group',{name:'Asset wählen'})).getByRole('button',{name:/^Statement/}));
 fireEvent.click(screen.getByRole('button',{name:'Statement schreiben lassen'}));
 await waitFor(()=>expect(poll).toBeTypeOf('function'));
 texts=[text(2),text(1)];latest={...latest,status:'complete'};
 await act(async()=>{poll();});
 expect(screen.getByLabelText('Text').value).toBe('Nicht verlieren');
 expect(screen.getByRole('status').textContent).toContain('Das neue Asset ist fertig');
 expect(screen.getByRole('button',{name:'Asset 2 in den Papierkorb'})).toBeTruthy();
});

it('describes a running claims check accurately, including after reloading',async()=>{
 requests({texts:[text(1)],latest:{id:4,status:'running',kind:'statement',operation:'check',started_at:new Date().toISOString()}});
 render(<Workspace clientId={1} kind="developed" identity={7} initialText="asset-1"/>);
 expect(await screen.findByRole('dialog',{name:'Aussagen werden geprüft…'})).toBeTruthy();
 expect(screen.getByRole('progressbar',{name:'Aussagen werden geprüft'})).toBeTruthy();
 expect(screen.queryByRole('dialog',{name:/RAUTE schreibt/})).toBeNull();
});

it('distinguishes approval, outdated approval and actual delivery',()=>{
 const row=text(1,{approval:{status:'approved',stale:false,digest:'1'.repeat(64)}});
 const {rerender}=render(<Editor text={row} path="p" onSaved={()=>{}}/>);
 expect(screen.getByText('Freigegeben')).toBeTruthy();
 rerender(<Editor text={{...row,approval:{...row.approval,stale:true}}} path="p" onSaved={()=>{}}/>);
 expect(screen.getByText('Freigabe erneuern')).toBeTruthy();
 rerender(<Editor text={{...row,type:'outreach',kind:'pitch',released_at:'2026-12-04'}} path="p" onSaved={()=>{}}/>);
 expect(screen.getByText('Versendet')).toBeTruthy();
});
