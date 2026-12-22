import React from 'react';
import {render,screen,cleanup} from '@testing-library/react';
import {afterEach,expect,it} from 'vitest';
import {Shell} from './shell.jsx';

afterEach(cleanup);

it.each(['themen','assets','opportunities'])('keeps the selected topic in Ask RAUTE from %s', page=>{
 render(<Shell portals={false} data={{clients:[],path:`/client/8/${page}`,
  query:'kind=detected&context=42&step=anlass',crumbs:{area:'Qonto'},language:'de',assistant:{client_id:'8'}}}/>);
 const target=new URL(screen.getByRole('link',{name:'Ask RAUTE'}).getAttribute('href'),'https://os.raute-kopf.com');
 expect(Object.fromEntries(target.searchParams)).toEqual({client_id:'8',scope:'opportunity',opportunity_kind:'detected',opportunity_id:'42'});
});

it('keeps general client questions outside a selected topic',()=>{
 render(<Shell portals={false} data={{clients:[],path:'/client/8/themen',query:'',crumbs:{area:'Qonto'},language:'de',assistant:{client_id:'8'}}}/>);
 expect(screen.getByRole('link',{name:'Ask RAUTE'}).getAttribute('href')).toBe('/ask?client_id=8');
});

it('uses the original agency artwork with a separate product label',()=>{
 render(<Shell portals={false} data={{clients:[],path:'/desk',query:'',crumbs:{area:'Desk'},language:'de'}}/>);
 const home=screen.getByRole('link',{name:'RauteOS – Startseite'});
 expect(home.querySelector('img').getAttribute('src')).toBe('/static/brand/raute-kopf-wordmark.svg');
 expect(home.querySelector('img').getAttribute('alt')).toBe('raute+kopf');
 expect(home.querySelector('.brand-product').textContent).toBe('RauteOS');
 expect(home.querySelector('.side__mark')).toBeNull();
});
