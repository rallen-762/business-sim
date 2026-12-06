// The projector's storefront walk-in (Robert, 2026-12-05). Ported from the
// storefront handoff (../Graphic Tiles and Images/Business Sim Graphics/v2/
// storefront-handoff/HANDOFF.md): shoppers come in along the pavement on a
// curved path, turn from side view to three-quarter rear to rear as they
// square up to the doors, the doors slide open, and they disappear inside.
//
// This script ONLY draws people and doors, on a transparent canvas over each
// row of shops. Everything else is server-side and plain markup: how many
// people each shop gets and who won (market_data.mall_scene), the timing
// (market_data.MALL_TIMING, read from data-timing), the storefronts, signs
// and the winner's amber glow (CSS). With scripts or motion off, the street
// still shows; it just has no people.
//
// It runs on the document's animation clock (document.timeline), the same
// one the CSS fold and sign glow use, so the people can't drift out of step.
(function () {
  "use strict";
  var mall = document.querySelector(".mall[data-timing]");
  if (!mall || !window.HTMLCanvasElement) return;
  if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  var T = JSON.parse(mall.dataset.timing);
  // Cropped storefront, in its own pixels (tools/prepare_storefront.py, BAY).
  var BAY_W = 941;
  var DOOR = { left: 345, right: 600, top: 672, threshold: 1012 };
  DOOR.x = (DOOR.left + DOOR.right) / 2;
  DOOR.w = DOOR.right - DOOR.left;
  DOOR.h = DOOR.threshold - DOOR.top;
  // The handoff's numbers were for a 122px-tall doorway; this one is 340px.
  var K = DOOR.h / 122;
  var FRAME_W = 94, FRAME_H = 166, FRAMES = 4, MAX_SHOPPERS = 22, CROSSED = 0.82;

  function load(src) {
    return new Promise(function (resolve, reject) {
      var img = new Image();
      img.onload = function () { resolve(img); };
      img.onerror = reject;
      img.src = src;
    });
  }

  // One shop's schedule: the handoff's buildSchedule, with the scale and
  // timing handed down from the server.
  function schedule(store, count, walkerTypes) {
    var share = count / MAX_SHOPPERS;
    var spread = T.spread * Math.pow(share, 0.75);
    var out = [];
    for (var i = 0; i < count; i++) {
      var side = (i + store) % 2 === 0 ? -1 : 1;
      out.push({
        start: store * T.lag + (count <= 1 ? 0 : i * spread / (count - 1)),
        duration: T.walk + ((i + store) % 3) * T.pace,
        side: side,
        offset: side * (113 + ((i * 17 + store * 7) % 43)) * K,
        target: (((i * 7) % 23) - 11) * K,
        walker: (walkerTypes[i] || 1) - 1,
        stride: 0.94 + ((i + store * 3) % 5) * 0.055,
        height: (104 + ((i * 9 + store * 5) % 18)) * K,
        forecourt: (100 + ((i * 5 + store * 7) % 30)) * K,
      });
    }
    return out;
  }

  function locate(p, t) {
    var progress = (t - p.start) / p.duration;
    var approach = Math.min(progress / CROSSED, 1);
    var inside = Math.max(0, (progress - CROSSED) / (1 - CROSSED));
    // The curved approach starts parallel to the shopfronts and ends square to the doors.
    var offset = p.offset * Math.pow(1 - approach, 2);
    var depth = p.forecourt * (1 - approach * approach);
    var heading = Math.atan2(p.forecourt * approach, Math.abs(p.offset) * (1 - approach));
    return {
      p: p,
      x: DOOR.x + p.target + offset,
      y: DOOR.threshold + depth - inside * 26 * K,
      h: p.height * (1 - 0.37 * approach * approach - 0.11 * inside),
      angle: heading < 0.39 ? 0 : heading < 1.06 ? 1 : 2,
      inside: inside,
      alpha: Math.min(1, progress / 0.10) * (1 - Math.pow(inside, 1.7)),
    };
  }

  function opening(p, t) {
    var crossing = p.start + p.duration * CROSSED;
    var v = Math.max(0, Math.min(1, (t - crossing + 0.49) / 0.31, (crossing + 0.72 - t) / 0.28));
    return v * v * (3 - 2 * v);
  }

  function drawShopper(ctx, walkers, pos, t) {
    var p = pos.p, img = walkers[p.walker % walkers.length];
    var frame = Math.floor(((t - p.start) / p.stride) * FRAMES) % FRAMES;
    var w = pos.h * FRAME_W / FRAME_H;
    ctx.save();
    if (pos.inside === 0) {
      ctx.fillStyle = "rgba(0, 5, 10, " + (pos.alpha * 0.24) + ")";
      ctx.beginPath();
      ctx.ellipse(pos.x, pos.y, pos.h * 0.16, pos.h * 0.042, 0, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = pos.alpha;
    ctx.translate(pos.x, pos.y);
    ctx.scale(p.side > 0 && pos.angle !== 2 ? -1 : 1, 1);
    ctx.drawImage(img, frame * FRAME_W, pos.angle * FRAME_H, FRAME_W, FRAME_H, -w / 2, -pos.h * 0.94, w, pos.h);
    ctx.restore();
  }

  // Doors: while someone is crossing, the lit interior shows and the two
  // glass leaves (cut from the storefront itself) slide apart over it.
  function drawDoor(ctx, bayImg, open, drawInside) {
    var half = DOOR.w / 2, shift = half * 0.82 * open;
    ctx.save();
    ctx.beginPath();
    ctx.rect(DOOR.left, DOOR.top, DOOR.w, DOOR.h);
    ctx.clip();
    // The opening shows the shop's own lit interior: each half of the door
    // plate with its frame bars trimmed off and stretched back to size, so
    // it reads as clear glass with the store behind it (the handoff's trick).
    for (var side = 0; side < 2; side++) {
      var ox = side * half;
      ctx.drawImage(bayImg, DOOR.left + ox + 7, DOOR.top, half - 14, DOOR.h, DOOR.left + ox, DOOR.top, half, DOOR.h);
    }
    drawInside();
    ctx.drawImage(bayImg, DOOR.left, DOOR.top, half, DOOR.h, DOOR.left - shift, DOOR.top, half, DOOR.h);
    ctx.drawImage(bayImg, DOOR.x, DOOR.top, half, DOOR.h, DOOR.x + shift, DOOR.top, half, DOOR.h);
    ctx.restore();
  }

  function start(bayImg, walkers) {
    var rows = Array.prototype.map.call(mall.querySelectorAll(".mall-strip"), function (strip) {
      var bays = Array.prototype.map.call(strip.querySelectorAll(".mall-bay"), function (el) {
        var store = +el.dataset.store;
        var types = (el.dataset.walkers || "").split(",").filter(Boolean).map(Number);
        return { el: el, people: schedule(store, +el.dataset.shoppers || 0, types) };
      });
      return { strip: strip, canvas: strip.querySelector(".mall-canvas"), bays: bays };
    });
    var end = T.intro + 0.3;

    function frame() {
      var t = (document.timeline ? document.timeline.currentTime : performance.now()) / 1000;
      rows.forEach(function (row) {
        var cw = row.strip.clientWidth, ch = row.strip.clientHeight, dpr = window.devicePixelRatio || 1;
        if (row.canvas.width !== Math.round(cw * dpr) || row.canvas.height !== Math.round(ch * dpr)) {
          row.canvas.width = Math.round(cw * dpr);
          row.canvas.height = Math.round(ch * dpr);
        }
        var ctx = row.canvas.getContext("2d");
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.clearRect(0, 0, row.canvas.width, row.canvas.height);
        row.bays.forEach(function (bay) {
          var s = (bay.el.clientWidth / BAY_W) * dpr;
          ctx.setTransform(s, 0, 0, s, bay.el.offsetLeft * dpr, bay.el.offsetTop * dpr);
          var active = bay.people
            .filter(function (p) { return t >= p.start && t < p.start + p.duration; })
            .map(function (p) { return locate(p, t); })
            .sort(function (a, b) { return a.y - b.y; });
          var open = 0;
          bay.people.forEach(function (p) { open = Math.max(open, opening(p, t)); });
          if (open > 0) {
            drawDoor(ctx, bayImg, open, function () {
              active.filter(function (a) { return a.inside > 0; }).forEach(function (a) { drawShopper(ctx, walkers, a, t); });
            });
          }
          active.filter(function (a) { return a.inside === 0; }).forEach(function (a) { drawShopper(ctx, walkers, a, t); });
        });
      });
      if (t < end) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  var walkerSrcs = (mall.dataset.walkers || "").split(",").filter(Boolean);
  Promise.all([load(mall.dataset.bay)].concat(walkerSrcs.map(load)))
    .then(function (imgs) { start(imgs[0], imgs.slice(1)); })
    .catch(function () { /* images failed: the plain street still shows */ });
})();
