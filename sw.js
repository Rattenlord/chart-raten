// Offline-Speicher: erst Netz, bei Ausfall der gespeicherte Stand.
// Die Kursdateien data/*.js werden erst beim Laden (Spielstart) gespeichert, nicht vorab.
const SPEICHER = "chart-raten-v4";
self.addEventListener("install", e => e.waitUntil(caches.open(SPEICHER).then(c => c.addAll(["./", "index.html", "challenge.js", "data/index.js", "manifest.json", "icon-192.png"]))));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== SPEICHER).map(k => caches.delete(k))))));
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET" || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(
    fetch(e.request).then(r => { if (r.ok) { const k = r.clone(); caches.open(SPEICHER).then(c => c.put(e.request, k)); } return r; })
      .catch(() => caches.match(e.request))
  );
});
