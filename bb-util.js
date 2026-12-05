/* Shared page helpers, kept in exactly one place.
 *
 * Every page script on the site needs to put untrusted text (JSON fields,
 * error messages) into the page without letting it break out of its HTML
 * context. That job lives here, once, under window.BB — no page script
 * carries its own copy. The same goes for fetching a same-origin JSON
 * file: one loader, one response check, used by every page script that
 * fills its cards from data.
 *
 * Pages load this file before their own page script; both are deferred,
 * so BB exists by the time any page script runs. No dependencies. */

(function () {
  "use strict";

  /* The five characters with special meaning inside HTML text or inside a
     double-quoted attribute value, and what each one becomes. One pass
     over the input, one lookup per match. */
  var REPLACEMENTS = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  };
  var UNSAFE = /[&<>"']/g;

  function escapeHtml(value) {
    if (value === null || value === undefined) return "";
    return String(value).replace(UNSAFE, function (ch) {
      return REPLACEMENTS[ch];
    });
  }

  /* Small evidence pill. "confirmed" gets the green style; every other
     value gets the amber style. The colors are defined in style.css. */
  function evidenceBadge(level) {
    var style = level === "confirmed" ? "b-confirmed" : "b-likely";
    return '<span class="badge ' + style + '">' + escapeHtml(level) + "</span>";
  }

  /* Fetch a same-origin JSON file and hand the parsed data to onData,
     or the failure to onError. The response check lives here once: a
     non-2xx answer is an error, not a page of HTML parsed as JSON. */
  function loadJson(url, onData, onError) {
    if (!window.fetch || !window.Promise) return;
    fetch(url, { credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(onData)
      .catch(onError);
  }

  window.BB = { esc: escapeHtml, evBadge: evidenceBadge, loadJson: loadJson };
})();

/* BareBoard — "Save this page for offline" (Phase 4 addendum).
 *
 * Placement at ship time: append verbatim to bb-util.js (the shared
 * utility script every authored page loads), in the same commit that
 * mirrors the i18n.js registration append. Written in the codebase's
 * ES5 discipline (var, no arrow functions) so the old-browser floor is
 * unchanged: on an engine without service workers or the Cache API the
 * whole block is a no-op and no button ever appears.
 *
 * Behavior: the button caches, on demand and only when clicked —
 *   1. this page,
 *   2. every figure (image) on this page,
 *   3. every library document (PDF) this page links to,
 * into the service worker's page cache. A later visit with no
 * connection is then served by sw.js's navigation/static routing.
 * Same-origin GETs only; cross-origin images and links are skipped.
 * Fail-silent throughout: any failure leaves the page untouched and
 * reports plainly in the status line.
 *
 * CACHE-NAME COUPLING: BB_OFFLINE_CACHE must match PAGES_CACHE in
 * sw.js. When sw.js bumps VERSION, bump this name in the same commit.
 */
(function () {
  "use strict";

  var BB_OFFLINE_CACHE = "bareboard-pages-v1"; /* = PAGES_CACHE in sw.js (VERSION v1) */

  if (!("serviceWorker" in navigator) || !("caches" in window)) return;
  if (!document.querySelector) return;

  var main = document.querySelector("main");
  if (!main) return;

  function sameOriginPdf(a) {
    var href = a.getAttribute("href") || "";
    if (href.indexOf("/library/") === -1) return null;
    if (!/\.pdf($|[?#])/.test(href)) return null;
    var u = new URL(href, window.location.href);
    return u.origin === window.location.origin ? u.href : null;
  }

  function collectUrls() {
    var urls = [window.location.href];
    var seen = {};
    seen[window.location.href] = true;
    var imgs = document.querySelectorAll("img");
    for (var i = 0; i < imgs.length; i++) {
      var src = imgs[i].currentSrc || imgs[i].src;
      if (!src) continue;
      var u = new URL(src, window.location.href);
      if (u.origin === window.location.origin && !seen[u.href]) {
        seen[u.href] = true;
        urls.push(u.href);
      }
    }
    var links = document.querySelectorAll("a[href]");
    for (var j = 0; j < links.length; j++) {
      var pdf = sameOriginPdf(links[j]);
      if (pdf && !seen[pdf]) {
        seen[pdf] = true;
        urls.push(pdf);
      }
    }
    return urls;
  }

  var wrap = document.createElement("div");
  wrap.className = "bb-offline-save";
  var btn = document.createElement("button");
  btn.type = "button";
  btn.className = "bb-offline-btn";
  btn.textContent = "Save this page for offline";
  var state = document.createElement("span");
  state.className = "bb-offline-state";
  state.setAttribute("role", "status");
  wrap.appendChild(btn);
  wrap.appendChild(state);
  main.appendChild(wrap);

  function markSaved() {
    btn.disabled = true;
    btn.textContent = "Saved for offline";
    state.textContent = "Saved \u2014 opens without internet";
  }

  caches.open(BB_OFFLINE_CACHE).then(function (cache) {
    return cache.match(window.location.href);
  }).then(function (hit) {
    if (hit) markSaved();
  }).catch(function () { /* not saved yet: leave the button as it is */ });

  btn.addEventListener("click", function () {
    btn.disabled = true;
    state.textContent = "Saving\u2026";
    var urls = collectUrls();
    caches.open(BB_OFFLINE_CACHE).then(function (cache) {
      var jobs = urls.map(function (u) {
        return fetch(u).then(function (response) {
          if (response && (response.status === 200 || response.type === "opaque")) {
            return cache.put(u, response);
          }
        }).catch(function () { /* one failure must not sink the rest */ });
      });
      return Promise.all(jobs);
    }).then(function () {
      markSaved();
    }).catch(function () {
      btn.disabled = false;
      state.textContent = "Could not save \u2014 check your connection and try again";
    });
  });
})();
