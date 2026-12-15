/* GMeta — 공통 스크립트 (의존성 없음)
   모바일 내비게이션 · 출시 카운트다운 · 통합 검색 오버레이 열기/닫기 */
(function () {
  "use strict";

  /* ---- 모바일 내비게이션 ---- */
  var toggle = document.querySelector("[data-nav-toggle]");
  var nav = document.getElementById("site-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  /* ---- 출시 카운트다운 ---- */
  var box = document.querySelector("[data-countdown]");
  var release = window.__RELEASE__;
  if (box && release && release.iso) {
    var target = new Date(release.iso).getTime();
    if (!isNaN(target)) {
      var cells = {
        days: box.querySelector("[data-unit='days']"),
        hours: box.querySelector("[data-unit='hours']"),
        minutes: box.querySelector("[data-unit='minutes']"),
        seconds: box.querySelector("[data-unit='seconds']")
      };
      var pad = function (n) { return n < 10 ? "0" + n : String(n); };
      var timer = null;
      var tick = function () {
        var diff = target - Date.now();
        if (diff <= 0) {
          box.classList.add("is-live");
          Object.keys(cells).forEach(function (key) {
            if (cells[key]) cells[key].textContent = "00";
          });
          var label = box.querySelector(".countdown-label");
          if (label && release.liveLabel) label.textContent = release.liveLabel;
          if (timer) clearInterval(timer);
          return;
        }
        var s = Math.floor(diff / 1000);
        if (cells.days) cells.days.textContent = String(Math.floor(s / 86400));
        if (cells.hours) cells.hours.textContent = pad(Math.floor((s % 86400) / 3600));
        if (cells.minutes) cells.minutes.textContent = pad(Math.floor((s % 3600) / 60));
        if (cells.seconds) cells.seconds.textContent = pad(s % 60);
      };
      tick();
      timer = setInterval(tick, 1000);
    }
  }

  /* ---- 통합 검색 오버레이 ---- */
  var overlay = document.querySelector("[data-search-overlay]");
  var lastFocus = null;

  function openSearch() {
    if (!overlay) return;
    lastFocus = document.activeElement;
    overlay.hidden = false;
    document.body.classList.add("is-search-open");
    var input = overlay.querySelector("[data-search-input]");
    if (input) {
      input.focus();
      input.dispatchEvent(new Event("focus"));
    }
  }

  function closeSearch() {
    if (!overlay || overlay.hidden) return;
    overlay.hidden = true;
    document.body.classList.remove("is-search-open");
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }

  Array.prototype.forEach.call(document.querySelectorAll("[data-search-open]"), function (button) {
    button.addEventListener("click", openSearch);
  });
  Array.prototype.forEach.call(document.querySelectorAll("[data-search-close]"), function (button) {
    button.addEventListener("click", closeSearch);
  });

  document.addEventListener("keydown", function (event) {
    var tag = (event.target && event.target.tagName) || "";
    var typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (event.target && event.target.isContentEditable);
    if (event.key === "/" && !typing) {
      event.preventDefault();
      openSearch();
      return;
    }
    if (event.key === "Escape") closeSearch();
  });

  window.__MIRUI__ = { openSearch: openSearch, closeSearch: closeSearch };
})();
