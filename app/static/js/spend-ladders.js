// The Firm Dashboard's spending row (Robert, 2026-12-05; mockups
// docs/mockups/tier-quality-merged.html and decision-row.html, Proposal B).
//
//   Tier & Quality -> three tier cards. The tier you're producing is the
//                     wide, lit card, and its quality meter IS the R&D
//                     ladder; the other two stay narrow with a read-only
//                     meter of the quality they keep. R&D can only be bought
//                     on the tier being produced, which is the rule: you
//                     produce one tier a round, and each keeps its own quality.
//   Advertising    -> ten windows: lit = have, dashed = can buy this round,
//                     striped amber = planned (tap again to undo)
//   Upgrade Factory -> a toggle
//
// The original selects stay in the form as the fields that POST, hidden once
// this runs. Every control here only sets a select's value and fires its
// change event, so the page's own onTierChange() / recalc() do the real work
// (R&D options per tier, the loan block, the overspend check). With
// JavaScript off the selects and the per-tier quality list show instead.
(function () {
  var row = document.querySelector(".decision-fields");
  if (!row) return;
  var TIERS = { Entry: "t-entry", Mid: "t-mid", Premium: "t-premium" };
  var money = function (v) { return "$" + Math.round(v).toLocaleString("en-US"); };
  var money2 = function (v) { return "$" + (+v).toFixed(2); };

  function el(tag, cls, html) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html != null) e.innerHTML = html;
    return e;
  }
  function hide(node) {
    if (!node) return;
    node.classList.add("enhanced-hidden");
    node.setAttribute("aria-hidden", "true");
    if ("tabIndex" in node) node.tabIndex = -1;
  }
  function fire(select) { select.dispatchEvent(new Event("change", { bubbles: true })); }
  function levelOf(o) { return o && o.dataset.level ? +o.dataset.level : 0; }

  // ten windows; options = {level: <option>} that can be bought, planned = level or 0
  function windows(box, have, options, planned, label) {
    box.innerHTML = "";
    for (var n = 1; n <= 10; n++) {
      var w;
      if (n <= have) w = el("span", "win have", String(n));
      else if (options[n]) {
        w = el("button", "win can" + (n <= planned ? " plan" : ""), String(n));
        w.type = "button";
        w.dataset.n = n;
        w.setAttribute("aria-label", "Reach " + label + " " + n + " for " + money(+options[n].value));
        w.setAttribute("aria-pressed", n === planned ? "true" : "false");
      } else w = el("span", "win", String(n));
      box.appendChild(w);
    }
  }
  function optionsOf(select) {
    var out = {};
    if (select && !select.disabled) Array.prototype.forEach.call(select.options, function (o) { if (o.dataset.level) out[+o.dataset.level] = o; });
    return out;
  }
  // tap a window: plan up to it; tap the planned top again: back to none
  function choose(select, n) {
    var planned = levelOf(select.options[select.selectedIndex]);
    if (planned === n) select.value = "0";
    else Array.prototype.forEach.call(select.options, function (o) { if (+o.dataset.level === n) select.value = o.value; });
    fire(select);
  }

  // ---- Tier & Quality cards ----------------------------------------------
  var track = document.getElementById("track");
  var rdSelect = document.getElementById("rd_spend");
  var tierField = row.querySelector('[data-field="tier"]');
  var rdField = row.querySelector('[data-field="rd"]');
  var drawTiers = function () {};
  if (track && track.tagName === "SELECT" && tierField && typeof RD_BY_TIER !== "undefined") {
    var deck = el("div", "tier-deck");
    var rule = el("p", "tier-rule", "<b>Each tier is its own product line.</b> You produce one per round, and each keeps its own quality.");
    var cards = {};
    Array.prototype.forEach.call(track.options, function (o) {
      var t = o.value;
      var card = el("div", "tier-card " + (TIERS[t] || ""));
      var head = el("button", "tier-card-head");
      head.type = "button";
      var icon = (typeof TIER_ICON_URLS !== "undefined" && TIER_ICON_URLS[t]) || "";
      var cost = (typeof TRACK_UNIT_COSTS !== "undefined") ? TRACK_UNIT_COSTS[t] : null;
      var parts = (typeof TIER_DESCRIPTIONS !== "undefined" && TIER_DESCRIPTIONS[t]) || "";
      head.innerHTML = (icon ? '<img src="' + icon + '" alt="">' : "")
        + '<span class="tier-card-name"><b>' + t + "</b>"
        + (parts ? '<span class="tier-card-parts">' + parts + "</span>" : "")
        + (cost != null ? '<span class="tier-card-cost">' + money2(cost) + " per unit to make</span>" : "") + "</span>"
        + '<span class="tier-card-tag"></span>';
      head.addEventListener("click", function () {
        if (track.value === t) return;
        track.value = t;
        fire(track);   // onTierChange(): rebuilds the R&D options, then recalc()
      });
      var body = el("div", "tier-card-body");
      card.appendChild(head);
      card.appendChild(body);
      deck.appendChild(card);
      cards[t] = { card: card, head: head, body: body };
    });
    tierField.insertBefore(rule, track);
    track.insertAdjacentElement("afterend", deck);
    hide(track);
    hide(tierField.querySelector(".tier-quality-fallback"));
    // R&D now lives inside the producing tier's card
    if (rdField) { rdField.classList.add("is-merged"); hide(rdSelect); }

    drawTiers = function () {
      var cols = [];
      Array.prototype.forEach.call(track.options, function (o) {
        var t = o.value, c = cards[t], on = t === track.value, info = RD_BY_TIER[t] || { level: 1, presets: [] };
        cols.push(on ? "2.3fr" : "1fr");
        c.card.classList.toggle("is-on", on);
        c.head.setAttribute("aria-pressed", on ? "true" : "false");
        c.head.querySelector(".tier-card-tag").textContent = on ? "Producing" : "Produce this tier";
        c.body.innerHTML = "";
        if (on) {
          var maxed = info.presets.length === 0;
          c.body.appendChild(el("div", "tier-card-ql", "Quality &middot; R&amp;D builds " + t + " only"));
          var box = el("div", "ladder-windows");
          var opts = maxed ? {} : optionsOf(rdSelect);
          var planned = maxed ? 0 : levelOf(rdSelect.options[rdSelect.selectedIndex]);
          windows(box, info.level, opts, planned, t + " Quality");
          box.addEventListener("click", function (e) {
            var w = e.target.closest(".win.can");
            if (w) { choose(rdSelect, +w.dataset.n); drawTiers(); }
          });
          c.body.appendChild(box);
          var note = el("p", "ladder-note");
          if (maxed) note.textContent = t + " is at Quality 10, the maximum. More R&D here has no effect.";
          else if (planned) note.innerHTML = "Reach " + t + " Quality " + planned + " this round for <b>" + money(+rdSelect.value) + "</b>";
          else note.textContent = t + " is at Quality " + info.level + ". Tap a dashed window to buy R&D.";
          c.body.appendChild(note);
        } else {
          c.body.appendChild(el("div", "tier-card-ql", "Quality " + info.level));
          var mini = el("div", "tier-card-mini");
          for (var n = 1; n <= 10; n++) mini.appendChild(el("i", n <= info.level ? "on" : ""));
          c.body.appendChild(mini);
          c.body.appendChild(el("p", "tier-card-keeps", "Kept while you produce another tier"));
        }
      });
      deck.style.setProperty("--tier-cols", cols.join(" "));
    };
    // onTierChange() runs first (it is the select's own onchange attribute)
    track.addEventListener("change", function () { drawTiers(); });
  }

  // ---- Advertising ---------------------------------------------------------
  var adField = row.querySelector('[data-field="ad"]');
  if (adField) {
    var adSelect = document.getElementById("ad_spend");
    var isSelect = adSelect && adSelect.tagName === "SELECT";
    if (isSelect) hide(adSelect);
    adField.querySelectorAll('input[type="text"][disabled]').forEach(hide);
    var levels = isSelect ? Array.prototype.filter.call(adSelect.options, function (o) { return o.dataset.level; }).map(levelOf) : [];
    var have = levels.length ? Math.min.apply(null, levels) - 1 : 10;
    var adBox = el("div", "ladder-windows");
    var adNote = el("p", "ladder-note");
    adField.appendChild(adBox);
    adField.appendChild(adNote);
    var drawAd = function () {
      var planned = isSelect ? levelOf(adSelect.options[adSelect.selectedIndex]) : 0;
      windows(adBox, have, isSelect ? optionsOf(adSelect) : {}, planned, "Ad Level");
      if (have >= 10) adNote.textContent = "Ad Level 10 is the maximum. More advertising has no effect.";
      else if (planned) adNote.innerHTML = "Reach Ad Level " + planned + " this round for <b>" + money(+adSelect.value) + "</b>";
      else adNote.textContent = "At Ad Level " + have + ". Tap a dashed window to plan more.";
    };
    adBox.addEventListener("click", function (e) {
      var w = e.target.closest(".win.can");
      if (w && isSelect) { choose(adSelect, +w.dataset.n); drawAd(); }
    });
    drawAd();
  }

  // ---- Upgrade Factory: toggle -------------------------------------------
  var plantField = row.querySelector('[data-field="plant"]');
  if (plantField) {
    var plant = document.getElementById("plant_investment");
    plantField.querySelectorAll('input[type="text"][disabled]').forEach(hide);
    if (plant && plant.tagName === "SELECT") {
      var up = plant.options[1];
      var t = el("label", "factory-toggle" + (plant.disabled ? " is-disabled" : ""));
      var cb = el("input");
      cb.type = "checkbox";
      cb.className = "sr-only";
      cb.disabled = plant.disabled;
      cb.checked = plant.value !== "0";
      t.appendChild(cb);
      t.appendChild(el("span", "factory-switch"));
      t.appendChild(el("span", "factory-text",
        "<b>Build a Level " + up.dataset.level + " factory</b><span>+" + (+up.dataset.gain).toLocaleString("en-US")
        + " capacity, one time " + money(+up.value) + "</span>"));
      cb.addEventListener("change", function () {
        plant.value = cb.checked ? up.value : "0";
        fire(plant);
      });
      plant.insertAdjacentElement("afterend", t);
      hide(plant);
    }
  }

  row.classList.add("is-enhanced");
  drawTiers();
})();
