import React from 'react';
import {render, screen, fireEvent, waitFor, cleanup} from '@testing-library/react';
import {afterEach, beforeEach, expect, test, vi} from 'vitest';
import PushSettings from './PushSettings.jsx';

let reg, subscription;
beforeEach(() => {
  vi.stubGlobal('isSecureContext',true);
  vi.stubGlobal('PushManager',class {});
  vi.stubGlobal('Notification',{requestPermission:vi.fn().mockResolvedValue('granted')});
  subscription={endpoint:'https://web.push.apple.com/test',toJSON:()=>({endpoint:'https://web.push.apple.com/test',keys:{}}),unsubscribe:vi.fn().mockResolvedValue(true)};
  reg={pushManager:{getSubscription:vi.fn().mockResolvedValue(null),subscribe:vi.fn().mockResolvedValue(subscription)}};
  Object.defineProperty(navigator,'serviceWorker',{configurable:true,value:{register:vi.fn().mockResolvedValue(reg),ready:Promise.resolve(reg)}});
  vi.stubGlobal('fetch',vi.fn(async url => ({ok:true,json:async()=>url==='/api/push'
    ? {publicKey:'BAECAw',devices:[]} : url.endsWith('/subscribe') ? {id:'a'.repeat(64),active:true} : {accepted:true}})));
});
afterEach(()=>{cleanup();vi.unstubAllGlobals();delete navigator.serviceWorker;});

test('permission is requested only after the user activates this device',async()=>{
  render(<PushSettings/>);
  const button=await screen.findByRole('button',{name:'Auf diesem Gerät aktivieren'});
  await waitFor(()=>expect(button.disabled).toBe(false));
  expect(Notification.requestPermission).not.toHaveBeenCalled();
  fireEvent.click(button);
  await screen.findByRole('button',{name:'Testnachricht senden'});
  expect(Notification.requestPermission).toHaveBeenCalledOnce();
  expect(reg.pushManager.subscribe).toHaveBeenCalledWith(expect.objectContaining({userVisibleOnly:true}));
  const call=fetch.mock.calls.find(([url])=>url.endsWith('/subscribe'));
  expect(JSON.parse(call[1].body).subscription.endpoint).toContain('push.apple.com');
  fireEvent.click(screen.getByRole('button',{name:'Testnachricht senden'}));
  await screen.findByText('Testnachricht gesendet. Prüfe die Mitteilungen auf diesem Gerät.');
});

test('a rejected permission does not register a device',async()=>{
  Notification.requestPermission.mockResolvedValue('denied');
  render(<PushSettings/>);
  const button=await screen.findByRole('button',{name:'Auf diesem Gerät aktivieren'});
  await waitFor(()=>expect(button.disabled).toBe(false));fireEvent.click(button);
  await screen.findByRole('alert');
  expect(fetch.mock.calls.some(([url])=>url.endsWith('/subscribe'))).toBe(false);
});

test('unsupported iPhone window explains Home Screen installation',()=>{
  vi.stubGlobal('isSecureContext',false);
  render(<PushSettings/>);
  expect(screen.getByText(/Push ist in diesem Fenster nicht verfügbar/)).toBeTruthy();
  expect(screen.queryByRole('button',{name:'Auf diesem Gerät aktivieren'})).toBeNull();
});

test('failed backend registration cancels a newly created browser subscription',async()=>{
  fetch.mockImplementation(async url=>({ok:url==='/api/push',json:async()=>url==='/api/push'
    ?{publicKey:'BAECAw',devices:[]}:{detail:'Speichern fehlgeschlagen'}}));
  render(<PushSettings/>);
  const button=await screen.findByRole('button',{name:'Auf diesem Gerät aktivieren'});
  await waitFor(()=>expect(button.disabled).toBe(false));fireEvent.click(button);
  await screen.findByText('Speichern fehlgeschlagen');
  expect(subscription.unsubscribe).toHaveBeenCalledOnce();
});
