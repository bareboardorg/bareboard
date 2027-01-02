 








(function () {
  "use strict";

  var ladder = document.getElementById("coverage-ladder");
  if (!ladder) return;

  var ids = {
    Confirmed: "ladder-count-confirmed",
    Researching: "ladder-count-researching",
    Stalled: "ladder-count-stalled",
    Submitted: "ladder-count-submitted",
    total: "ladder-count-total"
  };

  function setCount(id, value) {
    var el = document.getElementById(id);
    if (el && typeof value === "number") el.textContent = String(value);
  }

  BB.loadJson("/data/census-status.json",
    function (data) {
      var counts = data && data.counts;
      if (!counts) return;
      setCount(ids.Confirmed, counts.Confirmed);
      setCount(ids.Researching, counts.Researching);
      setCount(ids.Stalled, counts.Stalled);
      setCount(ids.Submitted, counts.Submitted);
      setCount(ids.total, data.total);
      ladder.setAttribute("data-rendered-from", "data/census-status.json");
    },
    function () {   });
})();
