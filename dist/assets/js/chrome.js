/* NEXA — 공통 크롬 스크립트 (의존성 없음)
   base.html 페이지와 site/extra/ 독립 허브가 함께 씁니다.
   1) 좁은 화면에서 게임 메뉴를 여닫고
   2) 상단 '전체 게임' 장르 드롭다운을 클릭·ESC·바깥 클릭으로 엽니다. */
(function () {
  "use strict";

  /* --- 좁은 화면 메뉴 --- */
  var toggle = document.querySelector("[data-nx-nav-toggle]");
  var games = document.querySelector(".nx-games");
  if (toggle && games) {
    var setNav = function (open) {
      games.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    };
    toggle.addEventListener("click", function () {
      setNav(!games.classList.contains("is-open"));
    });
    document.addEventListener("click", function (event) {
      if (!games.classList.contains("is-open")) return;
      if (games.contains(event.target) || toggle.contains(event.target)) return;
      setNav(false);
    });
    document.addEventListener("keydown", function (event) {
      if (event.key !== "Escape") return;
      if (!games.classList.contains("is-open")) return;
      setNav(false);
      toggle.focus();
    });
  }

  /* --- '전체 게임' 드롭다운 --- */
  var mega = document.querySelector("[data-nx-mega]");
  if (!mega) return;
  var megaBtn = mega.querySelector("[data-nx-mega-btn]");
  var megaPanel = mega.querySelector("[data-nx-mega-panel]");
  if (!megaBtn || !megaPanel) return;

  var megaOpen = function () { return megaPanel.hidden === false; };
  var setMega = function (open) {
    megaPanel.hidden = !open;
    megaBtn.setAttribute("aria-expanded", open ? "true" : "false");
  };
  megaBtn.addEventListener("click", function () {
    setMega(megaPanel.hidden === true);
  });
  document.addEventListener("click", function (event) {
    if (!megaOpen()) return;
    if (mega.contains(event.target)) return;
    setMega(false);
  });
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || !megaOpen()) return;
    setMega(false);
    megaBtn.focus();
  });
  /* 드롭다운 안의 링크를 눌러 이동하면 메뉴를 닫아 둡니다. */
  megaPanel.addEventListener("click", function (event) {
    var node = event.target;
    while (node && node !== megaPanel && node.tagName !== "A") node = node.parentNode;
    if (node && node.tagName === "A") setMega(false);
  });
})();
