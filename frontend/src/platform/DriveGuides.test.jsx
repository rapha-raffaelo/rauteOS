import React from 'react';
import {it, expect, afterEach} from 'vitest';
import {render, screen, cleanup} from '@testing-library/react';
import DriveGuides from './DriveGuides.jsx';

afterEach(cleanup);
const data = {folder_url:'https://drive.google.com/drive/folders/guides',version:'abcdef123456789',
  checked_at:'2026-12-23T12:00:00Z',guides:[{key:'dna',title:'Communications DNA',
    url:'https://docs.google.com/document/d/dna/edit',status:'active',text:'Verbindlicher Wortlaut'},
    {key:'crisis',title:'[PLATZHALTER] Krisenkommunikation',url:'https://docs.google.com/document/d/crisis/edit',status:'draft'}]};

it('links to Drive and offers a read-only snapshot instead of local rule editors',()=>{
  const {container}=render(<DriveGuides data={data}/>);
  expect(screen.getByRole('link',{name:'Communications DNA'}).getAttribute('href')).toBe(data.guides[0].url);
  expect(screen.getByText('Platzhalter / Entwurf')).toBeTruthy();
  expect(container.querySelector('textarea')).toBeNull();
  expect(screen.getByText('Verbindlicher Wortlaut')).toBeTruthy();
  expect(container.querySelector('form').action).toContain('/settings/guides/sync');
});

it('distinguishes cached fallback from a blocked initial or revoked connection',()=>{
  const {rerender}=render(<DriveGuides data={{...data,error:'Drive nicht erreichbar'}}/>);
  expect(screen.getByRole('alert').textContent).toContain('letzte erfolgreich übernommene Fassung');
  rerender(<DriveGuides data={{...data,error:'Zugriff fehlt',blocked:true}}/>);
  expect(screen.getByRole('alert').textContent).toContain('gesperrt');
});
