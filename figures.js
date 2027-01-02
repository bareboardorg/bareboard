 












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
      return;  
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
         
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
