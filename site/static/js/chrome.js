/* NEXA — 공통 크롬 스크립트 (의존성 없음)
   base.html 페이지와 site/extra/ 독립 허브가 함께 씁니다.
   좁은 화면에서 게임 스위처를 여닫는 일만 합니다. */
(function () {
  "use strict";
  var toggle = document.querySelector("[data-nx-nav-toggle]");
  var games = document.querySelector(".nx-games");
  if (!toggle || !games) return;
  toggle.addEventListener("click", function () {
    var open = games.classList.toggle("is-open");
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
  });
  document.addEventListener("click", function (event) {
    if (!games.classList.contains("is-open")) return;
    if (games.contains(event.target) || toggle.contains(event.target)) return;
    games.classList.remove("is-open");
    toggle.setAttribute("aria-expanded", "false");
  });
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    if (!games.classList.contains("is-open")) return;
    games.classList.remove("is-open");
    toggle.setAttribute("aria-expanded", "false");
    toggle.focus();
  });
})();
