const CACHE_NAME = "gu-thesistrack-static-v2";

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      try {
        const keys = await caches.keys();
        await Promise.all(
          keys
            .filter((key) => key.startsWith("gu-thesistrack-static-") && key !== CACHE_NAME)
            .map((key) => caches.delete(key))
        );
      } catch {
        // Cache cleanup must never prevent activation.
      }
      await self.clients.claim();
    })()
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  let url;
  try {
    url = new URL(request.url);
  } catch {
    return;
  }

  // Never cache API traffic, including the separate backend origin.
  if (url.pathname.startsWith("/api/") || url.origin !== self.location.origin) return;

  if (url.pathname.startsWith("/_next/static/")) {
    event.respondWith(
      (async () => {
        try {
          const cached = await caches.match(request);
          if (cached) return cached;
          const response = await fetch(request);
          if (response.ok) {
            const cache = await caches.open(CACHE_NAME);
            await cache.put(request, response.clone());
          }
          return response;
        } catch {
          return fetch(request);
        }
      })()
    );
    return;
  }

  // Pages and all other same-origin GETs stay network-first and uncached.
  event.respondWith(fetch(request));
});
