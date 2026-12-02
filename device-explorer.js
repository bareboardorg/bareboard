/* The Device Explorer — page script.
   Loads the generated index (/data/device-explorer.json) and, on demand,
   the rows (/data/device-explorer-rows.json), both built by
   tools/build-explorer-data.py from the site's own pages. No data is
   invented here: every row shown comes from a table on a source page.
   Original code, written for this page. No frameworks, no dependencies
   beyond the shared loader window.BB (bb-util.js). */

(function () {
  "use strict";

  var esc = window.BB.esc;

  /* BB.loadJson is callback-style (url, onData, onError) — the site's one
     loader. Wrap it once so the rest of this script can use promises. */
  function loadJson(url) {
    return new Promise(function (resolve, reject) {
      window.BB.loadJson(url, resolve, reject);
    });
  }
  var index = null;      // device-explorer.json
  var rows = null;       // device-explorer-rows.json (lazy)
  var rowsLoading = null;
  var state = { domain: "all", device: null, assembly: null, row: null };

  var $ = function (id) { return document.getElementById(id); };
  var els = {};

  /* ---------- data loading ---------- */

  function loadRows() {
    if (rows) return Promise.resolve(rows);
    if (rowsLoading) return rowsLoading;
    setStatus("Loading the parts index\u2026");
    rowsLoading = loadJson("/data/device-explorer-rows.json")
      .then(function (data) { rows = data; setStatus(""); return rows; })
      .catch(function (err) {
        setStatus("The parts index could not be loaded. Device and model search still work.");
        throw err;
      });
    return rowsLoading;
  }

  function setStatus(text) {
    if (els.status) els.status.textContent = text || "";
  }

  /* ---------- coverage labels ---------- */

  var COVERAGE = {
    "full": "Exploded view — full",
    "partial": "Exploded view — partial",
    "manual-only": "Manual only",
    "parts": "Parts listed",
    "chips": "Chips listed",
    "guide": "Guide only",
    "none": "Not covered"
  };

  function coverageLabel(c) { return COVERAGE[c] || c || "Guide only"; }

  /* ---------- device list ---------- */

  function deviceCounts(d) {
    var asm = d.assemblies.length;
    var r = 0;
    for (var i = 0; i < d.assemblies.length; i++) r += d.assemblies[i].rows || 0;
    return { asm: asm, rows: r };
  }

  function deviceCard(d) {
    var c = deviceCounts(d);
    var bits = [];
    if (d.maker) bits.push(esc(d.maker));
    bits.push(esc(coverageLabel(d.coverage)));
    if (c.asm) bits.push(c.asm + (c.asm === 1 ? " assembly" : " assemblies"));
    if (c.rows) bits.push(c.rows.toLocaleString("en-US") + " parts");
    if (d.models && d.models.length) bits.push(d.models.length + " models");
    return '<li class="de-device"><a href="#/device/' + esc(d.id) + '" data-device="' +
      esc(d.id) + '"><span class="de-device-name">' + esc(d.name) +
      '</span><span class="de-device-meta">' + bits.join(" \u00b7 ") +
      "</span></a></li>";
  }

  function renderDevices() {
    var wrap = els.devices;
    if (!wrap) return;
    var html = "";
    var shown = 0;
    index.domains.forEach(function (dom) {
      if (state.domain !== "all" && state.domain !== dom.id) return;
      if (!dom.devices.length) return;
      var list = dom.devices.map(function (id) {
        return index.devices.find(function (d) { return d.id === id; });
      }).filter(Boolean);
      if (!list.length) return;
      shown += list.length;
      html += '<section class="de-domain"><h3>' + esc(dom.name) + " (" +
        list.length + ")</h3><ul class=\"de-device-list\">";
      list.forEach(function (d) { html += deviceCard(d); });
      html += "</ul></section>";
    });
    wrap.innerHTML = html ||
      "<p>No devices in this domain yet. The taxonomy page lists what the site plans to cover.</p>";
    if (els.count) {
      els.count.textContent = shown + " of " + index.devices.length + " devices";
    }
  }

  function renderDomainChips() {
    var wrap = els.domains;
    if (!wrap) return;
    var html = '<button type="button" class="de-chip' +
      (state.domain === "all" ? " de-chip-on" : "") +
      '" data-domain="all">All domains</button>';
    index.domains.forEach(function (dom) {
      var n = dom.devices.length;
      html += '<button type="button" class="de-chip' +
        (state.domain === dom.id ? " de-chip-on" : "") +
        '" data-domain="' + esc(dom.id) + '"' + (n ? "" : " disabled") + ">" +
        esc(dom.name) + " (" + n + ")</button>";
    });
    wrap.innerHTML = html;
    wrap.querySelectorAll("button[data-domain]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.domain = b.getAttribute("data-domain");
        state.device = null;
        renderDomainChips();
        renderDevices();
        showPane("list");
        setHash();
      });
    });
  }

  /* ---------- device view ---------- */

  function findDevice(id) {
    return index.devices.find(function (d) { return d.id === id; }) || null;
  }

  function figHtml(fig, title) {
    var alt = title + (fig.fig ? " — " + fig.fig : "");
    var attrs = ' src="' + esc(fig.src) + '"' +
      (fig.srcset ? ' srcset="' + esc(fig.srcset) + '"' : "") +
      (fig.w ? ' width="' + fig.w + '"' : "") +
      (fig.h ? ' height="' + fig.h + '"' : "") +
      ' alt="' + esc(alt) + '" loading="lazy"';
    return "<figure><img" + attrs + "><figcaption>" +
      esc(fig.fig ? fig.fig + " — " + title : title) + "</figcaption></figure>";
  }

  function rowCells(r, d) {
    var cells = "";
    if (r[0]) cells += '<td class="de-pos">' + esc(r[0]) + "</td>";
    if (r[1]) cells += '<td class="de-part">' + esc(r[1]) + "</td>";
    if (r[2]) cells += '<td class="de-part">' + esc(r[2]) + "</td>";
    cells += '<td class="de-name">' + esc(r[3] || "") + "</td>";
    cells += '<td class="de-fn">' + esc(r[4] || "") + "</td>";
    if (r[5]) cells += '<td class="de-qty">' + esc(r[5]) + "</td>";
    return cells;
  }

  function assemblyHtml(d, a, devRows) {
    var html = '<section class="de-assembly" id="asm-' + esc(a.id) + '"><h4>' +
      esc(a.title || "Parts") + "</h4>";
    (a.figs || []).forEach(function (f) { html += figHtml(f, a.title || d.name); });
    var list = (devRows && devRows[a.id]) || [];
    if (!list.length) {
      html += "<p>This assembly has a diagram and no parts table on the source page.</p>";
    } else {
      var hasPos = list.some(function (r) { return r[0]; });
      var hasPart = list.some(function (r) { return r[1] || r[2]; });
      var hasQty = list.some(function (r) { return r[5]; });
      html += '<div class="de-table-wrap"><table class="de-parts"><thead><tr>' +
        (hasPos ? "<th>Callout</th>" : "") +
        (hasPart ? "<th>Part number</th>" : "") +
        "<th>Part</th><th>What it does</th>" +
        (hasQty ? "<th>Qty</th>" : "") +
        "</tr></thead><tbody>";
      list.forEach(function (r, i) {
        html += '<tr class="de-row" tabindex="0" data-asm="' + esc(a.id) +
          '" data-row="' + i + '">' + rowCells(r, d) + "</tr>";
      });
      html += "</tbody></table></div>";
    }
    html += "</section>";
    return html;
  }

  function openDevice(id, assemblyId, rowIdx) {
    var d = findDevice(id);
    if (!d) return;
    state.device = id;
    state.assembly = assemblyId || null;
    state.row = (rowIdx === undefined || rowIdx === null) ? null : rowIdx;
    showPane("device");
    loadRows().then(function () {
      renderDevice(d);
      if (state.assembly && state.row !== null) {
        showDetail(d, state.assembly, state.row);
        var target = $("asm-" + state.assembly);
        if (target) target.scrollIntoView({ block: "start" });
      } else {
        window.scrollTo(0, 0);
      }
    }).catch(function () {
      renderDevice(d);
    });
  }

  function renderDevice(d) {
    var wrap = els.device;
    if (!wrap) return;
    var c = deviceCounts(d);
    var html = '<p class="de-back"><a href="#/">&larr; All devices</a></p>' +
      "<h3>" + esc(d.name) + "</h3>" +
      '<p class="de-device-sub">' +
      [d.maker ? esc(d.maker) : null, esc(coverageLabel(d.coverage)),
       c.asm ? c.asm + " assemblies" : null,
       c.rows ? c.rows.toLocaleString("en-US") + " parts" : null]
        .filter(Boolean).join(" \u00b7 ") + "</p>" +
      '<p><a href="' + esc(d.page) + '">Read the full page for this device</a>';
    if (d.fault) {
      html += ' \u00b7 <a href="' + esc(d.fault) + '">Fault codes for this platform</a>';
    }
    if (d.fda_510k && d.fda_510k.length) {
      html += ' \u00b7 FDA 510(k): ' + d.fda_510k.map(esc).join(", ");
    }
    html += "</p>";
    if (d.coverage === "guide") {
      html += "<p>This device has a guide on the site but no parts table or " +
        "public diagram to explore yet. The full page is linked above.</p>";
    }
    if (d.models && d.models.length) {
      html += '<details class="de-models"><summary>Models (' + d.models.length +
        ")</summary><ul>";
      d.models.forEach(function (m) {
        html += "<li><strong>" + esc(m.m) + "</strong>" +
          (m.chip ? " \u2014 " + esc(m.chip) : "") +
          (m.notes ? " \u2014 " + esc(m.notes) : "") + "</li>";
      });
      html += "</ul></details>";
    }
    var devRows = rows ? rows[d.id] : null;
    d.assemblies.forEach(function (a) { html += assemblyHtml(d, a, devRows); });
    if (d.sources && d.sources.length) {
      html += '<section class="de-sources"><h4>Sources</h4><ul>';
      d.sources.forEach(function (s) {
        html += '<li><a href="' + esc(s.u) + '">' + esc(s.t) + "</a></li>";
      });
      html += "</ul></section>";
    }
    wrap.innerHTML = html;
    wrap.querySelectorAll("tr.de-row").forEach(function (tr) {
      var open = function () {
        var a = tr.getAttribute("data-asm");
        var r = parseInt(tr.getAttribute("data-row"), 10);
        state.assembly = a;
        state.row = r;
        showDetail(d, a, r);
        setHash();
      };
      tr.addEventListener("click", open);
      tr.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); open(); }
      });
    });
  }

  /* ---------- detail panel ---------- */

  function showDetail(d, assemblyId, rowIdx) {
    var panel = els.detail;
    if (!panel) return;
    var a = d.assemblies.find(function (x) { return x.id === assemblyId; });
    var list = rows && rows[d.id] ? rows[d.id][assemblyId] : null;
    var r = list ? list[rowIdx] : null;
    if (!a || !r) { panel.innerHTML = ""; panel.hidden = true; return; }
    var html = "<h4>Part detail</h4><dl class=\"de-detail\">";
    if (r[0]) html += "<dt>Callout</dt><dd>" + esc(r[0]) + "</dd>";
    if (r[1]) html += "<dt>Part number</dt><dd>" + esc(r[1]) + "</dd>";
    if (r[2]) html += "<dt>Second part number</dt><dd>" + esc(r[2]) + "</dd>";
    html += "<dt>Part</dt><dd>" + esc(r[3] || "") + "</dd>";
    if (r[4]) html += "<dt>What it does</dt><dd>" + esc(r[4]) + "</dd>";
    if (r[5]) html += "<dt>Quantity</dt><dd>" + esc(r[5]) + "</dd>";
    html += "<dt>Assembly</dt><dd>" + esc(a.title || d.name) + "</dd>";
    html += "<dt>Device</dt><dd>" + esc(d.name) + "</dd></dl>";
    if (a.figs && a.figs.length) html += figHtml(a.figs[0], a.title || d.name);
    html += "<p>";
    if (r[6]) html += '<a href="' + esc(r[6]) + '">Document for this part</a> \u00b7 ';
    var anchor = a.anchor ? "#" + a.anchor : "";
    html += '<a href="' + esc(d.page) + anchor +
      '">See it in the source page</a>';
    if (d.fault) html += ' \u00b7 <a href="' + esc(d.fault) + '">Fault codes</a>';
    html += "</p>";
    panel.innerHTML = html;
    panel.hidden = false;
    panel.scrollIntoView({ block: "nearest" });
  }

  /* ---------- search ---------- */

  function searchAll(q) {
    var query = (q || "").trim().toLowerCase();
    var out = els.results;
    if (!out) return;
    if (query.length < 2) {
      out.innerHTML = "";
      out.hidden = true;
      return;
    }
    out.hidden = false;
    var tokens = query.split(/\s+/);
    var match = function (text) {
      var t = (text || "").toLowerCase();
      return tokens.every(function (tok) { return t.indexOf(tok) !== -1; });
    };
    var hits = [];
    // Devices and models come from the index — no rows load needed.
    index.devices.forEach(function (d) {
      if (match(d.name + " " + (d.maker || ""))) {
        hits.push({ type: "Device", label: d.name, sub: coverageLabel(d.coverage), id: d.id });
      }
    });
    index.models.forEach(function (m) {
      if (match(m.model + " " + (m.maker || "") + " " + (m.chip || ""))) {
        hits.push({ type: "Model", label: m.model,
          sub: (m.maker || "") + (m.device ? " \u2014 has an exploded page" : " \u2014 no exploded page yet"),
          id: m.device });
      }
    });
    var render = function () {
      var html = "";
      hits.slice(0, 50).forEach(function (h) {
        var href = h.id ? "#/device/" + h.id : "#/";
        html += '<li><a href="' + esc(href) + '"><span class="de-hit-type">' +
          esc(h.type) + '</span> <strong>' + esc(h.label) + "</strong> \u2014 " +
          esc(h.sub) + "</a></li>";
      });
      out.innerHTML = "<p>" + hits.length + " match" + (hits.length === 1 ? "" : "es") +
        (hits.length > 50 ? " (first 50 shown)" : "") + '.</p><ul class="de-hits">' +
        html + "</ul>";
    };
    render();
    // Parts need the rows file; load it once, then append part matches.
    loadRows().then(function () {
      var partHits = [];
      index.devices.forEach(function (d) {
        var devRows = rows[d.id];
        if (!devRows) return;
        Object.keys(devRows).forEach(function (aid) {
          var a = d.assemblies.find(function (x) { return x.id === aid; });
          devRows[aid].forEach(function (r, i) {
            var hay = [r[0], r[1], r[2], r[3], r[4]].join(" ");
            if (match(hay)) {
              partHits.push({ type: "Part",
                label: (r[1] ? r[1] + " \u2014 " : "") + (r[3] || ""),
                sub: d.name + " \u2014 " + (a ? a.title : ""),
                id: d.id, asm: aid, row: i });
            }
          });
        });
      });
      partHits.slice(0, 50).forEach(function (h) {
        hits.push(h);
      });
      var html = "";
      hits.slice(0, 100).forEach(function (h) {
        var href = h.asm !== undefined
          ? "#/device/" + h.id + "/" + h.asm + "/" + h.row
          : (h.id ? "#/device/" + h.id : "#/");
        html += '<li><a href="' + esc(href) + '"><span class="de-hit-type">' +
          esc(h.type) + '</span> <strong>' + esc(h.label) + "</strong> \u2014 " +
          esc(h.sub) + "</a></li>";
      });
      out.innerHTML = "<p>" + hits.length + " match" + (hits.length === 1 ? "" : "es") +
        (hits.length > 100 ? " (first 100 shown)" : "") + '.</p><ul class="de-hits">' +
        html + "</ul>";
    }).catch(function () { /* part search unavailable; device/model hits stay */ });
  }

  /* ---------- panes and hash ---------- */

  function showPane(which) {
    if (els.listPane) els.listPane.hidden = which !== "list";
    if (els.devicePane) els.devicePane.hidden = which !== "device";
    if (els.detail) { els.detail.hidden = true; els.detail.innerHTML = ""; }
  }

  function setHash() {
    var h = "#/";
    if (state.device) {
      h = "#/device/" + state.device;
      if (state.assembly && state.row !== null) h += "/" + state.assembly + "/" + state.row;
    } else if (state.domain !== "all") {
      h = "#/domain/" + state.domain;
    }
    if ((location.hash || "") !== h) history.replaceState(null, "", h);
  }

  function readHash() {
    var h = location.hash || "";
    var m = h.match(/^#\/device\/([^\/]+)(?:\/([^\/]+)\/(\d+))?/);
    if (m) {
      openDevice(m[1], m[2] || null, m[3] === undefined ? null : parseInt(m[3], 10));
      return;
    }
    var d = h.match(/^#\/domain\/(.+)/);
    state.domain = d ? d[1] : "all";
    state.device = null;
    renderDomainChips();
    renderDevices();
    showPane("list");
  }

  /* ---------- init ---------- */

  function init() {
    els.status = $("de-status");
    els.search = $("de-search");
    els.results = $("de-results");
    els.domains = $("de-domains");
    els.devices = $("de-devices");
    els.count = $("de-count");
    els.listPane = $("de-list-pane");
    els.devicePane = $("de-device-pane");
    els.device = $("de-device");
    els.detail = $("de-detail");
    if (els.search) {
      var timer = null;
      els.search.addEventListener("input", function () {
        clearTimeout(timer);
        timer = setTimeout(function () { searchAll(els.search.value); }, 200);
      });
    }
    window.addEventListener("hashchange", readHash);
    loadJson("/data/device-explorer.json").then(function (data) {
      index = data;
      var totalRows = 0, totalFigs = 0;
      data.devices.forEach(function (d) {
        d.assemblies.forEach(function (a) {
          totalRows += a.rows || 0;
          totalFigs += (a.figs || []).length;
        });
      });
      var totals = $("de-totals");
      if (totals) {
        totals.textContent = data.devices.length + " devices \u00b7 " +
          totalFigs + " diagrams \u00b7 " + totalRows.toLocaleString("en-US") +
          " parts \u00b7 " + data.models.length + " models";
      }
      renderDomainChips();
      renderDevices();
      readHash();
    }).catch(function () {
      setStatus("The explorer data could not be loaded. The device pages linked below still work.");
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
