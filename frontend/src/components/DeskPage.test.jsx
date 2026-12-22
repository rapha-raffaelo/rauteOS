import React from 'react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import { DeskPage, briefing, firstName, cacheDesk, deskCacheKey, readCachedDesk } from './DeskPage.jsx';

vi.mock('./NewsRefresh.jsx',()=>({NewsRefresh:()=>null}));

const empty = {rows: [], decisions: [], in_flight: [], clients_active: 0, actions_month: 0,
  opportunities: 0, decisions_open: 0, twins_with_gaps: 0, twin_average: 0, timezone: 'Europe/Zurich'};
const row = {client: {id: 7, name: '<script>alert(1)</script>', industry: 'Energy'},
  twin: {percent: 20, profile_filled: 0, profile_total: 17,
    gaps: ['Profil unvollständig']}, actions_month: {released: 1, logged: 2, total: 3},
  actions_quarter: {total: 3}, promised_quarter: null, on_track: null, status: 'krise', opportunities: 2};
const reply = (body, status = 200) => ({ok: status === 200, status,
  headers: new Headers({'content-type': 'application/json'}), json: async () => body});
afterEach(() => vi.unstubAllGlobals());

describe('Desk', () => {
  it('loads the same-origin JSON contract and explains an empty portfolio', async () => {
    const fetch = vi.fn().mockResolvedValue(reply(empty)); vi.stubGlobal('fetch', fetch);
    render(<DeskPage />);
    expect(screen.getByRole('status').textContent).toContain('geladen');
    await screen.findByText('Noch kein Mandant angelegt.');
    expect(screen.getByRole('link', {name: /Mandant hinzufügen/}).getAttribute('href')).toBe('/mandant/neu');
    expect(fetch.mock.calls[0][0]).toBe('/api/v1/desk');
    expect(fetch.mock.calls[0][1].credentials).toBe('same-origin');
  });

  it('shows delivery counts, unknown contracts and crisis status without interpreting client text as markup', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(reply({...empty, rows: [row], clients_active: 1,
      twins_with_gaps: 1, actions_month: 3})));
    const {container} = render(<DeskPage />);
    await screen.findByText('nicht hinterlegt');
    expect(screen.getByText('Krise offen')).toBeTruthy();
    expect(screen.getAllByText(row.client.name)).toHaveLength(2);
    expect(container.querySelector('script')).toBeNull();
    expect(container.querySelector('td[title]').textContent).toBe('3');
    const form = container.querySelector('form');
    expect(form.getAttribute('action')).toBe('/desk/action');
    expect(form.getAttribute('method')).toBe('post');
    expect(new FormData(form).get('client_id')).toBe('7');
    expect(new FormData(form).get('redirect_to')).toBe('/desk');
  });

  it('renders a zero contract as measured and dates in the server timezone', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(reply({...empty,
      rows: [{...row, promised_quarter: 0, on_track: true}],
      top_news: [{client: row.client, title: 'Released', source: 'Handelsblatt', url: 'https://ex.de/a', importance: 7,
        published_at: '2026-09-08T23:30:00Z', href: '/client/7/medien'}]})));
    render(<DeskPage />);
    await screen.findByText('0 / 3');
    expect(screen.queryByText('nicht hinterlegt')).toBeNull();
    expect(screen.getByText('09.09.')).toBeTruthy();
  });

  it('offers sign-in on session expiry instead of showing a login page as data', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(reply(null, 401)));
    render(<DeskPage translations={{'Sitzung abgelaufen.': 'Session expired.'}} />);
    await screen.findByText('Session expired.');
    expect(screen.getByRole('link', {name: 'Anmelden'}).getAttribute('href')).toBe('/login?next=/desk');
  });

  it('retries a failed request and keeps a classic-page escape route', async () => {
    const fetch = vi.fn().mockRejectedValueOnce(new Error('network')).mockResolvedValueOnce(reply(empty));
    vi.stubGlobal('fetch', fetch); render(<DeskPage />);
    fireEvent.click(await screen.findByRole('button', {name: 'Erneut versuchen'}));
    await screen.findByText('Noch kein Mandant angelegt.');
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it('rejects an HTML error response and cancels an outstanding request on navigation', async () => {
    const fetch = vi.fn().mockResolvedValue({ok: true, status: 200,
      headers: new Headers({'content-type': 'text/html'})});
    vi.stubGlobal('fetch', fetch);
    const {unmount} = render(<DeskPage />);
    await screen.findByRole('alert');
    expect(screen.getByRole('link', {name: 'Klassischen Desk öffnen'}).getAttribute('href')).toBe('/desk?view=classic');
    unmount();
    await waitFor(() => expect(fetch.mock.calls[0][1].signal.aborted).toBe(true));
  });

  it('links every figure to the list it counts and opens tasks without completion controls', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(reply({...empty, rows: [row], decisions_open: 1,
      tasks_open: 1, tasks: [{id: 4, client: null, title: 'Pitch', priority: 'hoch', due_on: null, href: '/aufgaben#task-4'}],
      decisions: [{client: row.client, kind: 'kundenfreigabe', title: 'Brief', detail: '', since: null, href: '/client/7/x'}]})));
    const {container} = render(<DeskPage />);
    await screen.findByText('Pitch');
    const hrefs = [...container.querySelectorAll('.desk-focus__figures a.desk-focus__row')].map((a) => a.getAttribute('href'));
    expect(hrefs).toEqual(['/aufgaben?board=all', '/aufgaben?workspace=decisions', '#mandanten']);
    expect(screen.queryByRole('button', {name: 'Erledigt: Pitch'})).toBeNull();
    expect(screen.getByRole('link', {name: /Pitch/}).getAttribute('href')).toBe('/aufgaben#task-4');
    const decision = screen.getByRole('link', {name: /Brief.*Prüfen/});
    expect(decision.getAttribute('href')).toBe('/client/7/x');
    expect(decision.querySelector('.task__box')).toBeNull();
    expect(screen.getByRole('link', {name: /Kundenfreigaben/}).getAttribute('href')).toBe('/aufgaben?workspace=decisions');
  });

  it('lists the open, not yet activated Themen and the top news of Medien', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(reply({...empty, rows: [row], opportunities: 2,
      chances: [{client: row.client, kind: 'developed', origin: 'medien', title: 'EZB verschärft Kreditbedingungen', status: 'draft',
        since: '2026-11-04T08:00:00Z', href: '/client/7/themen#thema-developed-3'},
        {client: row.client, kind: 'developed', title: 'Schon aktiviert', status: 'active', since: null, href: '/client/7/assets'}],
      top_news: [{client: row.client, title: 'Qonto wächst', source: 'Handelsblatt', url: 'https://ex.de/q', importance: 8,
        published_at: '2026-11-04T08:00:00Z', href: '/client/7/medien'}]})));
    render(<DeskPage />);
    const link = await screen.findByRole('link', {name: /EZB verschärft Kreditbedingungen/});
    expect(link.getAttribute('href')).toBe('/client/7/themen#thema-developed-3');
    expect(link.textContent).toContain('★ Aus Medien');
    expect(screen.queryByText('Schon aktiviert')).toBeNull();
    expect(screen.getByRole('link', {name: 'Qonto wächst'}).getAttribute('href')).toBe('https://ex.de/q');
    expect(screen.getByRole('link', {name: /Alle Medien/}).getAttribute('href')).toBe('/medien');
  });
});

