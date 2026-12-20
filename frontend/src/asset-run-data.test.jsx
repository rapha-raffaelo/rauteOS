import {act,renderHook,cleanup} from '@testing-library/react';
import {afterEach,it,expect} from 'vitest';
import {useAssetRunData} from './asset-run-data.js';
afterEach(cleanup);
it('ignores an old clarification poll after the same run has resumed',()=>{
 const {result}=renderHook(()=>useAssetRunData('topic-1'));
 act(()=>result.current[1]({latest:{id:9,attempt:0,status:'clarification'}}));
 act(()=>result.current[1]({latest:{id:9,attempt:1,status:'running'}}));
 act(()=>result.current[2]({latest:{id:9,attempt:0,status:'clarification'}}));
 expect(result.current[0].latest).toEqual({id:9,attempt:1,status:'running'});
 act(()=>result.current[2]({latest:{id:9,attempt:1,status:'complete'}}));
 act(()=>result.current[2]({latest:{id:9,attempt:1,status:'running'}}));
 expect(result.current[0].latest.status).toBe('complete');
});
it('accepts a newer saved clarification while refusing an older answer revision',()=>{
 const {result}=renderHook(()=>useAssetRunData('topic-1'));
 act(()=>result.current[1]({latest:{id:9,attempt:0,status:'clarification'}}));
 act(()=>result.current[2]({latest:{id:9,attempt:2,status:'clarification'}}));
 act(()=>result.current[2]({latest:{id:9,attempt:1,status:'clarification'}}));
 expect(result.current[0].latest.attempt).toBe(2);
});
