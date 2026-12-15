/* NEXA — 게임 허브 도구 (의존성 없음)
   · 세그먼트 탭: [data-nx-tabs] 안의 [data-nx-tab] ↔ [data-nx-panel]
   · 체크리스트: [data-nx-check] 안의 체크박스 상태를 localStorage 에 저장
   저장 키는 게임/도구별로 따로 둡니다. 체크는 서버로 보내지 않습니다. */
(function () {
  "use strict";

  var STORE_PREFIX = "nexa:check:";

  function readStore(key) {
    try {
      var raw = window.localStorage.getItem(STORE_PREFIX + key);
      var parsed = raw ? JSON.parse(raw) : {};
      return parsed && typeof parsed === "object" ? parsed : {};
    } catch (e) {
      return {};
    }
  }

  function writeStore(key, value) {
    try {
      window.localStorage.setItem(STORE_PREFIX + key, JSON.stringify(value));
    } catch (e) {
      /* 저장이 막힌 브라우저에서는 이번 화면에서만 유지됩니다. */
    }
  }

  /* ------------------------------------------------------------ 세그먼트 탭 */
  function setupTabs(root) {
    var buttons = root.querySelectorAll("[data-nx-tab]");
    var panels = document.querySelectorAll("[data-nx-panel]");
    if (!buttons.length || !panels.length) return;

    function activate(id, scroll) {
      var found = false;
      Array.prototype.forEach.call(buttons, function (button) {
        var on = button.getAttribute("data-nx-tab") === id;
        button.setAttribute("aria-selected", on ? "true" : "false");
        button.setAttribute("tabindex", on ? "0" : "-1");
        if (on) found = true;
      });
      Array.prototype.forEach.call(panels, function (panel) {
        panel.hidden = panel.getAttribute("data-nx-panel") !== id;
      });
      if (!found) activate(buttons[0].getAttribute("data-nx-tab"), scroll);
    }

    Array.prototype.forEach.call(buttons, function (button) {
      button.addEventListener("click", function () {
        var id = button.getAttribute("data-nx-tab");
        activate(id, false);
        if (window.history && window.history.replaceState) {
          window.history.replaceState(null, "", "#" + id);
        }
      });
      button.addEventListener("keydown", function (event) {
        var step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
        if (!step) return;
        event.preventDefault();
        var list = Array.prototype.slice.call(buttons);
        var index = list.indexOf(button);
        var next = list[(index + step + list.length) % list.length];
        next.focus();
        next.click();
      });
    });

    var fromHash = (window.location.hash || "").replace(/^#/, "");
    var known = (fromHash && document.querySelector('[data-nx-tab="' + fromHash + '"]')) ? fromHash : null;
    activate(known || buttons[0].getAttribute("data-nx-tab"), false);

    window.addEventListener("hashchange", function () {
      var id = (window.location.hash || "").replace(/^#/, "");
      if (id && document.querySelector('[data-nx-tab="' + id + '"]')) activate(id, false);
    });
  }

  /* --------------------------------------------------------------- 체크리스트 */
  function setupChecklist(box) {
    var key = box.getAttribute("data-nx-check");
    if (!key) return;
    var inputs = box.querySelectorAll("input[data-check-id]");
    if (!inputs.length) return;
    var state = readStore(key);
    var meter = document.querySelector('[data-nx-meter="' + key + '"]');

    function refresh() {
      var done = 0;
      Array.prototype.forEach.call(inputs, function (input) {
        var id = input.getAttribute("data-check-id");
        var on = !!state[id];
        input.checked = on;
        if (on) done += 1;
        var label = input.closest(".nx-check");
        if (label) label.classList.toggle("is-done", on);
      });
      if (meter) {
        var total = inputs.length;
        var pct = total ? Math.round((done / total) * 100) : 0;
        var bar = meter.querySelector(".nx-meter-bar span");
        var count = meter.querySelector("b");
        if (bar) bar.style.width = pct + "%";
        if (count) count.textContent = done + "/" + total;
      }
    }

    Array.prototype.forEach.call(inputs, function (input) {
      input.addEventListener("change", function () {
        var id = input.getAttribute("data-check-id");
        if (input.checked) state[id] = true;
        else delete state[id];
        writeStore(key, state);
        refresh();
      });
    });

    var reset = document.querySelector('[data-nx-reset="' + key + '"]');
    if (reset) {
      reset.addEventListener("click", function () {
        state = {};
        writeStore(key, state);
        refresh();
      });
    }

    refresh();
  }

  function init() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-nx-tabs]"), setupTabs);
    Array.prototype.forEach.call(document.querySelectorAll("[data-nx-check]"), setupChecklist);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
