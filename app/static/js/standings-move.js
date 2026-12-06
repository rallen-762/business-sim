// Kahoot-style standings move (Robert, 2026-12-06). When a round changes the
// order, the board first shows last round's order, then the rows slide into
// the new one while the bars grow and the dollar totals count up.
//
// Pure decoration on top of a board that is already correct: the server
// renders the NEW order and the right numbers; each row only carries where it
// stood before (data-from-rank, data-from-value, data-from-pct). With scripts
// off, reduced motion on, or no history (round 1), nothing here runs and the
// board is simply the final standings.
//
// It rides the same clock as the CSS row reveal (the rows' own animation
// start times), so it begins after the last row has arrived, whatever the
// mall intro or the number of teams.
(function () {
  "use strict";
  var box = document.querySelector(".present-rows");
  if (!box || !Element.prototype.animate) return;
  if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var rows = [].slice.call(box.querySelectorAll(".present-row"));
  if (rows.length < 2 || rows.some(function (r) { return r.dataset.fromRank == null; })) return;

  var HOLD_MS = 650;      // last row has landed; a beat to see the old order
  var MOVE_MS = 1150;     // the slide itself
  var EASE = "cubic-bezier(.65,0,.25,1)";
  var running = [], generation = 0;

  // The final rank numbers, remembered before they are swapped for the old ones.
  rows.forEach(function (r) { r.dataset.rank = r.querySelector(".present-rank").textContent; });

  function money(n) {
    var v = Math.round(n);
    return (v < 0 ? "-" : "") + "$" + Math.abs(v).toLocaleString("en-US");
  }

  // Where each row sits relative to its real place if the board were still in
  // last round's order (layout offsets ignore transforms, so this is stable).
  function offsets() {
    var gap = parseFloat(getComputedStyle(box).rowGap) || 0;
    var y = Math.min.apply(null, rows.map(function (r) { return r.offsetTop; }));
    var out = new Map();
    rows.slice().sort(function (a, b) { return a.dataset.fromRank - b.dataset.fromRank; })
      .forEach(function (r) { out.set(r, y - r.offsetTop); y += r.offsetHeight + gap; });
    return out;
  }

  // Start every row in last round's order at once, so not even the first frame
  // of the reveal shows the new order.
  function placeInOldOrder() {
    var shifts = offsets();
    rows.forEach(function (r) {
      r.style.translate = "0 " + shifts.get(r) + "px";
      r.querySelector(".present-rank").textContent = r.dataset.fromRank;
      r.querySelector(".present-value").textContent = money(+r.dataset.fromValue);
      r.querySelector(".present-bar-fill").style.width = r.dataset.fromPct + "%";
    });
  }

  // When the CSS reveal finishes (document-timeline ms): after the last row's
  // rise-in, however long the mall intro held it back.
  function revealEnd() {
    var end = 0;
    rows.forEach(function (r) {
      r.getAnimations().forEach(function (a) {
        if (!(a.effect && a.effect.getComputedTiming) || a.startTime == null) return;
        var t = a.effect.getComputedTiming();
        if (isFinite(t.delay + t.duration)) end = Math.max(end, a.startTime + t.delay + t.duration);
      });
    });
    return end || document.timeline.currentTime;
  }

  function build() {
    var mine = ++generation;
    running.forEach(function (a) { a.cancel(); });
    running = [];
    var shifts = offsets(), t0 = revealEnd() + HOLD_MS;
    rows.forEach(function (row) {
      var rank = row.querySelector(".present-rank"), fill = row.querySelector(".present-bar-fill");
      var value = row.querySelector(".present-value");
      var from = +row.dataset.fromValue, to = +row.dataset.value;
      var toPct = parseFloat(fill.style.getPropertyValue("--bar-pct")) || 2;
      var slide = row.animate([{ translate: "0 " + shifts.get(row) + "px" }, { translate: "0 0" }],
        { duration: MOVE_MS, easing: EASE, fill: "both" });
      var bar = fill.animate([{ width: row.dataset.fromPct + "%" }, { width: toPct + "%" }],
        { duration: MOVE_MS, easing: EASE, fill: "both" });
      [slide, bar].forEach(function (a) { a.startTime = t0; running.push(a); });
      row.style.translate = "";          // the animation now holds the old position
      fill.style.width = "";

      // Count the total and swap the rank number on the same clock.
      (function tick() {
        if (mine !== generation) return;
        var p = (document.timeline.currentTime - t0) / MOVE_MS;
        if (p < 0) { requestAnimationFrame(tick); return; }
        p = Math.min(1, p);
        var e = p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
        value.textContent = money(from + (to - from) * e);
        rank.textContent = p > 0.5 ? row.dataset.rank : row.dataset.fromRank;
        if (p < 1) requestAnimationFrame(tick);
      })();
    });
  }

  placeInOldOrder();
  // Wait for the CSS reveal to have actually started (its start times are
  // unset until the first frame), then schedule the move after it.
  var pending = [];
  rows.forEach(function (r) { r.getAnimations().forEach(function (a) { pending.push(a.ready); }); });
  Promise.all(pending).then(build);
  // Fonts and images can change row heights after first layout; if they did,
  // rebuild so the old-order offsets still land each row exactly.
  window.addEventListener("load", function () {
    if (document.timeline.currentTime < revealEnd() + HOLD_MS) { placeInOldOrder(); build(); }
  });
})();
