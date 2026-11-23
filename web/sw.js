const cacheName = 'healthy-grocery-v5';
const files = ['/', '/index.html', '/access.js', '/app.js', '/style.css', '/nutrition.js', '/nutrition-ui.js', '/diary.html', '/diary.js'];
self.addEventListener('install', event => event.waitUntil(caches.open(cacheName).then(cache => cache.addAll(files)).then(() => self.skipWaiting())));
self.addEventListener('activate', event => event.waitUntil((async()=>{for(const key of await caches.keys())if(/^healthy-grocery-v[0-9]+$/.test(key)&&key!==cacheName)await caches.delete(key);await self.clients.claim();})()));
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  const path = url.pathname === '/index.html' ? '/' : url.pathname;
  if (event.request.method === 'GET' && (files.includes(url.pathname) || files.includes(path))) {
    event.respondWith(caches.open(cacheName).then(cache => cache.match(event.request).then(hit => hit || cache.match(path))).then(hit => hit || fetch(event.request)));
  }
});
