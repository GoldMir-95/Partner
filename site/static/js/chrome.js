/* NEXA — 공통 크롬 스크립트 (의존성 없음)
   base.html 페이지와 site/extra/ 독립 허브가 함께 씁니다.
   1) 좁은 화면에서 게임 메뉴를 여닫고
   2) 상단 '전체 게임' 장르 드롭다운을 클릭·ESC·바깥 클릭으로 엽니다.
   3) 독립 허브에 들어오면 '최근 방문' 기록을 남깁니다(허브의 최근 방문 바가 읽습니다).
   4) 페이지 조회·검색·카드/도구 클릭·즐겨찾기를 이 브라우저에만 세어 둡니다.
      (P2 #17 — nexa:analytics:v1, 네트워크로 나가는 값은 없습니다.) */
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

/* ==========================================================================
   이용자 행동 분석 (P2 #17) — nexa:analytics:v1
   --------------------------------------------------------------------------
   · 세는 것: 페이지 조회 · 검색어(결과 0건 포함) · 게임 카드/도구 클릭 · 즐겨찾기 토글
   · 남기는 곳: 이 브라우저의 localStorage 한 곳뿐입니다. 서버로 보내는 코드는 없습니다.
   · 나중에 GA4/Plausible 을 붙일 때는 아래 한 줄이면 됩니다(값·이름은 이미 그대로 쓸 수 있게 맞춰 둠):
       window.NEXA_ANALYTICS.sink = function (name, params) { gtag('event', name, params); };
     sink 를 넣지 않아도 페이지에 gtag()/plausible() 이 있으면 그쪽으로도 보냅니다.
   · 직접 남길 때: window.NEXA_TRACK('custom_event', { key: 'value' })
   · 지우기/끄기: window.NEXA_ANALYTICS.clear() · window.NEXA_ANALYTICS.setEnabled(false)
   · Do Not Track / Global Privacy Control 이 켜져 있으면 자동 수집을 하지 않습니다.
   ========================================================================== */
