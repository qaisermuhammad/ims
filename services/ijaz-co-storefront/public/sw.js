const CACHE_NAME = 'ijaz-co-assets-v2';

self.addEventListener('install', (event) => {
  event.waitUntil(self.skipWaiting());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    const legacyShell = keys.includes('ijaz-co-shell-v1');
    await Promise.all(keys.filter((key) => key.startsWith('ijaz-co-') && key !== CACHE_NAME).map((key) => caches.delete(key)));
    await self.clients.claim();
    // Existing tabs may still be running JavaScript served by the old worker.
    if (legacyShell) {
      const windows = await self.clients.matchAll({ type: 'window' });
      await Promise.all(windows.map((client) => client.navigate(client.url)));
    }
  })());
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET' || new URL(request.url).origin !== self.location.origin) return;
  // HTML, Next.js bundles and API responses must come from the current server.
  if (new URL(request.url).pathname.startsWith('/_next/')) return;
  if (['image', 'font'].includes(request.destination)) {
    event.respondWith(caches.open(CACHE_NAME).then((cache) => cache.match(request).then((cached) => cached ?? fetch(request).then((response) => {
      const copy = response.clone();
      if (response.ok) event.waitUntil(cache.put(request, copy));
      return response;
    }))));
  }
});
