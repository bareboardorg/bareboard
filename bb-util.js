 











(function () {
  "use strict";

   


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

   

  function evidenceBadge(level) {
    var style = level === "confirmed" ? "b-confirmed" : "b-likely";
    return '<span class="badge ' + style + '">' + escapeHtml(level) + "</span>";
  }

   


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

 





















(function () {
  "use strict";

  var BB_OFFLINE_CACHE = "bareboard-pages-v1";  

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
  }).catch(function () {   });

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
        }).catch(function () {   });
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