(function nexaAnalytics() {
  "use strict";
  try {
    var KEY = "nexa:analytics:v1";
    var OPT_OUT_KEY = "nexa:analytics:optout";
    var MAX_EVENTS = 120;      /* 최근 원본 이벤트 보관 수 (전송 대기 큐로 그대로 쓸 수 있음) */
    var MAX_TERMS = 40;        /* 기억하는 검색어 종류 */
    var MAX_TARGETS = 60;      /* 기억하는 클릭 대상 종류 */
    var SESSION_GAP = 30 * 60 * 1000;
    var SEARCH_IDLE = 800;     /* 입력이 멈춘 뒤 이만큼 지나면 한 건으로 셉니다 */

    var storage = null;
    try { storage = window.localStorage; } catch (error) { storage = null; }
    if (!storage) return;

    function readRaw(key) {
      try { return storage.getItem(key); } catch (error) { return null; }
    }
    function writeRaw(key, value) {
      try { storage.setItem(key, value); return true; } catch (error) { return false; }
    }
    function removeRaw(key) {
      try { storage.removeItem(key); } catch (error) {}
    }
    function privacyOptOut() {
      try {
        var nav = window.navigator || {};
        return nav.doNotTrack === "1" || window.doNotTrack === "1" || nav.globalPrivacyControl === true;
      } catch (error) { return false; }
    }

    function blank() {
      return {
        v: 1,
        first: 0,
        last: 0,
        sessions: 0,
        session_start: 0,
        pageviews: { total: 0, paths: {}, langs: {} },
        searches: { total: 0, empty: 0, terms: {} },
        clicks: { total: 0, items: {} },
        favorites: { add: 0, remove: 0, items: {} },
        events: []
      };
    }

    function load() {
      var raw = readRaw(KEY);
      if (!raw) return blank();
      var data = null;
      try { data = JSON.parse(raw); } catch (error) { data = null; }
      if (!data || typeof data !== "object" || data.v !== 1) return blank();
      var base = blank();
      for (var key in base) {
        if (!(key in data)) data[key] = base[key];
      }
      if (!data.pageviews.paths) data.pageviews.paths = {};
      if (!data.pageviews.langs) data.pageviews.langs = {};
      if (!data.searches.terms) data.searches.terms = {};
      if (!data.clicks.items) data.clicks.items = {};
      if (!data.favorites.items) data.favorites.items = {};
      if (!Array.isArray(data.events)) data.events = [];
      return data;
    }

    var store = load();
    if (readRaw(OPT_OUT_KEY) === "1") store.enabled = false;

    function trim(map, limit) {
      /* 가장 오래 안 쓴 항목부터 버려 저장 크기를 묶어 둡니다. */
      var keys = Object.keys(map);
      if (keys.length <= limit) return map;
      keys.sort(function (a, b) { return (map[a].last || 0) - (map[b].last || 0); });
      for (var i = 0; i < keys.length - limit; i += 1) delete map[keys[i]];
      return map;
    }

    function save() {
      store.last = Date.now();
      trim(store.searches.terms, MAX_TERMS);
      trim(store.clicks.items, MAX_TARGETS);
      trim(store.favorites.items, MAX_TARGETS);
      if (store.events.length > MAX_EVENTS) store.events = store.events.slice(-MAX_EVENTS);
      writeRaw(KEY, JSON.stringify(store));
    }

    function clean(value, max) {
      return String(value === undefined || value === null ? "" : value)
        .replace(/\s+/g, " ")
        .trim()
        .slice(0, max || 80);
    }

    /* ---- GA4 / Plausible 로 넘길 준비 (기본은 아무 데도 보내지 않음) ---- */
    function forward(name, params) {
      var api = window.NEXA_ANALYTICS;
      try {
        if (api && typeof api.sink === "function") { api.sink(name, params); return; }
        if (typeof window.gtag === "function") { window.gtag("event", name, params); return; }
        if (typeof window.plausible === "function") { window.plausible(name, { props: params }); }
      } catch (error) {}
    }

    /* ---- 한 건 기록 ---- */
    function record(name, params) {
      if (!name) return;
      if (store.enabled === false) return;
      var now = Date.now();
      if (!store.first) store.first = now;
      if (!store.session_start || now - store.session_start > SESSION_GAP) {
        store.session_start = now;
        store.sessions = (store.sessions || 0) + 1;
      }
      params = params || {};
      var event = { e: name, t: now };
      for (var key in params) {
        if (Object.prototype.hasOwnProperty.call(params, key)) event[key] = params[key];
      }
      store.events.push(event);
      save();
      forward(name, params);
    }

    /* ---- 1) 페이지 조회 ---- */
    function currentPath() {
      try {
        /* 주소만 셉니다 — 검색 파라미터·해시에 담긴 값은 남기지 않습니다. */
        return clean(location.pathname || "/", 120) || "/";
      } catch (error) { return "/"; }
    }

    function bodyAttr(name) {
      try {
        if (document.body && document.body.getAttribute) {
          var value = document.body.getAttribute(name);
          if (value) return value;
        }
      } catch (error) {}
      return "";
    }

    function langOf() {
      try {
        return clean((document.documentElement && document.documentElement.getAttribute("lang")) ||
          bodyAttr("data-lang") || "en", 16);
      } catch (error) { return "en"; }
    }

    function referrerHost() {
      try {
        var ref = document.referrer || "";
        if (!ref) return "";
        var host = ref.replace(/^https?:\/\//, "").split("/")[0];
        return host && host !== location.host ? clean(host, 60) : "";
      } catch (error) { return ""; }
    }

    function trackPageView() {
      var path = currentPath();
      store.pageviews.total = (store.pageviews.total || 0) + 1;
      store.pageviews.paths[path] = (store.pageviews.paths[path] || 0) + 1;
      var lang = langOf();
      store.pageviews.langs[lang] = (store.pageviews.langs[lang] || 0) + 1;
      record("page_view", {
        path: path,
        lang: lang,
        page: clean(bodyAttr("data-page") || "hub", 40),
        game: clean(bodyAttr("data-game") || "", 40),
        ref: referrerHost()
      });
    }

    /* ---- 2) 검색 — 결과 0건도 같이 셉니다 ---- */
    var searchTimer = null;
    var lastTerm = "";

    function countResults() {
      try {
        var list = document.querySelector("[data-search-results]");
        if (!list || !list.children) return -1;
        var empty = document.querySelector("[data-search-empty]");
        if (empty && empty.hidden === false) return 0;
        return list.children.length;
      } catch (error) { return -1; }
    }

    function trackSearch(term) {
      var query = clean(term, 60).toLowerCase();
      if (!query || query === lastTerm) return;
      lastTerm = query;
      var results = countResults();
      var empty = results === 0;
      store.searches.total = (store.searches.total || 0) + 1;
      if (empty) store.searches.empty = (store.searches.empty || 0) + 1;
      var entry = store.searches.terms[query] || { n: 0, empty: 0, last: 0 };
      entry.n += 1;
      if (empty) entry.empty += 1;
      entry.last = Date.now();
      store.searches.terms[query] = entry;
      record(empty ? "search_no_result" : "search", { q: query, results: results, lang: langOf() });
    }

    /* ---- 3) 클릭 — 게임 카드·도구·검색 결과 ---- */
    function closest(node, selector, stop) {
      var guard = 0;
      while (node && node !== stop && guard < 40) {
        if (node.closest) {
          var found = node.closest(selector);
          if (found) return found;
        } else if (node.matches && node.matches(selector)) {
          return node;
        }
        node = node.parentNode;
        guard += 1;
      }
      return null;
    }

    function trackClick(target) {
      var label = clean(target.getAttribute("data-label") || target.textContent || "", 60);
      var href = clean(target.getAttribute("href") || "", 160);
      var key = href || label;
      if (!key) return;
      store.clicks.total = (store.clicks.total || 0) + 1;
      var entry = store.clicks.items[key] || { n: 0, last: 0, label: label, href: href };
      entry.n += 1;
      entry.last = Date.now();
      store.clicks.items[key] = entry;
      record("select_item", { item: key, label: label, href: href, lang: langOf() });
    }

    function trackFavorite(button) {
      var slug = clean(button.getAttribute("data-fav-toggle") || "", 40);
      if (!slug) return;
      var on = button.getAttribute("aria-pressed") === "true";
      var entry = store.favorites.items[slug] || { n: 0, last: 0 };
      entry.n += 1;
      entry.last = Date.now();
      entry.on = on;
      store.favorites.items[slug] = entry;
      store.favorites[on ? "add" : "remove"] = (store.favorites[on ? "add" : "remove"] || 0) + 1;
      record("favorite_toggle", { slug: slug, on: on });
    }

    /* ---- 공개 훅 ---- */
    window.NEXA_TRACK = function (name, params) {
      try { record(clean(name, 40), params && typeof params === "object" ? params : null); } catch (error) {}
    };

    window.NEXA_ANALYTICS = {
      key: KEY,
      version: 1,
      sink: null,
      read: function () { return load(); },
      summary: function () {
        var data = load();
        var topTerms = Object.keys(data.searches.terms)
          .map(function (term) { return { q: term, n: data.searches.terms[term].n, empty: data.searches.terms[term].empty }; })
          .sort(function (a, b) { return b.n - a.n; })
          .slice(0, 10);
        var topItems = Object.keys(data.clicks.items)
          .map(function (item) { return { item: item, n: data.clicks.items[item].n, label: data.clicks.items[item].label }; })
          .sort(function (a, b) { return b.n - a.n; })
          .slice(0, 10);
        return {
          pageviews: data.pageviews,
          searches: { total: data.searches.total, empty: data.searches.empty, top: topTerms },
          clicks: { total: data.clicks.total, top: topItems },
          favorites: data.favorites,
          sessions: data.sessions,
          first: data.first,
          last: data.last
        };
      },
      clear: function () {
        store = blank();
        removeRaw(KEY);
        return true;
      },
      setEnabled: function (enabled) {
        store.enabled = enabled !== false;
        if (store.enabled) removeRaw(OPT_OUT_KEY);
        else { writeRaw(OPT_OUT_KEY, "1"); removeRaw(KEY); store = blank(); store.enabled = false; }
        return store.enabled;
      },
      enabled: function () { return store.enabled !== false; }
    };

    if (store.enabled === false || privacyOptOut()) return;

    /* ---- 연결 ---- */
    function on(target, type, handler) {
      if (!target || typeof target.addEventListener !== "function") return;
      try { target.addEventListener(type, handler, type === "input" || type === "click" ? true : false); } catch (error) {}
    }

    trackPageView();

    on(document, "click", function (event) {
      try {
        var node = event.target;
        if (!node) return;
        var favButton = closest(node, "[data-fav-toggle]", document.body);
        if (favButton) {
          /* hub.js 가 aria-pressed 를 바꾼 뒤에 읽어야 켜짐/꺼짐이 맞습니다. */
          if (typeof setTimeout === "function") {
            setTimeout(function () { try { trackFavorite(favButton); } catch (error) {} }, 0);
          } else {
            trackFavorite(favButton);
          }
          return;
        }
        var result = closest(node, "a.quick-result", document.body);
        if (result) {
          var input = document.querySelector("[data-search-input]");
          record("search_select", {
            title: clean(result.querySelector ? (result.querySelector(".quick-result-title") || {}).textContent : "", 60),
            href: clean(result.getAttribute("href") || "", 160),
            q: clean(input && input.value, 60).toLowerCase(),
            lang: langOf()
          });
          return;
        }
        var card = closest(node, "[data-slug]", document.body);
        if (card && card.getAttribute) {
          var anchor = closest(node, "a", card.parentNode || document.body);
          record("select_game", {
            slug: clean(card.getAttribute("data-slug") || "", 40),
            href: clean(anchor && anchor.getAttribute ? anchor.getAttribute("href") || "" : "", 160),
            lang: langOf()
          });
          return;
        }
        var tool = closest(node, ".hub-quick-list a, .nx-tile a, .nx-card a", document.body);
        if (tool) { trackClick(tool); }
      } catch (error) {}
    });

    on(document, "input", function (event) {
      try {
        var node = event.target;
        if (!node || !node.hasAttribute || !node.hasAttribute("data-search-input")) return;
        var value = node.value || "";
        if (!clean(value)) { lastTerm = ""; return; }
        if (typeof setTimeout !== "function") return;
        if (searchTimer) clearTimeout(searchTimer);
        searchTimer = setTimeout(function () {
          try { trackSearch(node.value || value); } catch (error) {}
        }, SEARCH_IDLE);
      } catch (error) {}
    });

    /* 검색창에서 엔터로 바로 결과를 열 때도 한 건 남깁니다. */
    on(document, "keydown", function (event) {
      try {
        if (!event || event.key !== "Enter") return;
        var node = event.target;
        if (!node || !node.hasAttribute || !node.hasAttribute("data-search-input")) return;
        trackSearch(node.value || "");
      } catch (error) {}
    });
  } catch (error) {
    /* 분석은 조용히 포기합니다 — 페이지 동작에 영향을 주지 않습니다. */
  }
})();