describe('Briefing', () => {
  const t = (text) => text;
  it('names the open decisions, a crisis from the figures', () => {
    const decision = (id, name, kind) => ({client: {id, name}, kind, title: 'x', detail: '', since: null, href: '#'});
    const text = briefing({...empty, decisions_open: 3, opportunities: 2,
      rows: [{...row, client: {id: 9, name: 'Qonto'}, status: 'krise'}],
      decisions: [decision(1, 'Zenchef', 'kundenfreigabe'), decision(1, 'Zenchef', 'freigabe'), decision(2, 'Qonto', 'impuls')]}, t);
    expect(text.lead).toBe('3 offene Entscheidungen');
    expect(text.rest).toBe('Krise offen bei Qonto. Zenchef wartet auf eine Kundenfreigabe. Qonto hat ein neues Thema.');
    expect(text.rest).not.toMatch(/\u2014/);
  });
  it('names tasks that are due', () => {
    const text = briefing({...empty, timezone: 'Europe/Berlin', tasks: [{id: 1, title: 'x', priority: 'hoch', due_on: '2000-01-01', href: '#'}]}, t);
    expect(text.rest).toBe('1 Aufgabe ist heute fällig oder überfällig.');
  });
  it('takes a first name only from an address that starts with one', () => {
    expect(firstName('lucas@raute-kopf.com')).toBe('Lucas');
    expect(firstName('lucas.neurauter@raute-kopf.com')).toBe('Lucas');
    expect(firstName('r.mankopf@raute-kopf.com')).toBe('');
    expect(firstName(null)).toBe('');
    expect(firstName('raphaelmankopf@gmail.com')).toBe('');
    expect(firstName('raphaelmankopf@gmail.com', 'Raphael')).toBe('Raphael');
  });
});

