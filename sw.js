// Offline-Speicher: erst Netz, bei Ausfall der gespeicherte Stand
const SPEICHER = "chart-raten-v1";
self.addEventListener("install", e => e.waitUntil(caches.open(SPEICHER).then(c => c.addAll(["./", "index.html", "data.js", "manifest.json", "icon-192.png"]))));
self.addEventListener("fetch", e => e.respondWith(
  fetch(e.request).then(r => { const k = r.clone(); caches.open(SPEICHER).then(c => c.put(e.request, k)); return r; })
    .catch(() => caches.match(e.request))
));
