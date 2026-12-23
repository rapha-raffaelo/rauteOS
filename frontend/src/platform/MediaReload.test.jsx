import React from 'react';
import {render,screen,fireEvent,cleanup} from '@testing-library/react';
import {afterEach,it,expect} from 'vitest';
import {MediaReload} from './MediaReload.jsx';
afterEach(cleanup);
it('submits selected days and separate customer search preferences',()=>{
 render(<MediaReload data={{clients:[{id:1,name:'Alpha',active:true,keywords:['Solar']},{id:2,name:'Beta',active:true,keywords:[]}],run_active:false}}/>);
 fireEvent.click(screen.getByText(/Kunden auswählen/));
 fireEvent.click(screen.getByLabelText('Beta'));
 fireEvent.click(screen.getByText('Alpha · Suche anpassen'));
 fireEvent.click(screen.getByLabelText('Unternehmensname und Aliasse'));
 const form=screen.getByRole('button',{name:'Auswahl nachladen'}).closest('form');
 const payload=new FormData(form);
 expect(payload.getAll('days')).toHaveLength(1);
 expect(JSON.parse(payload.get('choices'))).toEqual([{id:1,company:false,keywords:['Solar']}]);
 fireEvent.click(screen.getByText('Auswahl leeren'));
 expect(screen.getByRole('button',{name:'Auswahl nachladen'}).disabled).toBe(true);
});

// A fixed local date also covers the reported December range independently of CI's clock.
import {vi,beforeEach} from 'vitest';
beforeEach(()=>{vi.useFakeTimers({toFake:['Date']});vi.setSystemTime(new Date(2026,11,23,12));});
afterEach(()=>vi.useRealTimers());
const data={clients:[{id:1,name:'Alpha',active:true,keywords:[]}],run_active:false};
function sentDays(){return new FormData(screen.getByRole('button',{name:'Auswahl nachladen'}).closest('form')).getAll('days');}
function pick(day){fireEvent.click(screen.getByRole('button',{name:day}));}

it('selects the complete interval with two clicks and synchronizes the date fields',()=>{
 render(<MediaReload data={data}/>);
 pick('2026-12-01');pick('2026-12-23');
 expect(screen.getByLabelText('Von').value).toBe('2026-12-01');
 expect(screen.getByLabelText('Bis').value).toBe('2026-12-23');
 expect(sentDays()).toHaveLength(23);
 expect(sentDays()[0]).toBe('2026-12-01');
 expect(sentDays().at(-1)).toBe('2026-12-23');
 for(let day=1;day<=23;day++)expect(screen.getByRole('button',{name:`2026-12-${String(day).padStart(2,'0')}`}).getAttribute('aria-pressed')).toBe('true');
});

it('updates the calendar and submitted interval immediately when Von/Bis changes',()=>{
 render(<MediaReload data={data}/>);
 fireEvent.change(screen.getByLabelText('Von'),{target:{value:'2026-12-01'}});
 fireEvent.change(screen.getByLabelText('Bis'),{target:{value:'2026-12-03'}});
 expect(sentDays()).toEqual(['2026-12-01','2026-12-02','2026-12-03']);
 expect(screen.getByRole('button',{name:'2026-12-02'}).getAttribute('aria-pressed')).toBe('true');
 expect(screen.getByRole('button',{name:'2026-12-23'}).getAttribute('aria-pressed')).toBe('false');
 expect(screen.queryByRole('button',{name:'Zeitraum auswählen'})).toBeNull();
});

it('accepts reverse clicks and starts a fresh interval after a completed selection',()=>{
 render(<MediaReload data={data}/>);
 pick('2026-12-23');pick('2026-12-21');
 expect(sentDays()).toEqual(['2026-12-21','2026-12-22','2026-12-23']);
 pick('2026-12-05');
 expect(sentDays()).toEqual(['2026-12-05']);
 pick('2026-12-07');expect(sentDays()).toEqual(['2026-12-05','2026-12-06','2026-12-07']);
});

it('keeps selection while navigating months and supports intervals across month boundaries',()=>{
 render(<MediaReload data={data}/>);
 pick('2026-12-03');
 fireEvent.click(screen.getByRole('button',{name:'Vorheriger Monat'}));
 pick('2026-11-29');
 expect(screen.getByLabelText('Von').value).toBe('2026-11-29');
 expect(screen.getByLabelText('Bis').value).toBe('2026-12-03');
 expect(sentDays()).toEqual(['2026-11-29','2026-11-30','2026-12-01','2026-12-02','2026-12-03']);
});

it('clears or resets both representations and never submits an invalid or oversized interval',()=>{
 render(<MediaReload data={data}/>);
 fireEvent.click(screen.getByRole('button',{name:'Auswahl leeren'}));
 expect(screen.getByLabelText('Von').value).toBe('');expect(screen.getByLabelText('Bis').value).toBe('');
 expect(sentDays()).toEqual([]);
 fireEvent.click(screen.getByRole('button',{name:'Heute'}));
 expect(screen.getByLabelText('Von').value).toBe('2026-12-23');expect(screen.getByLabelText('Bis').value).toBe('2026-12-23');
 fireEvent.change(screen.getByLabelText('Von'),{target:{value:'2026-09-25'}});
 expect(sentDays()).toHaveLength(90);
 fireEvent.change(screen.getByLabelText('Von'),{target:{value:'2026-09-24'}});
 expect(sentDays()).toEqual([]);expect(screen.getByRole('alert').textContent).toContain('90 Tage');
 expect(screen.getByRole('button',{name:'Auswahl nachladen'}).disabled).toBe(true);
 fireEvent.click(screen.getByRole('button',{name:'Heute'}));
 fireEvent.change(screen.getByLabelText('Bis'),{target:{value:'2026-12-24'}});
 expect(sentDays()).toEqual([]);expect(screen.getByRole('alert')).toBeTruthy();
});

it('a direct date-field edit finishes the pending calendar selection',()=>{
 render(<MediaReload data={data}/>);
 pick('2026-12-01');
 fireEvent.change(screen.getByLabelText('Bis'),{target:{value:'2026-12-10'}});
 expect(sentDays()).toHaveLength(10);
 pick('2026-12-20');pick('2026-12-22');
 expect(sentDays()).toEqual(['2026-12-20','2026-12-21','2026-12-22']);
});
