/* NEXA — 공통 크롬 스크립트 (의존성 없음)
   base.html 페이지와 site/extra/ 독립 허브가 함께 씁니다.
   1) 좁은 화면에서 게임 메뉴를 여닫고
   2) 상단 '전체 게임' 장르 드롭다운을 클릭·ESC·바깥 클릭으로 엽니다.
   3) 독립 허브에 들어오면 '최근 방문' 기록을 남깁니다(허브의 최근 방문 바가 읽습니다). */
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

  /* --- 최근 방문 기록 --- */
  /* base.html 페이지는 <body data-page> 를 갖습니다. 그것이 없는 페이지가 site/extra/ 독립 허브이므로,
     주소가 /<slug>/ 한 단계인지만 확인해 기록합니다(가이드·허브 홈은 기록하지 않습니다). */

(function recordVisit() {
  /* 독립 허브 방문 기록 */
    try {
      if (document.body && document.body.hasAttribute("data-page")) return;
      var canonical = document.querySelector('link[rel="canonical"]');
      if (!canonical) return;
      var path = (canonical.getAttribute("href") || "").replace(/^https?:\/\/[^/]+/, "");
      var match = path.match(/\/([a-z0-9][a-z0-9-]*)\/?$/);
      if (!match) return;
      var slug = match[1];
      if (slug === "ko" || slug === "en" || slug === "zh-hant") return;
      var titleEl = document.querySelector(".nx-brand-title");
      var title = titleEl ? (titleEl.textContent || "").trim() : slug;
      var key = "nexa:visited:v1";
      var list = [];
      try {
        var raw = window.localStorage.getItem(key);
        list = raw ? JSON.parse(raw) : [];
        if (!Array.isArray(list)) list = [];
      } catch (error) { list = []; }
      list = list.filter(function (item) { return item && item.slug && item.slug !== slug; });
      /* 허브 안 탭(#tab-...)까지 기억해 두면 '최근 방문'에서 보던 탭으로 바로 돌아갑니다. */
      var hash = /^#tab-[a-z0-9-]+$/.test(location.hash || "") ? location.hash : "";
      list.unshift({ slug: slug, title: title, url: path + hash, t: Date.now() });
      window.localStorage.setItem(key, JSON.stringify(list.slice(0, 8)));
    } catch (error) {}
  })();