describe('Automatische Entscheidungsvorlage', () => {
  it('creates decision support without manual briefing controls', async () => {
    const support={kind:'decision_support',decision:'Zenchef: Freigabe klären',options:['Kundenantwort abwarten','Gezielt nachfassen'],recommendation:'Nachfassen, ohne eine Freigabe vorwegzunehmen.',missing:'Die Kundenantwort fehlt.'};
    const fetch=vi.fn(url=>Promise.resolve(reply(url.endsWith('/briefing')?support:{...empty,decisions_open:1})));
    vi.stubGlobal('fetch',fetch);
    render(<DeskPage/>);
    await screen.findAllByText(support.recommendation);
    const details = screen.getByText('Details zur Entscheidung').closest('details');
    expect(details.open).toBe(false);
    expect(within(details).getByText(support.missing)).toBeTruthy();
    expect(fetch.mock.calls.filter(([url])=>url.endsWith('/briefing'))).toHaveLength(1);
    expect(screen.queryByRole('button',{name:'Neu formulieren'})).toBeNull();
    expect(screen.queryByRole('link',{name:'Briefing vertiefen'})).toBeNull();
    expect(screen.getByRole('link',{name:'Entscheidungen ansehen'})).toBeTruthy();
  });
  it('reuses available decision support without another model request', async () => {
    const support={kind:'decision_support',decision:'Freigabe klären',options:['Abwarten'],recommendation:'Kundenantwort abwarten.',missing:'Kundenantwort'};
    const fetch=vi.fn(()=>Promise.resolve(reply({...empty,decisions_open:1,briefing_ai:support})));
    vi.stubGlobal('fetch',fetch);render(<DeskPage/>);
    await screen.findAllByText(support.recommendation);
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});
it('shows task priority and status on the prioritized card',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(reply({...empty,rows:[row],clients_active:1,tasks:[{id:1,title:'Meine Aufgabe',priority:'hoch',status:'review',assignees:['Raphael'],href:'/aufgaben?aufgabe=1'}]})));
 render(<DeskPage/>);await screen.findByText('Meine Aufgabe');
 expect(screen.getByText('⚑ Hoch')).toBeTruthy();expect(screen.getByText('Review')).toBeTruthy();
});

