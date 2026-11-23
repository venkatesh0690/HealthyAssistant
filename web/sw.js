const cacheName = 'healthy-grocery-v3';
const files = ['/', '/app.js', '/style.css', '/nutrition.js', '/nutrition-ui.js'];
self.addEventListener('install', event => event.waitUntil(caches.open(cacheName).then(cache => cache.addAll(files)).then(() => self.skipWaiting())));
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));
self.addEventListener('fetch', event => {
  if (event.request.method === 'GET' && files.includes(new URL(event.request.url).pathname)) {
    event.respondWith(caches.open(cacheName).then(cache => cache.match(event.request)).then(hit => hit || fetch(event.request)));
  }
});
