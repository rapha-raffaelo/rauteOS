import React from 'react';
import {render,screen,within,cleanup,fireEvent} from '@testing-library/react';
import {afterEach,expect,it,vi} from 'vitest';
import {TasksPage} from './TaskManager.jsx';
afterEach(()=>{cleanup();vi.restoreAllMocks();window.history.replaceState(null,'','/aufgaben');});
const today=new Date().toLocaleDateString('en-CA');
const base={team:[{key:'raphael',name:'Raphael'},{key:'lucas',name:'Lucas'}],me:'lucas',
  clients:[{id:1,name:'Qonto'}],priorities:[['hoch','Hoch'],['mittel','Mittel'],['niedrig','Niedrig']],decisions:[],
  tasks:[
    {id:1,title:'Pitch Qonto',status:'offen',priority:'hoch',due_on:today,assignees:['lucas'],client:{id:1,name:'Qonto'},note:'',context_href:''},
    {id:2,title:'Medienliste',status:'offen',priority:'mittel',due_on:null,assignees:['raphael'],client:null,note:'',context_href:''},
    {id:3,title:'Alt',status:'erledigt',priority:'mittel',due_on:null,assignees:[],client:null,note:'',context_href:''}]};

it('defaults to four columns and creates a task in the selected status',()=>{
  render(<TasksPage data={base}/>);
  for(const name of ['Offen','In Arbeit','Review','Done']) expect(screen.getByRole('region',{name})).toBeTruthy();
  fireEvent.click(within(screen.getByRole('region',{name:'Review'})).getByRole('button',{name:/Aufgabe hinzufügen/}));
  const form=screen.getByLabelText('Aufgabe hinzufügen').closest('form');
  expect(new FormData(form).get('status')).toBe('review');
  fireEvent.click(within(form).getByLabelText('@Lucas'));
  expect(new FormData(form).getAll('assignees')).toEqual(['lucas']);
});
it('supports both internal and client tasks from the same creation form',()=>{
  render(<TasksPage data={base}/>);
  fireEvent.click(screen.getByRole('button',{name:'+ Neue Aufgabe'}));
  const form=screen.getByLabelText('Aufgabe hinzufügen').closest('form');
  expect(new FormData(form).get('client_id')).toBe('');
  fireEvent.change(within(form).getByLabelText('Bereich'),{target:{value:'kunde'}});
  fireEvent.change(within(form).getByLabelText('Kunde auswählen'),{target:{value:'1'}});
  expect(new FormData(form).get('client_id')).toBe('1');
  fireEvent.change(within(form).getByLabelText('Bereich'),{target:{value:'intern'}});
  expect(new FormData(form).get('client_id')).toBe('');
});
it('filters by customer and preserves its default in inline creation',()=>{
  window.history.replaceState(null,'','/aufgaben?liste=kunde%3A1');
  render(<TasksPage data={base}/>);
  expect(screen.getByText('Pitch Qonto')).toBeTruthy();
  expect(screen.queryByText('Medienliste')).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'+ Neue Aufgabe'}));
  expect(new FormData(screen.getByLabelText('Aufgabe hinzufügen').closest('form')).get('client_id')).toBe('1');
  expect(screen.queryByText('Mir zugewiesen')).toBeNull();
});
it('submits status immediately and supports search across the board',()=>{
  const submit=vi.spyOn(HTMLFormElement.prototype,'requestSubmit').mockImplementation(()=>{});
  render(<TasksPage data={base}/>);
  const move=screen.getByLabelText('Status: Pitch Qonto').closest('form');
  fireEvent.change(screen.getByLabelText('Status: Pitch Qonto'),{target:{value:'review'}});
  expect(new FormData(move).get('status')).toBe('review');
  expect(submit).toHaveBeenCalledOnce();
  expect(screen.queryByRole('button',{name:'Ändern'})).toBeNull();
  expect(new FormData(move).get('redirect_to')).toBe('/aufgaben');
  fireEvent.change(screen.getByLabelText('Aufgaben suchen'),{target:{value:'Medienliste'}});
  expect(screen.queryByText('Pitch Qonto')).toBeNull();
  expect(screen.getByText('Medienliste')).toBeTruthy();
});
it('retains list mode and edits assignments and review status in the drawer',()=>{
  window.history.replaceState(null,'','/aufgaben?ansicht=liste&aufgabe=2');
  render(<TasksPage data={base}/>);
  expect(screen.queryByRole('region',{name:'Review'})).toBeNull();
  const detail=screen.getByRole('complementary',{name:'Aufgabe bearbeiten'});
  expect(within(detail).getByLabelText('@Raphael').checked).toBe(true);
  expect(within(detail).getByLabelText('@Lucas').checked).toBe(false);
  fireEvent.change(within(detail).getByLabelText('Status'),{target:{value:'review'}});
  expect(new FormData(within(detail).getByRole('button',{name:'Speichern'}).closest('form')).get('status')).toBe('review');
});

