// C-Insight service worker: the app opens offline after the first visit.
// App files are cached per version; the street map has its own cache that survives updates.
// The database is never cached here: the app keeps its own copy of clubs and dates on the device.
const CACHE = "c-insight-v25", MAP_CACHE = "c-insight-map-1";
const FILES = ["./", "index.html", "fonts/fonts.css", "manifest.webmanifest", "logo.webp", "icon-192.png", "icon-512.png", "apple-touch-icon.png", "favicon-64.png",
  "fonts/big-shoulders-display-latin-wght-normal.woff2", "fonts/tilt-neon-latin-400-normal.woff2",
  ...["logo", "pin", "calendar", "cocktail", "chat", "gift", "shield", "key", "pack-starter", "pack-silver", "pack-backstage"].map(n => `img/3d/${n}.webp`)];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE && k !== MAP_CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  const base = new URL("./", location.href).pathname;
  if (req.mode === "navigate") {
    // network first, so a new upload shows up right away; cache when offline
    // "no-cache" asks GitHub Pages whether the page changed, so a new version shows up on the next launch
    e.respondWith(fetch(req, { cache: "no-cache" }).then(r => {
      // only the app page itself may replace the offline copy, never an error page or another file
      if (r.ok && (url.pathname === base || url.pathname === base + "index.html")) { const copy = r.clone(); e.waitUntil(caches.open(CACHE).then(c => c.put("index.html", copy))); }
      return r;
    }).catch(() => caches.match("index.html")));
    return;
  }
  // fonts, libraries and the map come from this site too (no third-party requests), cached after first use
  const name = url.pathname.startsWith(base + "map/") ? MAP_CACHE : CACHE;
  e.respondWith(caches.match(req).then(hit => hit || fetch(req).then(r => {
    if (r.status === 200) { const copy = r.clone(); e.waitUntil(caches.open(name).then(c => c.put(req, copy)).catch(() => {})); }
    return r;
  }).catch(() => Response.error())));
});
