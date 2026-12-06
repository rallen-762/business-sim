// The Firm Dashboard's price knob (Robert, 2026-12-05; mockup
// docs/mockups/price-knob.html, iteration 2 "Soft-Touch Amp Knob").
//
// The typed box #price is the ONE field that posts; everything here only
// writes to it and fires its input event, so the page's own priceFromBox()
// -> recalc() path runs exactly as for typing, exact cents survive, and
// without JavaScript the box simply works on its own.
//
// Turning is RELATIVE: grabbing changes nothing, the price moves by how far
// you turn from where you grabbed (a jump-to-pointer knob leapt $80 -> $148
// on a grab in testing). Deliberate jumps: tap a scale number. No mouse-wheel
// turning: scrolling the page past the knob must never change a price.
(function () {
  var host = document.getElementById("price-knob");
  var box = document.getElementById("price");
  if (!host || !box) return;

  var MIN = 0, MAX = 300, START = -135, SWEEP = 270, C = 150, R = 124;
  var NS = "http://www.w3.org/2000/svg";
  var cost = 0, breakEven = null;

  function el(tag, attrs, parent) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function clamp(p) { return Math.min(MAX, Math.max(MIN, p)); }
  function ang(p) { return START + SWEEP * (clamp(p) - MIN) / (MAX - MIN); }
  function pt(a, r) { var t = a * Math.PI / 180; return [C + r * Math.sin(t), C - r * Math.cos(t)]; }
  function arc(a1, a2, r) {
    if (a2 <= a1) return "";
    var s = pt(a1, r), e = pt(a2, r);
    return "M" + s[0] + " " + s[1] + " A" + r + " " + r + " 0 " + (a2 - a1 > 180 ? 1 : 0) + " 1 " + e[0] + " " + e[1];
  }

  // --- build: scale, then the knob body on top ---------------------------
  var dial = document.createElement("div");
  dial.className = "pk-dial";
  dial.tabIndex = 0;
  dial.setAttribute("role", "slider");
  dial.setAttribute("aria-label", "Price knob");
  dial.setAttribute("aria-valuemin", MIN);
  dial.setAttribute("aria-valuemax", MAX);
  host.appendChild(dial);

  var svg = el("svg", { viewBox: "0 0 300 300", "class": "pk-scale", "aria-hidden": "true" }, dial);
  el("path", { d: arc(START, START + SWEEP, R), "class": "pk-track" }, svg);
  var fill = el("path", { "class": "pk-fill" }, svg);
  // Two red zones: below break-even (your spending isn't covered even if
  // every unit sells), and inside it, below cost (every unit loses money).
  var under = el("path", { "class": "pk-under" }, svg);
  var loss = el("path", { "class": "pk-loss" }, svg);
  for (var p = MIN; p <= MAX; p += 10) {
    var a = ang(p), big = p % 50 === 0, i = pt(a, 134), o = pt(a, big ? 145 : 140);
    el("line", { x1: i[0], y1: i[1], x2: o[0], y2: o[1], "class": "pk-tick" + (big ? " major" : "") }, svg);
  }
  [0, 100, 200, 300].forEach(function (v) {
    var at = pt(ang(v), 163);
    var t = el("text", { x: at[0], y: at[1], "class": "pk-jump", "data-jump": v }, svg);
    t.textContent = "$" + v;
  });

  var knob = document.createElement("div");
  knob.className = "pk-knob";
  knob.innerHTML = '<div class="pk-cap"><div class="pk-face"></div><div class="pk-dot"></div></div><div class="pk-price"></div>';
  dial.appendChild(knob);
  var cap = knob.querySelector(".pk-cap"), label = knob.querySelector(".pk-price");

  // --- show a price (never writes the box) --------------------------------
  function current() { var v = parseFloat(box.value); return isFinite(v) ? v : 0; }
  function show(v) {
    if (!isFinite(v)) v = 0;
    var a = ang(v);
    fill.setAttribute("d", arc(START, a, R));
    var red = breakEven != null ? v < breakEven : v < cost;   // in the red, or in the black
    host.classList.toggle("is-losing", red);
    cap.style.transform = "rotate(" + a + "deg)";
    label.textContent = "$" + (Number.isInteger(v) ? v : v.toFixed(2));
    dial.setAttribute("aria-valuenow", v);
    dial.setAttribute("aria-valuetext", "$" + v.toFixed(2));
  }
  var legend = document.createElement("p");
  legend.className = "pk-legend";
  host.appendChild(legend);
  var money2 = function (v) { return "$" + v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); };
  function setMarks(c, be) {
    cost = c || 0;
    breakEven = (be != null && isFinite(be)) ? be : null;
    loss.setAttribute("d", arc(START, ang(cost), R));
    under.setAttribute("d", breakEven != null && breakEven > cost ? arc(ang(cost), ang(breakEven), R) : "");
    legend.innerHTML = '<span class="pk-key pk-key-cost"></span>Each one costs you <b>' + money2(cost) + "</b> to make"
      + (breakEven != null && breakEven > cost + 0.005
        ? ' <span class="pk-key pk-key-under"></span>Break-even <b>' + money2(breakEven) + "</b> covers all this round's spending if every unit sells"
        : "");
    show(current());
  }
  // --- write a price: through the box, as if typed ------------------------
  function write(v) {
    v = Math.round(Math.max(0, v) * 100) / 100;
    box.value = Number.isInteger(v) ? String(v) : v.toFixed(2);
    box.dispatchEvent(new Event("input", { bubbles: true }));
  }

  // --- turning, relative to the grab --------------------------------------
  function pointerAngle(e) {
    var b = dial.getBoundingClientRect();
    return Math.atan2(e.clientX - b.left - b.width / 2, -(e.clientY - b.top - b.height / 2)) * 180 / Math.PI;
  }
  var lastA = null, exact = 0;
  function press(on) { knob.classList.toggle("is-down", on); }
  dial.addEventListener("pointerdown", function (e) {
    var jump = e.target.closest && e.target.closest("[data-jump]");
    if (jump) { write(+jump.getAttribute("data-jump")); return; }
    dial.setPointerCapture(e.pointerId);
    press(true);
    lastA = pointerAngle(e);
    exact = clamp(current());
  });
  dial.addEventListener("pointermove", function (e) {
    if (!dial.hasPointerCapture(e.pointerId)) return;
    var a = pointerAngle(e), d = a - lastA;
    if (d > 180) d -= 360;
    if (d < -180) d += 360;
    lastA = a;
    exact = clamp(exact + d / SWEEP * (MAX - MIN));
    var whole = Math.round(exact);
    if (whole !== current()) write(whole);   // turning moves in whole dollars
  });
  ["pointerup", "pointercancel", "lostpointercapture"].forEach(function (ev) {
    dial.addEventListener(ev, function () { press(false); });
  });
  dial.addEventListener("keydown", function (e) {
    var d = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1, PageUp: 5, PageDown: -5 }[e.key];
    if (!d) return;
    e.preventDefault();
    press(true);
    write(current() + d);
  });
  dial.addEventListener("keyup", function () { press(false); });

  // the -$5 ... +$5 buttons keep cents ($64.50 + $1 = $65.50)
  var steps = document.getElementById("price-steps");
  if (steps) {
    steps.querySelectorAll("[data-step]").forEach(function (b) { b.hidden = false; });
    steps.addEventListener("click", function (e) {
      var b = e.target.closest("[data-step]");
      if (b) write(current() + parseFloat(b.getAttribute("data-step")));
    });
  }

  host.hidden = false;
  show(current());
  window.priceKnob = { show: show, setMarks: setMarks };
})();