it('explains recoverable task deletion and honors cancellation',()=>{
  window.history.replaceState(null,'','/aufgaben?aufgabe=2');
  const confirm=vi.spyOn(window,'confirm').mockReturnValue(false);
  render(<TasksPage data={base}/>);
  const detail=screen.getByRole('complementary',{name:'Aufgabe bearbeiten'});
  const form=within(detail).getByRole('button',{name:'Aufgabe löschen'}).closest('form');
  expect(fireEvent.submit(form)).toBe(false);
  expect(confirm).toHaveBeenCalledWith('Aufgabe in den Papierkorb verschieben? Sie kann dort bis zu 12 Wochen wiederhergestellt werden.');
});

it('puts a delete button on every card and row, asking first',()=>{
  const confirm=vi.spyOn(window,'confirm').mockReturnValue(false);
  for(const view of ['board','liste']){
    window.history.replaceState(null,'',`/aufgaben?ansicht=${view}`);
    const {unmount}=render(<TasksPage data={base}/>);
    const form=screen.getByRole('button',{name:`Löschen: ${base.tasks[0].title}`}).closest('form');
    expect(form.getAttribute('action')).toBe(`/aufgaben/${base.tasks[0].id}/delete`);
    expect(fireEvent.submit(form)).toBe(false);
    unmount();
  }
  expect(confirm).toHaveBeenCalledTimes(2);
});

it('names dated topic reminders and directs edits to their workflow',()=>{
  window.history.replaceState(null,'','/aufgaben?aufgabe=1');
  render(<TasksPage data={{...base,tasks:[{...base.tasks[0],source_key:'topic-followup:1:2',source_kind:'followup',source_open:true,context_href:'/client/1/themen?kind=developed&context=1&step=followup'}]}}/>);
  const detail=screen.getByRole('complementary',{name:'Aufgabe bearbeiten'});
  expect(within(detail).getByText('Follow-up')).toBeTruthy();
  expect(within(detail).getByText('Termin und nächsten Schritt im verknüpften Thema bearbeiten')).toBeTruthy();
  expect(within(detail).getByLabelText(/Fällig am/).readOnly).toBe(true);
  expect(within(detail).getByRole('link',{name:'Zum Ursprung'}).getAttribute('href')).toContain('step=followup');
});

