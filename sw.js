// C-Insight service worker: app opens offline after the first visit.
// Map library, map tiles and the database are not cached: they need a connection anyway,
// and without one the app shows its drawn map and keeps your data on the device.
const CACHE = "c-insight-v16";
const FILES = ["./", "index.html", "manifest.webmanifest", "logo.webp", "icon-192.png", "icon-512.png", "apple-touch-icon.png", "favicon-64.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (req.mode === "navigate") {
    // network first, so a new upload shows up right away; cache when offline
    // "no-cache" asks GitHub Pages whether the page changed, so a new version shows up on the next launch
    e.respondWith(fetch(req, { cache: "no-cache" }).then(r => { const copy = r.clone(); caches.open(CACHE).then(c => c.put("index.html", copy)); return r; })
      .catch(() => caches.match("index.html")));
    return;
  }
  if (url.origin === location.origin || url.hostname.endsWith("fonts.gstatic.com") || url.hostname.endsWith("fonts.googleapis.com")) {
    e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(r => { if (r.ok || r.type === "opaque") { const copy = r.clone(); caches.open(CACHE).then(c => c.put(req, copy)); } return r; })
      .catch(() => url.hostname.endsWith("fonts.googleapis.com") ? new Response("/* offline: system fonts */", { headers: { "Content-Type": "text/css" } }) : Response.error())));
  }
});
