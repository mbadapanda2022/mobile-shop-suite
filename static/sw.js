// Service Worker — static asset caching only.
//
// Version: 2026-12-15-v2
//
// What this worker deliberately does NOT do: cache HTML or any other
// non-static GET. The previous version cached every GET cache-first, which
// meant a page rendered for a signed-in user was replayed from the cache
// after logout — the session was gone on the server, but the browser kept
// showing the dashboard. Authenticated pages must always come from the
// network; only fingerprinted static assets are cached here.

const CACHE_NAME = 'mobile-shop-static-v2';

const STATIC_ASSETS = [
    '/static/bootstrap/css/bootstrap.min.css',
    '/static/bootstrap-icons/bootstrap-icons.css',
    '/static/css/custom.css',
    '/static/css/landing-modern.css',
    '/static/css/portal-modern.css',
    '/static/bootstrap/js/bootstrap.bundle.min.js',
    '/static/htmx/htmx.min.js',
    '/static/js/app.js',
    '/static/js/landing-public.js',
];

self.addEventListener('install', (event) => {
    event.waitUntil(
        caches.open(CACHE_NAME)
            .then((cache) => cache.addAll(STATIC_ASSETS))
            .then(() => self.skipWaiting())
    );
});

self.addEventListener('activate', (event) => {
    event.waitUntil(
        caches.keys().then((cacheNames) => {
            return Promise.all(
                cacheNames
                    .filter((name) => name !== CACHE_NAME)
                    .map((name) => caches.delete(name))
            );
        }).then(() => self.clients.claim())
    );
});

self.addEventListener('fetch', (event) => {
    const request = event.request;

    // Only GET is cacheable at all.
    if (request.method !== 'GET') return;

    // Only same-origin http(s).
    if (!request.url.startsWith('http')) return;

    const url = new URL(request.url);

    // Anything that is not a /static/ asset — navigations, HTML, API/HTMX
    // endpoints, JSON, redirects — is left entirely to the network. No
    // respondWith() means the browser handles it normally, so a logout or
    // a session change is never masked by a cached page.
    if (url.origin !== self.location.origin) return;
    if (!url.pathname.startsWith('/static/')) return;

    event.respondWith(
        caches.match(request).then((cachedResponse) => {
            if (cachedResponse) return cachedResponse;

            return fetch(request).then((networkResponse) => {
                // Only cache a clean, same-origin 200.
                if (!networkResponse || networkResponse.status !== 200 ||
                    networkResponse.type !== 'basic') {
                    return networkResponse;
                }

                const responseToCache = networkResponse.clone();
                caches.open(CACHE_NAME).then((cache) => {
                    cache.put(request, responseToCache);
                });

                return networkResponse;
            });
        })
    );
});
