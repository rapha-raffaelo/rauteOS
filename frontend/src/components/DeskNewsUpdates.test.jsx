import React from 'react';
import { it, expect, vi, afterEach } from 'vitest';
import { render, screen, fireEvent, act } from '@testing-library/react';
import { DeskPage } from './DeskPage.jsx';
vi.mock('./NewsRefresh.jsx', () => ({NewsRefresh: ({onActiveChange}) =>
  <button onClick={() => onActiveChange(true)}>Testlauf starten</button>}));
const board = {rows: [], decisions: [], in_flight: [], clients_active: 0, actions_month: 0,
  opportunities: 0, decisions_open: 0, twins_with_gaps: 0, twin_average: 0,
  timezone: 'Europe/Berlin', top_news: []};
const article = {client: {id: 1, name: 'Kunde'}, title: 'Neue Meldung', source: 'Medium',
  url: 'https://example.com/news', href: '/client/1/medien', published_at: new Date().toISOString(), importance: 8};
const reply = body => ({ok: true, status: 200, headers: new Headers({'content-type': 'application/json'}), json: async () => body});
afterEach(() => {vi.useRealTimers(); vi.unstubAllGlobals();});
it('shows saved articles during an active run and retains them after a transient polling failure', async () => {
  const fetch = vi.fn().mockImplementation(url => url === '/api/v1/desk' ? Promise.resolve(reply(board)) : Promise.resolve(reply([article])));
  vi.stubGlobal('fetch', fetch);
  const {unmount} = render(<DeskPage />);
  fireEvent.click(await screen.findByRole('button', {name: 'Testlauf starten'}));
  await screen.findByText('Neue Meldung');
  expect(fetch.mock.calls.filter(([url]) => url === '/api/v1/desk')).toHaveLength(1);
  vi.useFakeTimers();
  // Restart the effect with a fresh mount so its interval uses fake timers.
  unmount();
  const mounted = render(<DeskPage />);
  await act(async () => {});
  fireEvent.click(screen.getByRole('button', {name: 'Testlauf starten'}));
  await act(async () => {});
  fetch.mockRejectedValue(new Error('network'));
  await act(async () => {await vi.advanceTimersByTimeAsync(10000);});
  expect(screen.getByText('Neue Meldung')).toBeTruthy();
  const calls = fetch.mock.calls.length;
  mounted.unmount();
  await vi.advanceTimersByTimeAsync(10000);
  expect(fetch).toHaveBeenCalledTimes(calls);
});
