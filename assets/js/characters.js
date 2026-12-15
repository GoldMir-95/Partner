/* ANANTA Hub — 캐릭터 카드 필터 (의존성 없음, 카드는 서버에서 렌더링됨) */
(function () {
  "use strict";

  var cards = Array.prototype.slice.call(document.querySelectorAll("[data-char-card]"));
  if (!cards.length) return;

  var buttons = Array.prototype.slice.call(document.querySelectorAll("[data-status-filter]"));
  var input = document.querySelector("[data-char-search]");
  var countEl = document.querySelector("[data-char-count]");
  var emptyEl = document.querySelector("[data-char-empty]");
  var template = countEl ? countEl.getAttribute("data-template") || "{n}" : "{n}";

  var state = { status: "all", query: "" };

  function apply() {
    var visible = 0;
    cards.forEach(function (card) {
      var statusOk = state.status === "all" || card.getAttribute("data-status") === state.status;
      var q = state.query;
      var textOk = !q || (card.getAttribute("data-search") || "").indexOf(q) !== -1;
      var show = statusOk && textOk;
      card.hidden = !show;
      if (show) visible += 1;
    });
    if (countEl) countEl.textContent = template.replace("{n}", String(visible));
    if (emptyEl) emptyEl.hidden = visible !== 0;
  }

  buttons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      state.status = btn.getAttribute("data-status-filter");
      buttons.forEach(function (b) {
        b.setAttribute("aria-pressed", b === btn ? "true" : "false");
      });
      apply();
    });
  });

  if (input) {
    input.addEventListener("input", function () {
      state.query = input.value.trim().toLowerCase();
      apply();
    });
  }

  apply();
})();
