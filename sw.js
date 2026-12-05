/* BareBoard service worker — original work, written for bareboard.org.
 *
 * Deliberately conservative:
 *  - GET requests only, same-origin only. Everything else is left alone:
 *    non-GET, cross-origin (including the translation endpoint the i18n
 *    runtime calls), and any worker/intake endpoint are never intercepted.
 *  - Navigations: network-first, falling back to the page cache, then to
 *    the offline page.
 *  - Same-origin static assets (CSS, JS, images, fonts, data JSON):
 *    stale-while-revalidate.
 *  - Any other same-origin GET: straight to the network, never cached.
 *  - Caches are versioned. On activate, every cache not in the keep list
 *    is deleted, so a version bump retires the old shell completely.
 *
 * Offline language behavior: pages are cached exactly as served. A page
 * read offline renders in whatever language state it was cached in; the
 * translation endpoint is cross-origin and is never intercepted, so no
 * translation is attempted (or faked) offline.
 */

"use strict";

var VERSION = "v1";
var STATIC_CACHE = "bareboard-static-" + VERSION;
var PAGES_CACHE = "bareboard-pages-" + VERSION;
var KEEP_CACHES = [STATIC_CACHE, PAGES_CACHE];
var OFFLINE_URL = "/offline.html";

/* Shell essentials only: the offline page, the shared stylesheets and
 * scripts every page loads, and the icons. No content pages are
 * precached; navigations fill the page cache as they are visited. */
var SHELL = [
  "/offline.html",
  "/style.css",
  "/mobile.css",
  "/i18n.css",
  "/quotes.css",
  "/i18n.js",
  "/bb-util.js",
  "/manifest.webmanifest",
  "/favicon.ico",
  "/apple-touch-icon.png",
  "/icon-192.png",
  "/icon-512.png",
  "/icon-maskable-512.png"
];

self.addEventListener("install", function (event) {
  event.waitUntil(
    caches.open(STATIC_CACHE).then(function (cache) {
      return cache.addAll(SHELL);
    }).then(function () {
      /* A content site's shell should take over promptly; the page
       * cache is runtime-filled, so nothing a reader has is lost. */
      return self.skipWaiting();
    })
  );
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches.keys().then(function (names) {
      return Promise.all(names.map(function (name) {
        if (KEEP_CACHES.indexOf(name) === -1) {
          return caches.delete(name);
        }
      }));
    }).then(function () {
      return self.clients.claim();
    })
  );
});

function isStaticAsset(url) {
  return /\.(?:css|js|png|jpg|jpeg|gif|svg|webp|ico|woff2?|json|webmanifest)$/.test(url.pathname);
}

self.addEventListener("fetch", function (event) {
  var request = event.request;

  /* Never intercept non-GET. */
  if (request.method !== "GET") {
    return;
  }

  var url = new URL(request.url);

  /* Never intercept cross-origin — this includes the translation
   * endpoint, analytics, and every third-party request. */
  if (url.origin !== self.location.origin) {
    return;
  }

  /* Navigations: network-first, page cache fallback, offline page. */
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).then(function (response) {
        var copy = response.clone();
        caches.open(PAGES_CACHE).then(function (cache) {
          cache.put(request, copy);
        });
        return response;
      }).catch(function () {
        return caches.match(request).then(function (cached) {
          return cached || caches.match(OFFLINE_URL);
        });
      })
    );
    return;
  }

  /* Same-origin static assets: stale-while-revalidate. */
  if (isStaticAsset(url)) {
    event.respondWith(
      caches.match(request).then(function (cached) {
        var network = fetch(request).then(function (response) {
          if (response && response.status === 200) {
            var copy = response.clone();
            caches.open(STATIC_CACHE).then(function (cache) {
              cache.put(request, copy);
            });
          }
          return response;
        }).catch(function () {
          return cached;
        });
        return cached || network;
      })
    );
    return;
  }

  /* Any other same-origin GET (feeds, text, anything unclassified):
   * straight to the network, never cached, never intercepted on
   * failure. */
  return;
});
