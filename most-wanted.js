 






(function () {
  "use strict";

  var board = document.getElementById("mw-board");
  if (!board) return;

  function renderEntry(entry) {
    var rows = [
      ["Sought for:", entry.soughtFor],
      ["Why it matters:", entry.whyItMatters],
      ["Priority:", entry.priority]
    ];
    var body = rows.map(function (row) {
      return "<p><strong>" + row[0] + "</strong> " + BB.esc(row[1]) + "</p>";
    }).join("");
    return "<li><h3>" + BB.esc(entry.name) + "</h3>" + body + "</li>";
  }

  BB.loadJson("/data/most-wanted.json",
    function (data) {
      var entries = data && data.entries;
      if (!Array.isArray(entries) || entries.length === 0) return;
      board.innerHTML = entries.map(renderEntry).join("");
      board.setAttribute("data-rendered-from", "data/most-wanted.json");
    },
    function () {   });
})();
