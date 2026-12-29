// Keeps a copy of the whole site so it works offline. build_site.py fills in the version and the file list.
const CACHE = 'finder-{{VERSION}}', FILES = {{FILES}}
const LATER = {{LATER}}      // files kept only once they have been opened
addEventListener('install', e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES.map(f => new Request(f, { cache: 'reload' }))))))
addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x.startsWith('finder-') && x !== CACHE).map(x => caches.delete(x)))).then(() => clients.claim())))
addEventListener('message', e => { if (e.data === 'now') skipWaiting() })
addEventListener('fetch', e => {
  const u = new URL(e.request.url); if (e.request.method !== 'GET' || u.origin !== location.origin) return
  const home = new URL('./', location).pathname
  e.respondWith(caches.open(CACHE).then(c => c.match(u.pathname === home || u.pathname === home + 'index.html' ? home : e.request, { ignoreSearch: true }).then(r => r || fetch(e.request).then(async r => { if (r.ok && !r.redirected && LATER.some(x => u.pathname.startsWith(home + x))) await c.put(e.request, r.clone()).catch(() => { }); return r }))))
})
