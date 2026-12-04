import React from 'react';
import {render,screen,cleanup} from '@testing-library/react';
import {afterEach,it,expect} from 'vitest';
import {ArchivePage} from './ArchivePage.jsx';

afterEach(cleanup);
const data=()=>({client:{id:8,name:'Qonto',is_competitor:false},
 filters:{quelle:'keywords',keyword:'Finanzierung',search:'Kredit',date_from:'2026-11-01',date_to:'2026-11-30',source:'Paper',category:'Regulatorik'},
 counts:{all:8,kunde:3,keywords:5},keywords:['Finanzierung','KMU'],sources:['Paper'],categories:['Regulatorik'],voice:[],
 pagination:{page:2,total_pages:3,total_count:8},rows:[{analysis_id:12,article_id:24,headline:'Neue Banklizenz',url:'https://example.org/story',source:'Paper',published_at:'2026-11-18T10:00:00Z',importance:8}]});
const params=href=>Object.fromEntries(new URL(href,'https://raute.example').searchParams);

it('keeps media search filters when changing source views and individual keywords, resetting the page',()=>{
 render(<ArchivePage data={data()}/>);
 const shared={q:'Kredit',date_from:'2026-11-01',date_to:'2026-11-30',source:'Paper',category:'Regulatorik'};
 expect(params(screen.getByRole('link',{name:'Über Qonto · 3'}).href)).toEqual({...shared,quelle:'kunde'});
 expect(params(screen.getByRole('link',{name:'Alle · 8'}).href)).toEqual(shared);
 expect(params(screen.getByRole('link',{name:'KMU'}).href)).toEqual({...shared,quelle:'keywords',keyword:'KMU'});
 expect(params(screen.getByRole('link',{name:'Finanzierung'}).href)).toEqual({...shared,quelle:'keywords'});
});

it('returns to the same filtered media page after dismissing a report',()=>{
 render(<ArchivePage data={data()}/>);
 const form=screen.getByRole('button',{name:'nicht relevant'}).closest('form');
 const destination=new FormData(form).get('redirect_to');
 expect(destination.startsWith('/client/8/medien?')).toBe(true);
 expect(params(destination)).toEqual({q:'Kredit',date_from:'2026-11-01',date_to:'2026-11-30',source:'Paper',category:'Regulatorik',quelle:'keywords',keyword:'Finanzierung',page:'2'});
});
