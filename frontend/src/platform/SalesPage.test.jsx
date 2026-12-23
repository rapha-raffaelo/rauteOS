import React from 'react';
import {render,screen,fireEvent,cleanup,waitFor,within} from '@testing-library/react';
import {afterEach,it,expect,vi} from 'vitest';
import {SalesPage} from './WorklistPages.jsx';
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
const data={stages:[['lead','Lead'],['angebot','Angebot'],['gewonnen','Gewonnen']],pipeline:[
 {stage:'lead',label:'Lead',value:4900,deals:[{id:1,company:'Nordlicht',stage:'lead',value_eur:4900,reminders:[],meetings:[]}]},
 {stage:'angebot',label:'Angebot',value:0,deals:[]},{stage:'gewonnen',label:'Gewonnen',value:0,deals:[]}],open_value:4900};
function dragTo(stage){
 const store={};const transfer={setData:(k,v)=>{store[k]=v;},getData:k=>store[k]||'',effectAllowed:'',dropEffect:''};
 const card=screen.getByText('Nordlicht').closest('article');
 fireEvent.dragStart(card,{dataTransfer:transfer});
 const column=screen.getByRole('region',{name:stage});
 fireEvent.dragOver(column,{dataTransfer:transfer});
 fireEvent.drop(column,{dataTransfer:transfer});
 return column;
}
it('moves a card to an empty column, saves its phase and updates totals',async()=>{
 const fetch=vi.fn().mockResolvedValue({ok:true,json:async()=>({id:1,stage:'gewonnen'})});vi.stubGlobal('fetch',fetch);
 render(<SalesPage data={data}/>);
 expect(screen.queryByRole('button',{name:'→'})).toBeNull();
 const target=dragTo('Gewonnen');
 await waitFor(()=>expect(screen.getByRole('status').textContent).toContain('Gewonnen gespeichert'));
 expect(within(target).getByText('Nordlicht')).toBeTruthy();
 expect(screen.getByText('Offenes Potenzial: 0 € pro Monat')).toBeTruthy();
 expect(fetch.mock.calls[0][0]).toBe('/sales/1');
 expect(fetch.mock.calls[0][1].body.get('stage')).toBe('gewonnen');
});
it('restores the original column if saving fails',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:false,json:async()=>({error:'Speichern fehlgeschlagen'})}));
 render(<SalesPage data={data}/>);dragTo('Angebot');
 await screen.findByText('Speichern fehlgeschlagen');
 expect(within(screen.getByRole('region',{name:'Lead'})).getByText('Nordlicht')).toBeTruthy();
});
it('does not save drops in the current phase and retains the keyboard form',()=>{
 const fetch=vi.fn();vi.stubGlobal('fetch',fetch);render(<SalesPage data={data}/>);
 dragTo('Lead');expect(fetch).not.toHaveBeenCalled();
 fireEvent.click(screen.getByRole('button',{name:'Bearbeiten'}));
 expect(within(screen.getByRole('dialog')).getByLabelText('Phase').value).toBe('lead');
 expect(within(screen.getByRole('region',{name:'Lead'})).getByText('Nordlicht').closest('article').draggable).toBe(false);
});

it('opens editing outside the card and keeps activity forms out of the pipeline',()=>{
 render(<SalesPage data={data}/>);
 fireEvent.click(screen.getByRole('button',{name:'+ Erinnerung'}));
 const dialog=screen.getByRole('dialog',{name:'Nordlicht'});
 expect(within(dialog).getByLabelText('Fällig am')).toBeTruthy();
 expect(screen.getByRole('region',{name:'Lead'}).querySelector('.wl-form')).toBeNull();
 fireEvent.click(within(dialog).getByRole('button',{name:'Schließen'}));
 expect(screen.queryByRole('dialog')).toBeNull();
});
it('restores a rejected deal edit inside its dialog without creating another deal',()=>{
 render(<SalesPage data={{...data,error:'Ungültiges Datum',editing_deal_id:1,draft:{company:'Geändert',stage:'lead',next_step_on:'2027-01-25'}}}/>);
 const dialog=screen.getByRole('dialog',{name:'Nordlicht'});
 expect(within(dialog).getByLabelText('Unternehmen').value).toBe('Geändert');
 expect(within(dialog).getByLabelText('Am').value).toBe('25.01.2027');
 expect(screen.queryByRole('button',{name:'Deal anlegen'})).toBeNull();
});
it('changes phase directly without opening the editor',async()=>{
 const fetch=vi.fn().mockResolvedValue({ok:true,json:async()=>({id:1,stage:'angebot'})});vi.stubGlobal('fetch',fetch);
 render(<SalesPage data={data}/>);
 fireEvent.change(screen.getByRole('combobox',{name:'Phase · Nordlicht'}),{target:{value:'angebot'}});
 await waitFor(()=>expect(screen.getByRole('status').textContent).toContain('Angebot gespeichert'));
 expect(screen.queryByRole('dialog')).toBeNull();
});
