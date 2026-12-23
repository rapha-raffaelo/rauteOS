/* No fetch handler and no offline cache: authenticated pages remain on the server. */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));
self.addEventListener('push', event => {
  let data = {};
  try { data = event.data?.json() || {}; } catch (_) { /* Always show a visible notification. */ }
  let url = new URL('/', self.location.origin);
  try {
    const requested = new URL(data.url || '/', self.location.origin);
    if (requested.origin === self.location.origin) url = requested;
  } catch (_) {}
  event.waitUntil(self.registration.showNotification(data.title || 'RauteOS', {
    body: data.body || 'Eine neue Meldung ist in RauteOS verfügbar.',
    icon: '/static/brand/raute-favicon.png',
    tag: data.tag || 'raute-alert', renotify: false,
    data: {url: url.href}
  }));
});
self.addEventListener('notificationclick', event => {
  event.notification.close();
  event.waitUntil((async () => {
    let target = new URL('/', self.location.origin);
    try {
      const requested = new URL(event.notification.data?.url || '/', self.location.origin);
      if (requested.origin === self.location.origin) target = requested;
    } catch (_) {}
    const windows = await self.clients.matchAll({type: 'window', includeUncontrolled: true});
    for (const client of windows) {
      if (new URL(client.url).origin === self.location.origin && 'navigate' in client) {
        await client.navigate(target.href);
        return client.focus();
      }
    }
    return self.clients.openWindow(target.href);
  })());
});
