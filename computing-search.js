/* BareBoard computing search — written from scratch for bareboard.org.
 *
 * A forgiving finder for the computing shelves. The visitor should
 * never need the exact official name of anything: this matches whole
 * words, half-remembered fragments, sticker numbers, board numbers
 * with a digit missing, and spellings that are merely close. It reads
 * one small index file from this same site and suggests pages as the
 * visitor types. Picking a suggestion goes straight to the page.
 *
 * No cookies, no storage, no network calls beyond the site's own
 * computing-search.json. Suggestion text is set with textContent,
 * never markup.
 */
(function () {
  "use strict";

  var MAX_SHOW = 8;

  function indexUrl() {
    var here = document.currentScript;
    if (here && here.src) {
      return here.src.replace(/[^/]*$/, "") + "computing/computing-search.json";
    }
    return "/computing/computing-search.json";
  }

  function norm(s) {
    return String(s).toLowerCase().replace(/[^a-z0-9]+/g, "");
  }

  function tokens(s) {
    return String(s).toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
  }

  /* Small edit distance, capped: enough to forgive a swapped or
     missing letter in a model name, cheap enough to run per keystroke
     over a small index. */
  function near(a, b) {
    var la = a.length, lb = b.length, i, j, prev = [], cur = [], cost, best;
    if (Math.abs(la - lb) > 2) { return 99; }
    for (j = 0; j <= lb; j += 1) { prev[j] = j; }
    for (i = 1; i <= la; i += 1) {
      cur[0] = i; best = cur[0];
      for (j = 1; j <= lb; j += 1) {
        cost = a.charAt(i - 1) === b.charAt(j - 1) ? 0 : 1;
        cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
        if (cur[j] < best) { best = cur[j]; }
      }
      if (best > 2) { return 99; }
      prev = cur.slice();
    }
    return prev[lb];
  }

  function scoreTerm(q, qn, qtok, term) {
    var tn = norm(term);
    if (!tn) { return 0; }
    if (tn === qn) { return 100; }
    if (qn.length >= 2 && tn.indexOf(qn) === 0) { return 82; }
    if (qn.length >= 3 && tn.indexOf(qn) !== -1) { return 64; }
    var tt = tokens(term), all = true, i;
    for (i = 0; i < qtok.length; i += 1) {
      if (tt.indexOf(qtok[i]) === -1) { all = false; break; }
    }
    if (all && qtok.length > 1) { return 58; }
    /* near-miss spelling on single words long enough to mean it */
    if (qn.length >= 4) {
      var d = near(qn, tn);
      if (d === 1) { return 46; }
      if (d === 2 && qn.length >= 7) { return 38; }
      for (i = 0; i < tt.length; i += 1) {
        if (tt[i].length >= 4 && near(qtok[0] || q, tt[i]) === 1) { return 34; }
      }
    }
    return 0;
  }

  function search(entries, q) {
    var qn = norm(q), qtok = tokens(q), scored = [], i, j, s, best;
    if (!qn) { return []; }
    for (i = 0; i < entries.length; i += 1) {
      best = 0;
      for (j = 0; j < entries[i].terms.length; j += 1) {
        s = scoreTerm(q, qn, qtok, entries[i].terms[j]);
        if (s > best) { best = s; }
      }
      if (best > 0) { scored.push({ e: entries[i], s: best }); }
    }
    scored.sort(function (a, b) { return b.s - a.s; });
    var out = [], seen = {};
    for (i = 0; i < scored.length && out.length < MAX_SHOW; i += 1) {
      if (!seen[scored[i].e.u]) { seen[scored[i].e.u] = 1; out.push(scored[i].e); }
    }
    return out;
  }

  function wire(box, entries) {
    var input = box.querySelector(".csearch-input");
    var list = box.querySelector(".csearch-list");
    var form = box.querySelector(".csearch-form");
    var active = -1, current = [];

    function close() {
      list.hidden = true; list.innerHTML = ""; current = []; active = -1;
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
    }
    function go(entry) { if (entry) { window.location.href = entry.u; } }
    function paint() {
      list.innerHTML = "";
      current.forEach(function (entry, i) {
        var li = document.createElement("li");
        li.className = "csearch-item" + (i === active ? " csearch-item-active" : "");
        li.id = "csearch-opt-" + i;
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", i === active ? "true" : "false");
        var name = document.createElement("span");
        name.className = "csearch-name"; name.textContent = entry.t;
        var kind = document.createElement("span");
        kind.className = "csearch-kind"; kind.textContent = entry.k;
        li.appendChild(name); li.appendChild(kind);
        li.addEventListener("mousedown", function (ev) { ev.preventDefault(); go(entry); });
        list.appendChild(li);
      });
      if (current.length === 0) {
        var li = document.createElement("li");
        li.className = "csearch-item csearch-none";
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", "false");
        var a = document.createElement("a");
        a.href = "/computing/not-found.html";
        a.textContent = "Not on the shelf yet — tell us what you were hunting";
        li.appendChild(a);
        list.appendChild(li);
      }
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");
      if (active >= 0 && current[active]) {
        input.setAttribute("aria-activedescendant", "csearch-opt-" + active);
      } else {
        input.removeAttribute("aria-activedescendant");
      }
    }
    input.addEventListener("input", function () {
      active = -1;
      if (!norm(input.value)) { close(); return; }
      current = search(entries, input.value);
      paint();
    });
    input.addEventListener("keydown", function (ev) {
      if (list.hidden) { return; }
      if (ev.key === "ArrowDown") { ev.preventDefault(); active = Math.min(active + 1, current.length - 1); paint(); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); active = Math.max(active - 1, -1); paint(); }
      else if (ev.key === "Enter" && active >= 0) { ev.preventDefault(); go(current[active]); }
      else if (ev.key === "Escape") { close(); }
    });
    input.addEventListener("blur", function () { window.setTimeout(close, 120); });
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var hits = search(entries, input.value);
      if (hits.length) { go(hits[0]); }
      else { window.location.href = "/computing/not-found.html"; }
    });
  }

  function init(entries) {
    var boxes = document.querySelectorAll("[data-csearch]");
    for (var i = 0; i < boxes.length; i += 1) { wire(boxes[i], entries); }
  }

  var boxes = document.querySelectorAll("[data-csearch]");
  if (!boxes.length) { return; }
  fetch(indexUrl(), { credentials: "same-origin" })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (data) { if (data && data.entries) { init(data.entries); } })
    .catch(function () { /* the shelf still works without suggestions */ });
}());
