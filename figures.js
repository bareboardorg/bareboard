/* BareBoard front-page figure — written from scratch for bareboard.org.
 *
 * Each category front page carries one of the site's ten film-still
 * figures as a static block, so the page is complete with no script
 * at all. When a script runs, this file deals one figure at random
 * from figures.json and swaps it into the slot: one pick per page
 * load, no rotation, no timer. If the figure file cannot be loaded
 * or does not parse, the static figure stays exactly as written.
 *
 * No cookies, no storage, no network calls beyond the site's own
 * figures.json. Captions are set with innerHTML because they are the
 * site's own markup, carried verbatim from the pages they live on.
 */
(function () {
  "use strict";

  function dataUrl() {
    var here = document.currentScript;
    if (here && here.src) {
      return here.src.replace(/[^/]*$/, "") + "figures.json";
    }
    return "/figures.json";
  }

  function swap(slot, entry) {
    var img = slot.querySelector("img");
    var caption = slot.querySelector("figcaption");
    if (!img || !caption) {
      return;
    }
    if (!entry || typeof entry.img !== "string" ||
        typeof entry.alt !== "string" ||
        typeof entry.caption !== "string") {
      return; /* a malformed entry leaves the static figure alone */
    }
    img.src = entry.img;
    img.alt = entry.alt;
    caption.innerHTML = entry.caption;
  }

  function init() {
    var slot = document.getElementById("bb-figure-slot");
    if (!slot) {
      return;
    }
    fetch(dataUrl(), { credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok) {
          throw new Error("figures unavailable");
        }
        return response.json();
      })
      .then(function (data) {
        if (data && data.length > 0) {
          var pick = Math.floor(Math.random() * data.length);
          swap(slot, data[pick]);
        }
      })
      .catch(function () {
        /* The static figure simply stays. */
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
