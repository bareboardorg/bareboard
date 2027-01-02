 



















"use strict";

var VERSION = "v4";
var STATIC_CACHE = "bareboard-static-" + VERSION;
var PAGES_CACHE = "bareboard-pages-" + VERSION;
var KEEP_CACHES = [STATIC_CACHE, PAGES_CACHE];
var OFFLINE_URL = "/offline.html";

 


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

   
  if (request.method !== "GET") {
    return;
  }

  var url = new URL(request.url);

   

  if (url.origin !== self.location.origin) {
    return;
  }

   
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

   


  return;
});
