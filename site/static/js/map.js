/* ANANTA Hub — 지도 허브 (의존성 없음)
   마커/목록은 서버에서 렌더링되고, 여기서는 필터·진행률만 다룹니다.
   진행률은 이 브라우저의 localStorage에만 저장됩니다. */
(function () {
  "use strict";

  var cfg = window.__MAP__ || {};
  var STORE_KEY = cfg.storageKey || "ananta-hub:visited:v1";

  var pins = Array.prototype.slice.call(document.querySelectorAll("[data-marker-id]"));
  var items = Array.prototype.slice.call(document.querySelectorAll("[data-marker-item]"));
  var districtSelect = document.querySelector("[data-filter-district]");
  var layerButtons = Array.prototype.slice.call(document.querySelectorAll("[data-layer-filter]"));
  var emptyEl = document.querySelector("[data-map-empty]");
  var progressBar = document.querySelector("[data-progress-bar]");
  var progressText = document.querySelector("[data-progress-text]");
  var progressTemplate = progressText ? progressText.getAttribute("data-template") || "{done}/{total}" : "{done}/{total}";
  var resetBtn = document.querySelector("[data-progress-reset]");

  var state = { district: "all", layer: "all" };
  var visited = load();

  function load() {
    try {
      var raw = window.localStorage.getItem(STORE_KEY);
      var arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr : [];
    } catch (e) {
      return [];
    }
  }

  function save() {
    try {
      window.localStorage.setItem(STORE_KEY, JSON.stringify(visited));
    } catch (e) { /* 저장 불가(시크릿 모드 등)면 조용히 넘어갑니다 */ }
  }

  function isVisited(id) {
    return visited.indexOf(id) !== -1;
  }

  function toggleVisited(id, on) {
    var idx = visited.indexOf(id);
    if (on && idx === -1) visited.push(id);
    if (!on && idx !== -1) visited.splice(idx, 1);
    save();
  }

  function apply() {
    var visible = 0;
    items.forEach(function (node) {
      var okDistrict = state.district === "all" || node.getAttribute("data-district") === state.district;
      var okLayer = state.layer === "all" || node.getAttribute("data-layer") === state.layer;
      node.hidden = !(okDistrict && okLayer);
    });
    pins.forEach(function (pin) {
      var okDistrict = state.district === "all" || pin.getAttribute("data-district") === state.district;
      var okLayer = state.layer === "all" || pin.getAttribute("data-layer") === state.layer;
      // 같은 id를 가진 목록 항목이 보일 때만 핀을 보여줍니다.
      var shown = okDistrict && okLayer;
      pin.setAttribute("data-layer-hidden", shown ? "false" : "true");
      if (shown) visible += 1;
    });
    if (emptyEl) emptyEl.hidden = visible !== 0;
    refreshProgress();
  }

  function refreshProgress() {
    for (var i = 0; i < items.length; i++) {
      var id = items[i].getAttribute("data-marker-item");
      if (visited.indexOf(id) !== -1) {
        var cb = items[i].querySelector("input[type='checkbox']");
        if (cb) cb.checked = true;
      }
    }
    items.forEach(function (item) {
      var id = item.getAttribute("data-marker-item");
      item.classList.toggle("is-done", isVisited(id));
    });
    pins.forEach(function (pin) {
      pin.classList.toggle("is-done", isVisited(pin.getAttribute("data-marker-id")));
    });
    var total = items.length;
    var done = items.filter(function (item) { return isVisited(item.getAttribute("data-marker-item")); }).length;
    if (progressBar) progressBar.style.width = total ? ((done / total) * 100).toFixed(1) + "%" : "0%";
    if (progressText) progressText.textContent = progressTemplate.replace("{done}", String(done)).replace("{total}", String(total));
  }

  if (districtSelect) {
    districtSelect.addEventListener("change", function () {
      state.district = districtSelect.value;
      apply();
    });
  }

  layerButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.layer = btn.getAttribute("data-layer-filter");
      layerButtons.forEach(function (b) { b.setAttribute("aria-pressed", b === btn ? "true" : "false"); });
      apply();
    });
  });

  items.forEach(function (item) {
    var cb = item.querySelector("input[type='checkbox']");
    if (cb) {
      cb.addEventListener("change", function () {
        toggleVisited(item.getAttribute("data-marker-item"), cb.checked);
        refreshProgress();
      });
    }
    item.addEventListener("mouseenter", function () { highlight(item.getAttribute("data-marker-item"), true); });
    item.addEventListener("mouseleave", function () { highlight(item.getAttribute("data-marker-item"), false); });
  });

  pins.forEach(function (pin) {
    pin.addEventListener("click", function () {
      var id = pin.getAttribute("data-marker-id");
      var target = items.filter(function (i) { return i.getAttribute("data-marker-item") === id; })[0];
      if (target && !target.hidden) {
        target.scrollIntoView({ block: "nearest", behavior: "smooth" });
        target.style.borderColor = "rgba(255,46,99,.6)";
        setTimeout(function () { target.style.borderColor = ""; }, 1200);
      }
    });
  });

  function highlight(id, on) {
    pins.forEach(function (pin) {
      if (pin.getAttribute("data-marker-id") === id) pin.classList.toggle("is-active", on);
    });
  }

  if (resetBtn) {
    resetBtn.addEventListener("click", function () {
      visited = [];
      save();
      items.forEach(function (item) {
        var cb = item.querySelector("input[type='checkbox']");
        if (cb) cb.checked = false;
      });
      refreshProgress();
    });
  }

  apply();
})();
