import React from 'react';
import {render,screen,within} from '@testing-library/react';
import {it,expect,vi} from 'vitest';
import {AssetSources,Workspace} from './AssetsPage.jsx';

it('links original sources, deduplicates them and leaves unsafe links inert',()=>{
 const source={url:'https://example.org/study',title:'Originalstudie',source:'Fachmedium',published_at:'2026-12-22'};
 render(<AssetSources items={[source,source,{url:'javascript:alert(1)',title:'Ungültiger Link'}]}/>);
 expect(screen.getAllByRole('link')).toHaveLength(1);
 expect(screen.getByRole('link',{name:'Originalstudie'}).href).toBe(source.url);
 expect(screen.getByText('Ungültiger Link').tagName).toBe('SPAN');
 expect(screen.getByText(/Fachmedium · 22.12.2026/)).toBeTruthy();
});

it('keeps topic sources distinct from missing historical asset evidence',async()=>{
 const reply=body=>({ok:true,headers:{get:()=>'application/json'},json:async()=>body});
 vi.stubGlobal('fetch',vi.fn(async url=>reply(url.endsWith('/activation')?{texts:[{id:1,type:'asset',kind:'statement',title:'Entwurf',body:'Text',digest:'abc',evidence_sources:[]}],latest:null}:
  {id:7,title:'Thema',status:'draft',sources:[{url:'https://example.org/topic',title:'Themenquelle'}],contacts:[],contact_ids:[]})));
 try{
  render(<Workspace clientId={1} kind="developed" identity={7} initialText="asset-1"/>);
  expect(await screen.findByRole('link',{name:'Themenquelle'})).toBeTruthy();
  const asset=screen.getByRole('region',{name:'Quellen zum Asset'});
  expect(within(asset).queryByRole('link')).toBeNull();
  expect(within(asset).getByText('Für dieses Asset ist keine eigene Quellenliste gespeichert.')).toBeTruthy();
 }finally{vi.unstubAllGlobals();}
});
