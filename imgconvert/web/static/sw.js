// Service worker mínimo — habilita a instalação como PWA e faz cache do
// "app shell" (index e ícones). As chamadas de API (/api/*) NÃO são cacheadas,
// pois dependem do servidor local rodando.
const CACHE = "imgconvert-shell-v1";
const SHELL = ["/", "/index.html", "/manifest.webmanifest", "/icon-192.png", "/icon-512.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  // Nunca cacheia a API: precisa ir sempre ao servidor local.
  if (url.pathname.startsWith("/api/")) return;
  // App shell: cache-first com fallback à rede.
  e.respondWith(caches.match(e.request).then((r) => r || fetch(e.request)));
});
