import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {URL as NodeURL} from 'node:url';
import {expect, test, vi} from 'vitest';

function worker() {
  const handlers = {};
  const self = {location:{origin:'https://os.raute-kopf.com'},
    registration:{showNotification:vi.fn().mockResolvedValue()},
    clients:{matchAll:vi.fn().mockResolvedValue([]),openWindow:vi.fn().mockResolvedValue()},
    addEventListener:(type,fn)=>{handlers[type]=fn;}};
  vm.runInNewContext(readFileSync(new NodeURL('../../../newspulse/src/newspulse/web/static/push-worker.js',import.meta.url),'utf8'),{self,URL});
  return {self, handlers};
}

test('push is visible and external destinations are clamped to RauteOS',async()=>{
  const {self,handlers}=worker();let pending;
  handlers.push({data:{json:()=>({title:'High Alert',body:'Meldung',url:'https://evil.example'})},waitUntil:p=>{pending=p;}});
  await pending;
  expect(self.registration.showNotification).toHaveBeenCalledWith('High Alert',expect.objectContaining({data:{url:'https://os.raute-kopf.com/'},renotify:false}));
  expect(handlers.fetch).toBeUndefined();
});

test('notification click opens the corresponding mandate',async()=>{
  const {self,handlers}=worker();let pending;
  const close=vi.fn();
  handlers.notificationclick({notification:{close,data:{url:'https://os.raute-kopf.com/client/7/medien'}},waitUntil:p=>{pending=p;}});
  await pending;
  expect(close).toHaveBeenCalledOnce();
  expect(self.clients.openWindow).toHaveBeenCalledWith('https://os.raute-kopf.com/client/7/medien');
});

test('malformed push payload still displays a notification',async()=>{
  const {self,handlers}=worker();let pending;
  handlers.push({data:{json:()=>{throw new Error('invalid');}},waitUntil:p=>{pending=p;}});
  await pending;
  expect(self.registration.showNotification).toHaveBeenCalledWith('RauteOS',expect.objectContaining({body:expect.any(String)}));
});
