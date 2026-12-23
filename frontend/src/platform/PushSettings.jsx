import React, {useEffect, useRef, useState} from 'react';

async function api(path, body) {
  const response = await fetch('/api/push' + path, {method: body ? 'POST' : 'GET',
    credentials: 'same-origin', headers: body ? {'Content-Type': 'application/json'} : {},
    ...(body ? {body: JSON.stringify(body)} : {})});
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Push-Einstellungen konnten nicht geladen werden. Bitte erneut anmelden.');
  }
  return response.json();
}
const bytes = key => Uint8Array.from(atob(key.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));
async function identity(subscription) {
  const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(subscription.endpoint));
  return Array.from(new Uint8Array(hash), x => x.toString(16).padStart(2, '0')).join('');
}

export default function PushSettings() {
  const registration = useRef(null);
  const [key, setKey] = useState('');
  const [device, setDevice] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const supported = typeof window !== 'undefined' && window.isSecureContext &&
    'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
  useEffect(() => {
    if (!supported) return;
    let current = true;
    (async () => {
      const data = await api('');
      const reg = await navigator.serviceWorker.register('/sw.js', {scope: '/'});
      await navigator.serviceWorker.ready;
      if (!current) return;
      registration.current = reg;
      setKey(data.publicKey);
      const subscription = await reg.pushManager.getSubscription();
      if (subscription && current) {
        const id = await identity(subscription);
        if (current) setDevice(data.devices.find(d => d.id === id) || null);
      }
    })().catch(e => current && setError(e.message));
    return () => {current = false;};
  }, [supported]);
  async function enable() {
    setBusy(true); setError(''); setMessage('');
    let created;
    try {
      // Permission is requested directly from the user's tap, before any fetch.
      const permission = await Notification.requestPermission();
      if (permission !== 'granted') throw new Error('Mitteilungen sind nicht erlaubt. Du kannst sie in den iPhone-Einstellungen für RauteOS freigeben.');
      const reg = registration.current;
      let subscription = await reg.pushManager.getSubscription();
      if (subscription && device && !device.active) {
        await subscription.unsubscribe();
        subscription = null;
      }
      if (!subscription) {subscription = await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: bytes(key)}); created = subscription;}
      setDevice(await api('/subscribe', {subscription: subscription.toJSON()}));
      setMessage('High-Alert-Push ist auf diesem Gerät aktiv. Du kannst jetzt eine Testnachricht senden.');
    } catch (e) {
      if (created) await created.unsubscribe().catch(() => {});
      setError(e.message);
    } finally {setBusy(false);}
  }
  async function disable() {
    setBusy(true); setError(''); setMessage('');
    try {
      await api('/unsubscribe', {id: device.id});
      setDevice({...device, active: false});
      const subscription = await registration.current?.pushManager.getSubscription();
      await subscription?.unsubscribe();
      setMessage('Push ist auf diesem Gerät deaktiviert.');
    } catch (e) {setError(e.message);} finally {setBusy(false);}
  }
  async function test() {
    setBusy(true); setError(''); setMessage('');
    try {await api('/test', {id: device.id}); setMessage('Testnachricht gesendet. Prüfe die Mitteilungen auf diesem Gerät.');}
    catch (e) {setError(e.message);} finally {setBusy(false);}
  }
  return <section className="platform-panel" id="push" aria-label="High-Alert-Push">
    <h2>High Alerts auf dem Handy</h2>
    <p>Neue High Alerts aktiver Mandanten erscheinen als Push-Mitteilung. Es gelten die eingestellte Alert-Schwelle und eure Alarmbegriffe. Ein Tipp auf die Nachricht öffnet die Medien des Mandanten.</p>
    <p>Auf dem iPhone: RauteOS in Safari öffnen → Teilen → Zum Home-Bildschirm. Danach RauteOS über das neue Icon öffnen, anmelden und Push hier aktivieren. Benötigt iOS 16.4 oder neuer.</p>
    {!supported ? <p>Push ist in diesem Fenster nicht verfügbar. Öffne RauteOS auf dem iPhone über den Home-Bildschirm.</p> : <>
      <p>{device?.active ? 'Auf diesem Gerät aktiv' : 'Auf diesem Gerät noch nicht aktiv'}</p>
      {device?.active ? <><button type="button" className="btn" disabled={busy} onClick={test}>Testnachricht senden</button>{' '}
        <button type="button" className="btn" disabled={busy} onClick={disable}>Auf diesem Gerät deaktivieren</button></> :
        <button type="button" className="btn" disabled={busy || !key} onClick={enable}>Auf diesem Gerät aktivieren</button>}
      {device?.error && <p role="status">{device.error}</p>}
    </>}
    {error && <p role="alert">{error}</p>}
    {message && <p role="status">{message}</p>}
    <p>Die Anmeldung gilt für dieses Gerät und euer angemeldetes Konto. Bereits vorhandene Meldungen werden nicht nachgeschickt. Fokus und Mitteilungseinstellungen des iPhones gelten weiterhin.</p>
  </section>;
}
