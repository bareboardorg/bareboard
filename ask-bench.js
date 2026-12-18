/* Ask the Bench — progressive enhancement only.
 * The plain HTML forms already compose a mailto: with subject and body
 * fields and work with JavaScript disabled on any browser. This script
 * merely assembles a cleaner, fully encoded message from every field
 * (including the credit choice) when JavaScript happens to exist.
 * Nothing depends on it. ES5 on purpose: the floor is ancient browsers. */
(function () {
  "use strict";
  var forms = document.querySelectorAll("form.bench-form");
  var i, f;
  function onSubmit(form) {
    return function (ev) {
      var fields = form.querySelectorAll("input, textarea, select");
      var subject = "", lines = [], j, el, name, val;
      var lane = form.getAttribute("data-bench-lane") || "bench";
      for (j = 0; j < fields.length; j++) {
        el = fields[j];
        name = el.getAttribute("name");
        if (!name) { continue; }
        if (el.type === "radio" && !el.checked) { continue; }
        if (el.type === "submit") { continue; }
        val = (el.value || "").replace(/^\s+|\s+$/g, "");
        if (name === "subject") { subject = val; continue; }
        if (!val) { continue; }
        lines.push(name.replace(/_/g, " ") + ": " + val);
      }
      if (!subject) { subject = "[BENCH] " + lane; }
      var url = "mailto:contact@bareboard.org?subject=" +
        encodeURIComponent(subject) + "&body=" +
        encodeURIComponent(lines.join("\n\n"));
      if (ev && ev.preventDefault) { ev.preventDefault(); }
      window.location.href = url;
    };
  }
  for (i = 0; i < forms.length; i++) {
    f = forms[i];
    if (f.addEventListener) { f.addEventListener("submit", onSubmit(f), false); }
    else if (f.attachEvent) { f.attachEvent("onsubmit", onSubmit(f)); }
  }
})();
