/* Demand curve on the Competitive Intelligence Report (docs/BACKLOG.md #1, mockup A).
 *
 * Draws one bold aggregate curve (every customer, every tier) and one thin curve
 * per customer segment, from the sales that really happened: "units bought at this
 * price or higher". Drag (or tap) along the chart to read any price; the line under
 * the chart shows the segments adding up to the aggregate.
 *
 * The numbers come from the server (market_data.demand_curve_data) as JSON in
 * #demand-data: [price, [units per segment]]. Nothing here knows the buyers'
 * hidden willingness-to-pay. The raw curve is a staircase (one step per price a
 * company charged); it is smoothed with a plain moving average, which is linear,
 * so the segment curves still add up exactly to the aggregate.
 *
 * Without scripts the card shows its heading and a short note instead of the chart.
 */
(function () {
  "use strict";
  var dataEl = document.getElementById("demand-data"), host = document.getElementById("demand-chart");
  if (!dataEl || !host) return;
  var D;
  try { D = JSON.parse(dataEl.textContent); } catch (e) { return; }
  var segs = D.segments, pts = D.points, NS = segs.length;
  if (!pts.length) return;

  var W = 720, H = 380, M = { l: 62, r: 16, t: 16, b: 44 };
  var GLOW = "#BFF3EA";

  function fmt(n) { return Math.round(n).toLocaleString("en-US"); }
  function short(n) { return n >= 1000 ? (Math.round(n / 100) / 10) + "k" : String(Math.round(n)); }
  function nice(v) { // next 1-2-5 step at or above v
    var p = Math.pow(10, Math.floor(Math.log10(v))), m = v / p;
    return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p;
  }

  var maxPrice = pts[pts.length - 1][0];
  var XMAX = Math.max(50, Math.ceil(maxPrice * 1.2 / 10) * 10);
  var HALF = Math.max(3, maxPrice * 0.06);            // smoothing half-width in dollars

  // raw staircase: units (for one segment, or -1 = all) bought at this price or higher
  function raw(idx, price) {
    var t = 0, i, j;
    for (i = 0; i < pts.length; i++) {
      if (pts[i][0] >= price) {
        if (idx < 0) { for (j = 0; j < NS; j++) t += pts[i][1][j]; } else t += pts[i][1][idx];
      }
    }
    return t;
  }
  function Q(idx, price) { // smoothed
    var t = 0, n = 0, d;
    for (d = -HALF; d <= HALF + 1e-9; d += HALF / 10) { t += raw(idx, price + d); n++; }
    return t / n;
  }

  // precompute the curves on a $1 grid
  var grid = [], series = [], p, s;
  for (p = 0; p <= XMAX; p++) grid.push(p);
  for (s = -1; s < NS; s++) series.push(grid.map(function (g) { return Q(s, g); }));
  var total = series[0];                              // index 0 = aggregate; 1..NS = segments
  var YMAX = nice(total[0] * 1.05 || 1);

  function X(v) { return M.l + (v / XMAX) * (W - M.l - M.r); }
  function Y(v) { return H - M.b - (v / YMAX) * (H - M.t - M.b); }
  function path(vals) {
    var d = "", i;
    for (i = 0; i < grid.length; i++) d += (i ? "L" : "M") + X(grid[i]).toFixed(1) + " " + Y(vals[i]).toFixed(1);
    return d;
  }

  var svg = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Demand curves: units bought at each price or higher, for all customers and for each customer segment">';
  var t, step = YMAX / 4, xstep = XMAX > 200 ? 50 : 25;
  svg += '<g class="dc-grid">';
  for (t = 0; t <= YMAX + 1; t += step) svg += '<line x1="' + M.l + '" x2="' + (W - M.r) + '" y1="' + Y(t) + '" y2="' + Y(t) + '"/>';
  svg += '</g><g class="dc-axis">';
  for (t = 0; t <= YMAX + 1; t += step) svg += '<text x="' + (M.l - 8) + '" y="' + (Y(t) + 5) + '" text-anchor="end">' + (t === 0 ? "0" : short(t)) + "</text>";
  for (t = 0; t <= XMAX; t += xstep) svg += '<text x="' + X(t) + '" y="' + (H - M.b + 22) + '" text-anchor="middle">$' + t + "</text>";
  svg += '<text x="' + (M.l + (W - M.l - M.r) / 2) + '" y="' + (H - 6) + '" text-anchor="middle">Price</text></g>';
  segs.forEach(function (g, i) { svg += '<path class="dc-seg" d="' + path(series[i + 1]) + '" stroke="' + g.color + '"/>'; });
  svg += '<path class="dc-total" d="' + path(total) + '"/>';
  pts.forEach(function (pt) { // where companies actually priced
    var v = 0, j; for (j = 0; j < NS; j++) v += pt[1][j];
    if (v > 0) svg += '<circle class="dc-dot" cx="' + X(pt[0]).toFixed(1) + '" cy="' + Y(Q(-1, pt[0])).toFixed(1) + '" r="3.5"/>';
  });
  svg += '<line class="dc-cursor" id="dc-line" y1="' + M.t + '" y2="' + (H - M.b) + '"/><circle class="dc-knob" id="dc-knob" r="6"/></svg>';

  host.innerHTML = svg;
  var node = host.querySelector("svg"), line = document.getElementById("dc-line"), knob = document.getElementById("dc-knob");
  var legend = document.getElementById("demand-legend"), sum = document.getElementById("demand-sum"), read = document.getElementById("demand-read");

  if (legend) {
    legend.innerHTML = '<span><i class="dc-key-total"></i><b>Aggregate demand</b></span>' +
      segs.map(function (g) { return '<span><i style="background:' + g.color + '"></i>' + g.label + "</span>"; }).join("");
  }

  function at(price) {
    var x = X(price), i = Math.round(price), tot = total[Math.min(Math.max(i, 0), XMAX)];
    line.setAttribute("x1", x); line.setAttribute("x2", x);
    knob.setAttribute("cx", x); knob.setAttribute("cy", Y(tot));
    var parts = segs.map(function (g, k) { return { g: g, v: series[k + 1][Math.min(Math.max(i, 0), XMAX)] }; });
    if (sum) {
      sum.innerHTML = "At <b>$" + Math.round(price) + "</b>: " +
        parts.map(function (o) { return '<span style="color:' + o.g.color + '">' + fmt(o.v) + "</span>"; }).join(" + ") +
        " = <b>" + fmt(tot) + "</b> aggregate";
    }
    if (read) {
      read.innerHTML = '<div><small>Price</small><strong>$' + Math.round(price) + "</strong></div>" +
        '<div class="is-total"><small>Aggregate demand</small><strong>' + fmt(tot) + "</strong></div>" +
        parts.map(function (o) { return '<div><small style="color:' + o.g.color + '">' + o.g.label + "</small><strong>" + fmt(o.v) + "</strong></div>"; }).join("");
    }
  }
  function priceAt(e) {
    var r = node.getBoundingClientRect(), x = (e.clientX - r.left) / r.width * W;
    return Math.max(0, Math.min(XMAX, (x - M.l) / (W - M.l - M.r) * XMAX));
  }
  node.addEventListener("pointermove", function (e) { at(priceAt(e)); });
  node.addEventListener("pointerdown", function (e) { at(priceAt(e)); });

  // start at the price where half of all units were sold at that price or higher
  var half = total[0] / 2, start = 0;
  while (start < XMAX && total[start] > half) start++;
  at(start);
})();
