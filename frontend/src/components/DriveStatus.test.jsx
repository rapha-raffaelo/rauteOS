import React,{useState} from 'react';
import {render,screen,fireEvent,cleanup,waitFor} from '@testing-library/react';
import {afterEach,it,expect,vi} from 'vitest';
import {DriveStatus} from './DriveStatus.jsx';
import {ExportBox} from './AssetsPage.jsx';
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
const json=body=>({ok:true,headers:{get:()=>'application/json'},json:async()=>body});
const BASE='/api/v1/clients/1/assets/asset/7';
const CHANGED={url:'https://docs.google.com/document/d/doc-1/edit',changed:true,gone:false,modified_by:'Kundin Meier',
 modified_at:'2026-12-21T09:30:00+00:00',text:'Erster Absatz, vom Kunden geschärft.',resolved:1,
 comments:[{id:'c1',author:'Kundin Meier',text:'Bitte Zahl prüfen',quoted:'Erster Absatz',at:'2026-12-21T09:31:00Z',replies:[{author:'Lucas',text:'Mache ich'}]}]};
function Harness(){const [drive,setDrive]=useState(null);return <DriveStatus base={BASE} drive={drive} setDrive={setDrive}/>;}

it('shows what the client changed and commented in Drive, and the changed text on request',async()=>{
 const calls=[];
 vi.stubGlobal('fetch',vi.fn(async url=>{calls.push(url);return json({drive:CHANGED});}));
 render(<Harness/>);
 expect(await screen.findByText('In Drive geändert')).toBeTruthy();
 expect(screen.getByText(/von Kundin Meier am/)).toBeTruthy();
 expect(screen.getByText('1 offener Kommentar')).toBeTruthy();
 expect(screen.getByText('Bitte Zahl prüfen')).toBeTruthy();
 expect(screen.getByText('1 Kommentar erledigt')).toBeTruthy();
 expect(screen.queryByText(CHANGED.text)).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:'Fassung aus Drive anzeigen'}));
 expect(screen.getByText(CHANGED.text)).toBeTruthy();
 fireEvent.click(screen.getByRole('button',{name:'Jetzt abgleichen'}));
 await waitFor(()=>expect(calls.at(-1)).toBe(`${BASE}/drive?fresh=1`));
});

it('says nothing for a text that is not in Drive',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>json({drive:null})));
 const {container}=render(<Harness/>);
 await waitFor(()=>expect(fetch).toHaveBeenCalled());
 expect(container.textContent).toBe('');
});

it('offers Drive only for a released asset and never for a Thema',()=>{
 render(<ExportBox base={BASE} drive={true}/>);
 fireEvent.click(screen.getByRole('button',{name:'Exportieren'}));
 expect(screen.getByRole('button',{name:'In Drive ablegen'})).toBeTruthy();
 cleanup();
 render(<ExportBox base={BASE} drive={false}/>);
 fireEvent.click(screen.getByRole('button',{name:'Exportieren'}));
 expect(screen.queryByRole('button',{name:'In Drive ablegen'})).toBeNull();
 expect(screen.getByText('In Drive erst nach der Freigabe.')).toBeTruthy();
 cleanup();
 render(<ExportBox base="/api/v1/clients/1/themen/developed/3" label="Thema exportieren"/>);
 fireEvent.click(screen.getByRole('button',{name:'Thema exportieren'}));
 expect(screen.queryByRole('button',{name:'In Drive ablegen'})).toBeNull();
 expect(screen.queryByText('In Drive erst nach der Freigabe.')).toBeNull();
 expect(screen.getByText('Herunterladen')).toBeTruthy();
});

it('marks a document someone else worked on even when its text is the same',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>json({drive:{...CHANGED,changed:false,touched:true,comments:[],resolved:0}})));
 render(<Harness/>);
 expect(await screen.findByText(/In Drive bearbeitet, Text gleich/)).toBeTruthy();
 expect(screen.queryByRole('button',{name:'Fassung aus Drive anzeigen'})).toBeNull();
});
