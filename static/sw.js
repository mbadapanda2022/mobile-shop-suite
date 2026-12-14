// Service Worker for Static Asset Caching
// Version: 2026-12-14-v1

const CACHE_NAME = 'mobile-shop-static-v1';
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
    // Only handle GET requests
    if (event.request.method !== 'GET') return;

    // Skip non-HTTP requests
    if (!event.request.url.startsWith('http')) return;

    event.respondWith(
        caches.match(event.request).then((cachedResponse) => {
            // Return cached version if available
            if (cachedResponse) {
                return cachedResponse;
            }

            // Otherwise fetch from network
            return fetch(event.request).then((networkResponse) => {
                // Don't cache non-successful responses
                if (!networkResponse || networkResponse.status !== 200 || networkResponse.type !== 'basic') {
                    return networkResponse;
                }

                // Clone the response for caching
                const responseToCache = networkResponse.clone();
                caches.open(CACHE_NAME).then((cache) => {
                    cache.put(event.request, responseToCache);
                });

                return networkResponse;
            }).catch(() => {
                // Network failed - return offline fallback if available
                if (event.request.mode === 'navigate') {
                    return caches.match('/');
                }
            });
        })
    );
});