import React from 'react';
import { render, screen, fireEvent, cleanup } from '@testing-library/react';
import { afterEach, it, expect } from 'vitest';
import { SalesActivities } from './SalesActivities.jsx';
afterEach(cleanup);
const data = { today: '2026-12-20', me: 'lucas', team: [['lucas', 'Lucas'], ['raphael', 'Raphael']] };
const deal = { id: 7, company: 'Example', reminders: [{ id: 3, title: 'Nachfassen', due_on: '2026-12-19', assignees: ['lucas'], status: 'offen' }], meetings: [{ id: 4, title: 'Erstgespräch', starts_at: '2026-12-18T14:30', status: 'erledigt', note: 'Angebot folgt', participants: 'Lucas, Thomas' }] };
it('creates assigned reminders and meetings on the correct card', () => {
  render(<SalesActivities deal={deal} data={data} />);
  expect(screen.getByText('Überfällig')).toBeTruthy();
  fireEvent.click(screen.getByText('+ Erinnerung'));
  expect(screen.getByLabelText('Lucas').checked).toBe(true);
  expect(screen.getByLabelText('Titel').closest('form').getAttribute('action')).toBe('/sales/7/reminders');
  expect(screen.getByLabelText('Fällig am').required).toBe(true);
  fireEvent.click(screen.getByText('+ Meeting'));
  expect(screen.getByLabelText('Titel').closest('form').getAttribute('action')).toBe('/sales/7/meetings');
  expect(screen.getByLabelText('Datum').required).toBe(true);
  expect(screen.getByLabelText('Uhrzeit (Europe/Zurich)').type).toBe('time');
});
it('shows conversation history and lets users record outcomes', () => {
  render(<SalesActivities deal={deal} data={data} />);
  expect(screen.queryByText('Angebot folgt')).toBeNull();
  fireEvent.click(screen.getByText('Verlauf anzeigen'));
  expect(screen.getByText('Angebot folgt')).toBeTruthy();
  fireEvent.click(screen.getByText('Meeting bearbeiten'));
  expect(screen.getByLabelText('Status').value).toBe('erledigt');
  expect(screen.getByLabelText('Gesprächsnotizen / Ergebnis').value).toBe('Angebot folgt');
  expect(screen.getByLabelText('Titel').closest('form').getAttribute('action')).toBe('/sales/7/meetings/4');
});
it('keeps the entered values after validation fails', () => {
  render(<SalesActivities deal={deal} data={{...data, activity_draft: {deal_id: 7, kind: 'reminders', id: 3, values: {title: 'Später anrufen', due_on: '', assignees: ['raphael']}}}} />);
  expect(screen.getByLabelText('Titel').value).toBe('Später anrufen');
  expect(screen.getByLabelText('Raphael').checked).toBe(true);
  expect(screen.getByLabelText('Lucas').checked).toBe(false);
  expect(screen.getByLabelText('Titel').closest('form').getAttribute('action')).toBe('/sales/7/reminders/3');
});
