const CACHE_NAME = "cadence-pwa-v1";
const PRECACHE = ["/login", "/manifest.json", "/icon-192.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE).catch(() => undefined))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || req.url.includes("/api/v1/")) return;
  event.respondWith(
    fetch(req).catch(() => caches.match(req).then((cached) => cached || caches.match("/login")))
  );
});

self.addEventListener("push", (event) => {
  const data = event.data ? event.data.json() : { title: "Cadence", body: "You have an upcoming reminder." };
  event.waitUntil(
    self.registration.showNotification(data.title || "Cadence", {
      body: data.body || "",
      icon: "/icon-192.png",
      data: { url: data.url || "/notifications" },
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || "/my-day";
  event.waitUntil(clients.openWindow(targetUrl));
});
