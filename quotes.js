/* BareBoard epigraph rotator — written from scratch for bareboard.org.
 *
 * One quotation at a time in the footer slot: fade in, rest, fade out,
 * next. The order is a shuffled deck, so nothing repeats until every
 * quote has had a turn, and a reshuffle never deals the quote that is
 * already showing. The clock runs on visible time only — a hidden tab
 * pauses mid-quote instead of skipping ahead. Visitors who prefer
 * reduced motion get a single still quote. If the quote file cannot
 * be loaded, the slot stays empty and the page is untouched.
 *
 * No cookies, no storage, no network calls beyond the site's own
 * quotes.json. The words are set with textContent, never markup.
 */
(function () {
  "use strict";

  var HOLD_MS = 4200;   /* fully visible, between the two fades */
  var FADE_MS = 1400;   /* matches the transition in quotes.css */
  var TICK_MS = 200;    /* clock resolution for the phase machine */

  function dataUrl() {
    var here = document.currentScript;
    if (here && here.src) {
      return here.src.replace(/[^/]*$/, "") + "quotes.json";
    }
    return "/quotes.json";
  }

  /* A shuffled deck of indexes. `avoid` is the quote currently on
     screen; a fresh deck never opens with it. */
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
      return; /* one still quote, as requested by the visitor's system */
    }

    /* Phases: hold -> fadeout -> fadein -> hold. Each phase boundary is
       crossed on accumulated visible time, so background tabs rest. */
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
        /* The slot simply stays empty. */
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
