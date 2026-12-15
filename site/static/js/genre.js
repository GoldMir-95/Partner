/* NEXA — 홈 장르 필터 (의존성 없음)
   홈(/{lang}/)의 '전체 · 장르…' 탭을 누르면 같은 화면에서 게임 카드를 바로 걸러 줍니다.
   ?genre=battle 같은 주소로 들어와도 그 장르로 열립니다(상단 드롭다운의 '전체 보기' 링크). */
(function () {
  "use strict";

  var tabs = document.querySelectorAll("[data-genre-filter]");
  var cards = document.querySelectorAll("[data-genre-card]");
  if (!tabs.length || !cards.length) return;

  var blocks = document.querySelectorAll("[data-genre-group]");

  var select = function (genre) {
    var shown = 0;
    var i;
    for (i = 0; i < cards.length; i++) {
      var card = cards[i];
      var match = genre === "all" || card.getAttribute("data-genre") === genre;
      card.hidden = !match;
      if (match) shown++;
    }
    for (i = 0; i < tabs.length; i++) {
      var on = tabs[i].getAttribute("data-genre-filter") === genre;
      tabs[i].setAttribute("aria-selected", on ? "true" : "false");
    }
    for (i = 0; i < blocks.length; i++) {
      var block = blocks[i];
      var inside = block.querySelectorAll("[data-genre-card]");
      var left = 0;
      for (var j = 0; j < inside.length; j++) if (!inside[j].hidden) left++;
      block.hidden = left === 0;
    }
    return shown;
  };

  var apply = function (genre, remember) {
    select(genre);
    if (!remember) return;
    try {
      var url = new URL(window.location.href);
      if (genre === "all") url.searchParams.delete("genre");
      else url.searchParams.set("genre", genre);
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch (error) {
      /* 주소를 못 바꿔도 필터는 그대로 동작합니다. */
    }
  };

  var valid = function (genre) {
    for (var i = 0; i < tabs.length; i++) {
      if (tabs[i].getAttribute("data-genre-filter") === genre) return true;
    }
    return false;
  };

  for (var i = 0; i < tabs.length; i++) {
    (function (tab) {
      tab.addEventListener("click", function () {
        apply(tab.getAttribute("data-genre-filter") || "all", true);
      });
    })(tabs[i]);
  }

  var initial = "all";
  try {
    var asked = new URLSearchParams(window.location.search).get("genre");
    if (asked && valid(asked)) initial = asked;
  } catch (error) {
    /* URLSearchParams 가 없는 환경이면 전체로 시작합니다. */
  }
  apply(initial, false);
})();
