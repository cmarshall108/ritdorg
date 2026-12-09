/* Cache public reading data without storing personalized pages or media. */
const SHELL = 'ritd-static-v10';
const CHAPTERS = 'ritd-chapters-v2';
const TTS = 'ritd-tts-v2';
const ASSETS = [
    '/static/css/style.css', '/static/css/style.css?v=8', '/static/css/study.css',
    '/static/js/app.js?v=10', '/static/js/userdata.js', '/static/js/study.js',
    '/static/js/tooltips.js', '/static/js/tutorial.js', '/static/js/email-prompt.js',
    '/static/js/analytics-tracker.js', '/static/images/ritd-logo.png',
];

self.addEventListener('install', (event) => {
    event.waitUntil((async () => {
        const cache = await caches.open(SHELL);
        await cache.addAll(ASSETS);
        const anonymousReader = await fetch('/', { credentials: 'omit' });
        if (anonymousReader.ok) await cache.put('/', anonymousReader);
        await self.skipWaiting();
    })());
});

self.addEventListener('activate', (event) => {
    event.waitUntil((async () => {
        const current = new Set([SHELL, CHAPTERS, TTS]);
        const obsolete = (await caches.keys()).filter(key =>
            /^ritd-(static|chapters|tts)-/.test(key) && !current.has(key));
        await Promise.all(obsolete.map(key => caches.delete(key)));
        await self.clients.claim();
    })());
});

async function publicResource(request, name, { cacheFirst = false, limit = 120 } = {}) {
    const cache = await caches.open(name);
    const hit = await cache.match(request);
    if (cacheFirst && hit) return hit;
    try {
        const response = await fetch(request);
        if (response.ok && response.status === 200) {
            try {
                await cache.put(request, response.clone());
                const keys = await cache.keys();
                await Promise.all(keys.slice(0, Math.max(keys.length - limit, 0)).map(key => cache.delete(key)));
            } catch {
                // A full or disabled cache must not interrupt online reading.
            }
        }
        return response;
    } catch {
        return hit || Response.error();
    }
}

self.addEventListener('fetch', (event) => {
    const request = event.request;
    const url = new URL(request.url);
    if (request.method !== 'GET' || url.origin !== self.location.origin || request.headers.has('Range')) return;
    if (request.mode === 'navigate' && url.pathname === '/') {
        event.respondWith(fetch(request).catch(async () =>
            (await (await caches.open(SHELL)).match('/')) || Response.error()));
    } else if (/^\/static\/(css|js|images)\//.test(url.pathname)) {
        event.respondWith(publicResource(request, SHELL));
    } else if (/^\/api\/(verses\/|chapters\/|words\/|crossrefs\/|books$|translations$)/.test(url.pathname)) {
        event.respondWith(publicResource(request, CHAPTERS));
    } else if (url.pathname === '/api/tts') {
        event.respondWith(publicResource(request, TTS, { cacheFirst: true, limit: 40 }));
    }
});