it('combines person, area and customer filters and keeps them in task links',()=>{
  render(<TasksPage data={base}/>);
  fireEvent.change(screen.getByLabelText('Person filtern'),{target:{value:'lucas'}});
  fireEvent.change(screen.getByLabelText('Bereich filtern'),{target:{value:'kunde'}});
  fireEvent.change(screen.getByLabelText('Kunde filtern'),{target:{value:'1'}});
  expect(screen.getByText('Pitch Qonto')).toBeTruthy();
  expect(screen.queryByText('Medienliste')).toBeNull();
  const link=screen.getByRole('link',{name:'Pitch Qonto'});
  expect(link.getAttribute('href')).toContain('person=lucas');
  expect(link.getAttribute('href')).toContain('kunde=1');
  expect(window.location.search).toContain('bereich=kunde');
  fireEvent.change(screen.getByLabelText('Bereich filtern'),{target:{value:'intern'}});
  expect(screen.getByLabelText('Kunde filtern').disabled).toBe(true);
  expect(window.location.search).not.toContain('kunde=1');
  fireEvent.click(screen.getByRole('button',{name:'Filter zurücksetzen'}));
  expect(screen.getByText('Medienliste')).toBeTruthy();
  expect(screen.getByText('Pitch Qonto')).toBeTruthy();
});
it('selects an inclusive calendar range and a single day and preserves dates in navigation',()=>{
  window.history.replaceState(null,'','/aufgaben?von=2026-11-10&bis=2026-11-10');
  const data={...base,tasks:[
    {...base.tasks[0],due_on:'2026-11-10'},
    {...base.tasks[1],due_on:'2026-11-12'},
    {...base.tasks[2],due_on:'2026-11-13'}
  ]};
  render(<TasksPage data={data}/>);
  fireEvent.click(screen.getByRole('button',{name:/10.11.2026/}));
  fireEvent.click(screen.getByRole('button',{name:'Zeitraum'}));
  fireEvent.click(screen.getByRole('button',{name:'2026-11-10'}));
  fireEvent.click(screen.getByRole('button',{name:'2026-11-12'}));
  fireEvent.click(screen.getByRole('button',{name:'Anwenden'}));
  expect(screen.getByText('Pitch Qonto')).toBeTruthy();
  expect(screen.getByText('Medienliste')).toBeTruthy();
  expect(screen.queryByText('Alt')).toBeNull();
  expect(screen.getByRole('link',{name:'Liste'}).getAttribute('href')).toContain('bis=2026-11-12');
  fireEvent.click(screen.getByRole('button',{name:/10.11.2026/}));
  fireEvent.click(screen.getByRole('button',{name:'Einzelner Tag'}));
  fireEvent.click(screen.getByRole('button',{name:'2026-11-12'}));
  fireEvent.click(screen.getByRole('button',{name:'Anwenden'}));
  expect(screen.queryByText('Pitch Qonto')).toBeNull();
  expect(screen.getByText('Medienliste')).toBeTruthy();
  expect(window.location.search).toContain('von=2026-11-12');
  fireEvent.click(screen.getByRole('button',{name:/12.11.2026/}));
  fireEvent.click(screen.getByRole('button',{name:'Alle Termine'}));
  expect(screen.getByText('Alt')).toBeTruthy();
});
it('offers a top-right view switch and all creation statuses',()=>{
  render(<TasksPage data={base}/>);
  const views=screen.getByRole('navigation',{name:'Ansicht'});
  expect(within(views).getByRole('link',{name:'Liste'})).toBeTruthy();
  expect(within(views).getByRole('link',{name:'Kanban'}).getAttribute('aria-current')).toBe('page');
  fireEvent.click(screen.getByRole('button',{name:'+ Neue Aufgabe'}));
  const status=screen.getByLabelText('Status der neuen Aufgabe');
  expect([...status.options].map(option=>option.value)).toEqual(['offen','in_arbeit','review','erledigt']);
  fireEvent.change(status,{target:{value:'review'}});
  expect(new FormData(status.closest('form')).get('status')).toBe('review');
});
it('renders task information in a table in list view',()=>{
  window.history.replaceState(null,'','/aufgaben?ansicht=liste');
  render(<TasksPage data={base}/>);
  const table=screen.getByRole('table');
  for(const name of ['Aufgabe','Status','Zuständig','Fälligkeit','Bereich','Priorität']) {
    expect(within(table).getByRole('columnheader',{name})).toBeTruthy();
  }
  expect(within(table).getByRole('link',{name:'Pitch Qonto'})).toBeTruthy();
  expect(within(table).getByText('@Lucas')).toBeTruthy();
});

it('separates workspaces and creates tasks in the active workspace',()=>{
  const data={...base,active_board_id:3,boards:[
    {id:1,name:'Allgemein',open_count:1},{id:2,name:'Offene Entscheidungen',open_count:0},{id:3,name:'rauteOS',open_count:1}
  ],tasks:base.tasks.map(task=>({...task,board_id:task.id===1?3:1}))};
  render(<TasksPage data={data}/>);
  expect(screen.getByRole('heading',{name:'rauteOS'})).toBeTruthy();
  expect(screen.getByText('Pitch Qonto')).toBeTruthy();
  expect(screen.queryByText('Medienliste')).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'+ Neue Aufgabe'}));
  expect(new FormData(screen.getByLabelText('Aufgabe hinzufügen').closest('form')).get('board_id')).toBe('3');
  fireEvent.click(screen.getByRole('button',{name:'Workspace hinzufügen'}));
  expect(screen.getByLabelText('Workspace-Name')).toBeTruthy();
  expect(screen.getByRole('button',{name:'Workspace anlegen'}).closest('form').getAttribute('action')).toBe('/aufgaben/boards');
});