it('keeps topics beyond the fifth item in a keyboard-accessible scrolling region', async()=>{
 const chances=Array.from({length:12},(_,i)=>({client:row.client,kind:'developed',status:'draft',title:`Thema ${i+1}`,since:i===0?'2026-11-18T12:00:00Z':'2026-11-17T12:00:00Z',href:`/client/7/themen#${i}`}));
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(reply({...empty,rows:[row],chances})));
 render(<DeskPage/>);
 await screen.findByText('Thema 12');
 const region=screen.getByRole('region',{name:'Potenzielle Themen – neueste zuerst'});
 expect(region.tabIndex).toBe(0);
 expect(region.querySelectorAll('a')).toHaveLength(12);
 expect(region.querySelector('time').dateTime).toBe('2026-11-18T12:00:00Z');
});

it('expands all waiting replies rather than routing the count to only one item', async()=>{
 const in_flight=[
  {client:{id:7,name:'Qonto'},title:'Antwort zum Pitch',state:'raus',href:'/client/7/themen?kind=developed&context=1&step=pitches'},
  {client:{id:9,name:'Zenchef'},title:'Antwort zum Interview',state:'raus',href:'/client/9/themen?kind=developed&context=2&step=pitches'},
  {client:{id:7,name:'Qonto'},title:'Noch ein Entwurf',state:'entwurf',href:'/client/7/assets'}];
 vi.stubGlobal('fetch',vi.fn().mockResolvedValue(reply({...empty,in_flight})));
 render(<DeskPage/>);
 const title=await screen.findByText('Warten auf Antwort');
 const summary=title.closest('summary');
 expect(summary.textContent).toContain('2 Vorgänge');
 expect(summary.closest('a')).toBeNull();
 fireEvent.click(summary);
 expect(summary.parentElement.open).toBe(true);
 const links=within(screen.getByRole('region',{name:'Offene Rückmeldungen'})).getAllByRole('link');
 expect(links.map(link=>link.getAttribute('href'))).toEqual(in_flight.slice(0,2).map(item=>item.href));
 expect(screen.queryByText('Noch ein Entwurf')).toBeNull();
});

describe('Desk cache', () => {
  const signIn = (user) => {
    const tag = document.createElement('script');
    tag.id = 'react-shell-data'; tag.type = 'application/json'; tag.textContent = JSON.stringify({user});
    document.body.appendChild(tag);
    return () => tag.remove();
  };
  afterEach(() => window.localStorage.clear());

  it('paints the last Desk at once and replaces it with the fresh one', async () => {
    const leave = signIn('R.Mankopf@raute-kopf.com');
    cacheDesk({...empty, decisions_open: 5}, deskCacheKey());
    let answer; vi.stubGlobal('fetch', vi.fn(() => new Promise((resolve) => { answer = resolve; })));
    render(<DeskPage />);
    expect(screen.queryByText('Desk wird geladen…')).toBeNull();
    expect(screen.getByText('Noch kein Mandant angelegt.')).toBeTruthy();
    answer(reply({...empty, decisions_open: 2}));
    await waitFor(() => expect(readCachedDesk().decisions_open).toBe(2));
    leave();
  });

  it('keeps one person\'s Desk from another and forgets a day-old one', () => {
    cacheDesk(empty, deskCacheKey('r.mankopf@raute-kopf.com'), 0);
    expect(readCachedDesk(deskCacheKey('l.neurauter@raute-kopf.com'), 1)).toBeNull();
    expect(readCachedDesk(deskCacheKey('r.mankopf@raute-kopf.com'), 1)).toEqual(empty);
    expect(readCachedDesk(deskCacheKey('r.mankopf@raute-kopf.com'), 25 * 3600e3)).toBeNull();
    expect(deskCacheKey('')).toBe('');
  });

  it('drops the saved Desk when the session has ended', async () => {
    const leave = signIn('r.mankopf@raute-kopf.com');
    cacheDesk(empty, deskCacheKey());
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(reply({}, 401)));
    render(<DeskPage />);
    await screen.findByText('Sitzung abgelaufen.');
    expect(readCachedDesk()).toBeNull();
    leave();
  });
});
