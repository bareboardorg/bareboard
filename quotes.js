 












(function () {
  "use strict";

  var HOLD_MS = 4200;    
  var FADE_MS = 1400;    
  var TICK_MS = 200;     

  function dataUrl() {
    var here = document.currentScript;
    if (here && here.src) {
      return here.src.replace(/[^/]*$/, "") + "quotes.json";
    }
    return "/quotes.json";
  }

   

  function shuffledDeck(count, avoid) {
    var deck = [];
    var i;
    var j;
    var swap;
    for (i = 0; i < count; i += 1) {
      deck.push(i);
    }
    for (i = deck.length - 1; i > 0; i -= 1) {
      j = Math.floor(Math.random() * (i + 1));
      swap = deck[i];
      deck[i] = deck[j];
      deck[j] = swap;
    }
    if (count > 1 && deck[0] === avoid) {
      swap = deck[0];
      deck[0] = deck[1];
      deck[1] = swap;
    }
    return deck;
  }

  function run(inner, textEl, byEl, quotes) {
    var deck = shuffledDeck(quotes.length, -1);
    var turn = 0;
    var current = -1;

    function show(index) {
      current = index;
      textEl.textContent = quotes[index].text;
      byEl.textContent = quotes[index].author;
      inner.classList.add("is-visible");
    }

    function advance() {
      turn += 1;
      if (turn >= deck.length) {
        deck = shuffledDeck(quotes.length, current);
        turn = 0;
      }
      show(deck[turn]);
    }

    show(deck[0]);

    var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    if ((reduced && reduced.matches) || quotes.length < 2) {
      return;  
    }

     

    var phase = "hold";
    var elapsed = 0;
    var last = Date.now();

    window.setInterval(function () {
      var now = Date.now();
      var step = now - last;
      last = now;
      if (document.hidden) {
        return;
      }
      elapsed += step;
      if (phase === "hold" && elapsed >= HOLD_MS) {
        inner.classList.remove("is-visible");
        phase = "fadeout";
        elapsed = 0;
      } else if (phase === "fadeout" && elapsed >= FADE_MS) {
        advance();
        phase = "fadein";
        elapsed = 0;
      } else if (phase === "fadein" && elapsed >= FADE_MS) {
        phase = "hold";
        elapsed = 0;
      }
    }, TICK_MS);
  }

  function init() {
    var slot = document.querySelector(".epigraph");
    if (!slot) {
      return;
    }
    var inner = slot.querySelector(".epigraph-inner");
    var textEl = slot.querySelector(".epigraph-text");
    var byEl = slot.querySelector(".epigraph-by");
    if (!inner || !textEl || !byEl) {
      return;
    }
    fetch(dataUrl(), { credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok) {
          throw new Error("quotes unavailable");
        }
        return response.json();
      })
      .then(function (data) {
        var quotes = (data && data.quotes) || [];
        if (quotes.length > 0) {
          run(inner, textEl, byEl, quotes);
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