it('combines independent favorites and priority filters in the list',()=>{
 window.history.replaceState(null,'','/aufgaben?ansicht=liste');
 render(<TasksPage data={{...base,priorities:[['urgent','Urgent'],...base.priorities],tasks:[
 {...base.tasks[0],favorite:true,priority:'urgent'}, {...base.tasks[1],favorite:true}, {...base.tasks[2],status:'offen',favorite:false,priority:'urgent'}]}}/>);
 fireEvent.change(screen.getByLabelText('Favoriten filtern'),{target:{value:'1'}});
 expect(screen.queryByText('Alt')).toBeNull();
 fireEvent.change(screen.getByLabelText('Priorität filtern'),{target:{value:'urgent'}});
 expect(screen.getByText('Pitch Qonto')).toBeTruthy();
 expect(screen.queryByText('Medienliste')).toBeNull();
 expect(screen.getByText(/⚑ ! Urgent/).className).toContain('tm-priority--urgent');
 const form=screen.getByRole('button',{name:'Favorit: Pitch Qonto'}).closest('form');
 expect(new FormData(form).get('favorite')).toBe('0');
 expect(new FormData(form).has('priority')).toBe(false);
 expect(window.location.search).toContain('prioritaet=urgent');
 expect(window.location.search).toContain('favoriten=1');
});

it('checks subtasks on the board and updates progress without opening details',async()=>{
 const {vi}=await import('vitest');
 const {waitFor}=await import('@testing-library/react');
 const fetch=vi.fn().mockResolvedValueOnce({ok:true,json:async()=>({subtasks:[{id:7,title:'Anrufen',completed:true}]})})
   .mockResolvedValueOnce({ok:true,json:async()=>({subtasks:[{id:7,title:'Anrufen',completed:false}]})});
 vi.stubGlobal('fetch',fetch);
 try {
  render(<TasksPage data={{...base,tasks:[{...base.tasks[0],subtasks:[{id:7,title:'Anrufen',completed:false}]}]}}/>);
  const checkbox=screen.getByRole('checkbox',{name:'Anrufen erledigt'});
  fireEvent.click(checkbox);
  await waitFor(()=>expect(checkbox.checked).toBe(true));
  expect(screen.getByText('☑ 1/1 Unteraufgaben')).toBeTruthy();
  expect(fetch.mock.calls[0][0]).toBe('/aufgaben/1/subtasks/7');
  expect(fetch.mock.calls[0][1].body.get('completed')).toBe('1');
  expect(screen.queryByLabelText('Neue Unteraufgabe')).toBeNull();
  fireEvent.click(checkbox);
  await waitFor(()=>expect(checkbox.checked).toBe(false));
  expect(screen.getByText('☑ 0/1 Unteraufgaben')).toBeTruthy();
 } finally {vi.unstubAllGlobals();}
});

it('hides archived tasks from Done and makes them available in Archive',()=>{
 const data={...base,tasks:base.tasks.map(t=>t.id===3?{...t,archived:true}:t)};
 const first=render(<TasksPage data={data}/>);
 expect(screen.queryByText('Alt')).toBeNull();
 first.unmount();
 window.history.replaceState(null,'','/aufgaben?liste=archiv&ansicht=liste');
 render(<TasksPage data={data}/>);
 expect(screen.getByRole('link',{name:'Alt'})).toBeTruthy();
 expect(screen.queryByRole('link',{name:'Pitch Qonto'})).toBeNull();
 expect(screen.getByRole('combobox',{name:'Ansicht filtern'}).value).toBe('archiv');
});


it('opens and closes the centered editor without navigating away from the board',()=>{
  render(<TasksPage data={base}/>);
  fireEvent.click(screen.getByRole('link',{name:'Bearbeiten: Pitch Qonto'}));
  const dialog=screen.getByRole('dialog',{name:'Aufgabe bearbeiten'});
  expect(window.location.search).toContain('aufgabe=1');
  expect(within(dialog).getByLabelText('Aufgabe').value).toBe('Pitch Qonto');
  const form=within(dialog).getByRole('button',{name:'Speichern'}).closest('form');
  fireEvent.change(within(dialog).getByLabelText('Fällig am'),{target:{value:'25.01.2027'}});
  expect(new FormData(form).get('due_on')).toBe('2027-01-25');
  expect(new FormData(form).get('redirect_to')).toContain('aufgabe=1');
  fireEvent.click(within(dialog).getByRole('button',{name:'Abbrechen'}));
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(window.location.search).not.toContain('aufgabe=');
  expect(screen.getByRole('link',{name:'Pitch Qonto'})).toBeTruthy();
});
