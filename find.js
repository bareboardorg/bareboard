/* Find a device — progressive enhancement for /find.html only.
 *
 * The page is complete without this file: the form is a real GET form
 * and the full A–Z index is static HTML below the results region.
 * When a query arrives (?q=...), this script fetches the same-origin
 * search index, ranks it, and fills #find-results. The static index
 * is never removed or hidden.
 */
(function () {
  "use strict";

  var region = document.getElementById("find-results");
  if (!region) return;

  var params = new URLSearchParams(location.search);
  var query = (params.get("q") || "").trim();
  if (!query) return;

  /* Put the query back in the page's own search box. */
  var box = document.querySelector('.find-form input[name="q"]');
  if (box) box.value = query;

  var needle = query.toLowerCase();

  /* A fault-code-shaped query gets a pointer at the fault-code index:
     it mentions bars, flashes or codes alongside a digit, or it opens
     with a bar count ("7 bars"). */
  function looksLikeFaultCode(q) {
    if (/^\d+\s*bars?/i.test(q)) return true;
    return /\d/.test(q) && /(bar|flash|code)/i.test(q);
  }

  /* Ranking tiers: exact title first, then title contains, then a
     heading contains, then body text contains. Case-insensitive. */
  function tier(entry) {
    var title = (entry.title || "").toLowerCase();
    if (title === needle) return 0;
    if (title.indexOf(needle) !== -1) return 1;
    var headings = (entry.headings || []).join(" ").toLowerCase();
    if (headings.indexOf(needle) !== -1) return 2;
    var body = (entry.text || "").toLowerCase();
    if (body.indexOf(needle) !== -1) return 3;
    return -1;
  }

  function render(hits) {
    region.innerHTML = "";
    if (looksLikeFaultCode(query)) {
      var hint = document.createElement("p");
      hint.className = "find-hint";
      hint.appendChild(document.createTextNode(
        "That looks like a fault code. The "));
      var hintLink = document.createElement("a");
      hintLink.href = "/symptoms.html";
      hintLink.textContent = "fault codes & symptoms index";
      hint.appendChild(hintLink);
      hint.appendChild(document.createTextNode(
        " lists the codes by controller family."));
      region.appendChild(hint);
    }
    if (hits.length === 0) {
      var none = document.createElement("p");
      none.textContent = "No results for \u201C" + query +
        "\u201D. The full index below lists every device on the site.";
      region.appendChild(none);
      return;
    }
    var heading = document.createElement("p");
    heading.textContent = "Results for \u201C" + query + "\u201D:";
    region.appendChild(heading);
    var list = document.createElement("ul");
    list.className = "find-results-list";
    hits.forEach(function (entry) {
      var item = document.createElement("li");
      var link = document.createElement("a");
      link.href = entry.url;
      link.textContent = entry.title;
      item.appendChild(link);
      list.appendChild(item);
    });
    region.appendChild(list);
  }

  fetch("/search-index.json")
    .then(function (response) {
      if (!response.ok) throw new Error("http " + response.status);
      return response.json();
    })
    .then(function (index) {
      var found = [];
      index.forEach(function (entry, order) {
        var t = tier(entry);
        if (t !== -1) found.push({ entry: entry, tier: t, order: order });
      });
      found.sort(function (a, b) {
        return (a.tier - b.tier) || (a.order - b.order);
      });
      render(found.slice(0, 25).map(function (hit) { return hit.entry; }));
    })
    .catch(function () {
      region.innerHTML = "";
      var note = document.createElement("p");
      note.textContent = "Search index unavailable \u2014 the full " +
        "index below still works.";
      region.appendChild(note);
    });
})();
