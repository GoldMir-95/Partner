/* NEXA — 허브 개인화 (의존성 없음)
   1) 게임 카드의 ★로 '내 즐겨찾기'를 localStorage 에 쌓고 게임 목록 위에 보여 줍니다.
   2) site/extra/ 허브가 chrome.js 로 남긴 '최근 방문'을 같은 자리에 이어 붙입니다.
   3) 오른쪽 퀵 패널의 '나머지 N개 더 보기'를 폅니다.
   저장 키: nexa:favs:v1, nexa:visited:v1 (모두 이 브라우저에만 남습니다) */
(function () {
  "use strict";

  var FAV_KEY = "nexa:favs:v1";
  var VISIT_KEY = "nexa:visited:v1";
  var MAX_FAVS = 12;
  var MAX_RECENT = 6;

  function read(key) {
    try {
      var raw = window.localStorage.getItem(key);
      var list = raw ? JSON.parse(raw) : [];
      return Array.isArray(list) ? list : [];
    } catch (error) {
      return [];
    }
  }

  function write(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch (error) {}
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  /* ---- 페이지에 있는 게임 카드에서 이름·색·이미지를 읽어 옵니다 ---- */
  function cardIndex() {
    var map = {};
    Array.prototype.forEach.call(document.querySelectorAll("[data-slug]"), function (card) {
      var slug = card.getAttribute("data-slug");
      if (!slug || map[slug]) return;
      var link = card.querySelector("a.game-card-main");
      var nameEl = card.querySelector(".game-card-name");
      var img = card.querySelector(".game-card-cover img");
      map[slug] = {
        slug: slug,
        name: nameEl ? (nameEl.childNodes[0] && nameEl.childNodes[0].textContent || nameEl.textContent).trim() : slug,
        url: link ? link.getAttribute("href") : "",
        color: (card.style.getPropertyValue("--card-accent") || "").trim(),
        img: img ? img.getAttribute("src") : ""
      };
    });
    return map;
  }

  var cards = cardIndex();

  /* ---- 즐겨찾기 ---- */
  function favorites() {
    return read(FAV_KEY).filter(function (item) { return item && item.slug; });
  }

  function isFav(slug) {
    return favorites().some(function (item) { return item.slug === slug; });
  }

  function syncButtons() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-fav-toggle]"), function (button) {
      var slug = button.getAttribute("data-fav-toggle");
      var on = isFav(slug);
      var label = on ? (button.getAttribute("data-fav-label-on") || button.getAttribute("data-fav-label"))
                     : button.getAttribute("data-fav-label");
      button.setAttribute("aria-pressed", on ? "true" : "false");
      button.classList.toggle("is-on", on);
      if (label) {
        button.setAttribute("aria-label", label);
        button.setAttribute("title", label);
      }
    });
  }

  function toggle(slug) {
    var list = favorites();
    var exists = list.some(function (item) { return item.slug === slug; });
    var button = document.querySelector('[data-fav-toggle="' + slug + '"]');
    if (exists) {
      list = list.filter(function (item) { return item.slug !== slug; });
    } else {
      var card = cards[slug] || {};
      list.push({
        slug: slug,
        name: button ? button.getAttribute("data-fav-name") : card.name,
        url: button ? button.getAttribute("data-fav-url") : card.url,
        color: button ? button.getAttribute("data-fav-color") : card.color,
        img: button ? button.getAttribute("data-fav-img") : card.img
      });
      list = list.slice(-MAX_FAVS);
    }
    write(FAV_KEY, list);
    syncButtons();
    renderFavorites();
    popStar(button);
  }

  /* ★을 누를 때 한 번 톡 튀는 애니메이션 (style.css 의 nx-fav-pop) */
  function popStar(button) {
    if (!button || !button.classList) return;
    button.classList.remove("is-pop");
    button.classList.add("is-pop");
    if (typeof setTimeout !== "function") return;
    setTimeout(function () {
      try { button.classList.remove("is-pop"); } catch (error) {}
    }, 520);
  }

  function chip(item, removeAttr) {
    var li = el("li", "personal-item");
    var link = el("a", "personal-link");
    link.href = item.url || "#";
    var dot = el("span", "personal-dot");
    dot.style.background = item.color || "var(--accent)";
    link.appendChild(dot);
    link.appendChild(el("span", "personal-name", item.name || item.slug));
    li.appendChild(link);
    if (removeAttr) {
      var remove = el("button", "personal-remove", "×");
      remove.type = "button";
      remove.setAttribute(removeAttr, item.slug);
      remove.setAttribute("aria-label", (item.name || item.slug) + " ✕");
      li.appendChild(remove);
    }
    return li;
  }

  function renderFavorites() {
    var list = document.querySelector("[data-fav-list]");
    var empty = document.querySelector("[data-fav-empty]");
    var count = document.querySelector("[data-fav-count]");
    var clearBtn = document.querySelector("[data-fav-clear]");
    if (!list) return;
    var items = favorites();
    list.innerHTML = "";
    items.forEach(function (item) { list.appendChild(chip(item, "data-fav-remove")); });
    if (empty) empty.hidden = items.length > 0;
    if (count) {
      count.textContent = String(items.length);
      count.hidden = items.length === 0;
    }
    if (clearBtn) clearBtn.hidden = items.length === 0;
    list.hidden = items.length === 0;
  }

  /* ---- 최근 방문 (chrome.js 가 남긴 기록) ---- */
  function renderRecent() {
    var block = document.querySelector("[data-recent-block]");
    var list = document.querySelector("[data-recent-list]");
    if (!block || !list) return;
    var items = read(VISIT_KEY).filter(function (item) {
      return item && item.slug && item.url;
    }).slice(0, MAX_RECENT);
    list.innerHTML = "";
    items.forEach(function (item) {
      var card = cards[item.slug] || {};
      list.appendChild(chip({
        slug: item.slug,
        name: card.name || item.title || item.slug,
        url: item.url,
        color: card.color || item.color || ""
      }, ""));
    });
    block.hidden = items.length === 0;
  }

  /* ---- 이벤트 ---- */
  document.addEventListener("click", function (event) {
    var node = event.target;
    while (node && node !== document.body && node.tagName !== "BUTTON") node = node.parentNode;
    if (!node || node.tagName !== "BUTTON") return;
    if (node.hasAttribute("data-fav-toggle")) {
      event.preventDefault();
      toggle(node.getAttribute("data-fav-toggle"));
      return;
    }
    if (node.hasAttribute("data-fav-remove")) {
      event.preventDefault();
      var slug = node.getAttribute("data-fav-remove");
      write(FAV_KEY, favorites().filter(function (item) { return item.slug !== slug; }));
      syncButtons();
      renderFavorites();
      return;
    }
    if (node.hasAttribute("data-fav-clear")) {
      write(FAV_KEY, []);
      syncButtons();
      renderFavorites();
      return;
    }
    if (node.hasAttribute("data-recent-clear")) {
      write(VISIT_KEY, []);
      renderRecent();
    }
  });

  /* ---- 퀵 패널 펼치기 ---- */
  var expand = document.querySelector("[data-quick-expand]");
  if (expand) {
    expand.addEventListener("click", function () {
      var open = expand.getAttribute("aria-expanded") !== "true";
      expand.setAttribute("aria-expanded", open ? "true" : "false");
      Array.prototype.forEach.call(document.querySelectorAll(".hub-quick-list li.is-extra"), function (li) {
        li.hidden = !open;
      });
      expand.innerHTML = (open ? expand.getAttribute("data-less") : expand.getAttribute("data-more")) +
        '<span aria-hidden="true">▾</span>';
    });
  }

  syncButtons();
  renderFavorites();
  renderRecent();
})();
