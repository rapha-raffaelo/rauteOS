import React from 'react';
import {render,screen,fireEvent,cleanup} from '@testing-library/react';
import {afterEach,it,expect} from 'vitest';
import {SalesDateField,SalesMeetingDate} from './SalesDateField.jsx';
afterEach(cleanup);
it('accepts German input and submits an ISO date, rejecting impossible dates',()=>{
 const {container}=render(<form><SalesDateField name="due_on" label="Fällig am" required/></form>);
 const input=screen.getByLabelText('Fällig am');
 fireEvent.change(input,{target:{value:'29.02.2028'}});
 expect(new FormData(container.querySelector('form')).get('due_on')).toBe('2028-02-29');
 expect(input.checkValidity()).toBe(true);
 fireEvent.change(input,{target:{value:'29.02.2027'}});
 expect(input.checkValidity()).toBe(false);
 expect(new FormData(container.querySelector('form')).get('due_on')).toBe('');
});
it('jumps to a year and month and selects a day without stepping through months',()=>{
 const {container}=render(<SalesDateField name="date" label="Am" value="2026-12-23"/>);
 fireEvent.click(screen.getByRole('button',{name:'Am: Kalender öffnen'}));
 fireEvent.change(screen.getByLabelText('Jahr'),{target:{value:'2029'}});
 fireEvent.change(screen.getByLabelText('Monat'),{target:{value:'0'}});
 fireEvent.click(screen.getByRole('button',{name:'25.01.2029'}));
 expect(screen.getByLabelText('Am').value).toBe('25.01.2029');
 expect(container.querySelector('[name=date]').value).toBe('2029-01-25');
 expect(screen.queryByLabelText('Monat')).toBeNull();
});
it('combines date and time in the existing meeting payload',()=>{
 const {container}=render(<form><SalesMeetingDate value="2027-01-25T14:30"/></form>);
 fireEvent.change(screen.getByLabelText('Datum'),{target:{value:'26.01.2027'}});
 fireEvent.change(screen.getByLabelText('Uhrzeit (Europe/Zurich)'),{target:{value:'09:15'}});
 expect(new FormData(container.querySelector('form')).get('starts_at')).toBe('2027-01-26T09:15');
});
