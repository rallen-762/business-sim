// The single-player setup's live "Your company" card (Robert, 2026-12-06).
// Pure convenience: the form posts the same fields with or without it, and the
// card is server-rendered with the first choices already showing.
(function () {
  "use strict";
  var form = document.getElementById("setup-form");
  if (!form) return;
  var name = document.getElementById("team_name");
  var count = document.getElementById("name-count");

  function tileSrc(radio) {
    var img = radio.parentNode.querySelector("img");
    return img ? img.getAttribute("src") : "";
  }
  function picked(group) {
    return form.querySelector('input[data-preview="' + group + '"]:checked');
  }
  function update() {
    var a = picked("avatar"), b = picked("badge"), p = picked("product"), o = picked("opponents");
    // the picker shows the flat team icon; the card shows that firm's Level 1 factory art
    if (a) document.getElementById("pv-factory").src = tileSrc(a).replace("/avatars/", "/factories/").replace(/\.png$/, "-L1.png");
    if (b) document.getElementById("pv-badge").src = tileSrc(b);
    if (p) document.getElementById("pv-product").src = tileSrc(p);
    var text = (name.value || "").trim() || "My Product";
    document.getElementById("pv-name").textContent = text;
    if (count && name.maxLength > 0) count.textContent = name.value.length + " / " + name.maxLength;
    if (o) {
      var n = +o.value, vs = document.getElementById("pv-vs");
      vs.innerHTML = "vs " + n + (n === 1 ? " bot" : " bots") + " &middot; " + vs.textContent.split("\u00b7")[1].trim();
    }
  }
  var another = document.getElementById("name-another");
  if (another && name.dataset.names) {
    var names = JSON.parse(name.dataset.names);
    another.addEventListener("click", function () {
      var next;
      do { next = names[Math.floor(Math.random() * names.length)]; } while (names.length > 1 && next === name.value);
      name.value = next;
      update();
    });
  }
  form.addEventListener("change", update);
  name.addEventListener("input", update);
  update();
})();
