/* GMeta — 통합 검색 (의존성 없음)
   빌드가 만든 /assets/data/search.json 을 처음 입력할 때 한 번만 불러와,
   게임·페이지·캐릭터를 즉시 좁혀 보여줍니다.
   순수 필터 함수는 window.__MIRSEARCH__.filter 로 노출해 테스트합니다. */
(function () {
  "use strict";

  var INDEX_URL = (function () {
    var meta = document.querySelector('meta[name="search-index"]');
    return (meta && meta.getAttribute("content")) || "/assets/data/search.json";
  })();
  var MAX_RESULTS = 10;
  var cache = null;
  var pending = null;

  function normalize(value) {
    return String(value === null || value === undefined ? "" : value)
      .toLowerCase()
      .replace(/[\s\u00a0·,/|()[\]{}'"’]+/g, " ")
      .trim();
  }

  function scoreEntry(entry, tokens, query) {
    var title = normalize(entry.title);
    var keys = normalize(entry.keys);
    var sub = normalize(entry.sub);
    var total = 0;
    for (var i = 0; i < tokens.length; i += 1) {
      var token = tokens[i];
      var hit = 0;
      if (title === token) hit = 12;
      else if (title.indexOf(token) === 0) hit = 9;
      else if (title.indexOf(token) !== -1) hit = 7;
      else if (keys.indexOf(token) !== -1) hit = 4;
      else if (sub.indexOf(token) !== -1) hit = 2;
      if (!hit) return 0;
      total += hit;
    }
    if (query && title.indexOf(query) !== -1) total += 5;
    return total;
  }

  function filter(entries, query, lang) {
    var q = normalize(query);
    if (!q) return [];
    var tokens = q.split(" ").filter(Boolean);
    var hits = [];
    for (var i = 0; i < entries.length; i += 1) {
      var entry = entries[i];
      if (lang && entry.lang && entry.lang !== lang) continue;
      var score = scoreEntry(entry, tokens, q);
      if (score > 0) hits.push({ entry: entry, score: score, order: i });
    }
    hits.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      return a.order - b.order;
    });
    return hits.slice(0, MAX_RESULTS).map(function (hit) { return hit.entry; });
  }

  function defaults(entries, lang) {
    return entries.filter(function (entry) {
      return !lang || !entry.lang || entry.lang === lang;
    }).filter(function (entry) {
      return entry.kind === "game" || entry.kind === "hub";
    }).slice(0, 4);
  }

  window.__MIRSEARCH__ = { filter: filter, normalize: normalize, defaults: defaults };

  function load() {
    if (cache) return Promise.resolve(cache);
    if (pending) return pending;
    pending = fetch(INDEX_URL, { credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(function (payload) {
        cache = payload.entries || [];
        pending = null;
        return cache;
      })
      .catch(function (error) {
        pending = null;
        throw error;
      });
    return pending;
  }

  function escapeHtml(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function highlight(text, query) {
    var safe = escapeHtml(text);
    var q = normalize(query).split(" ")[0] || "";
    if (!q) return safe;
    var escaped = q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    var pattern = new RegExp("(" + escaped + ")", "i");
    return safe.replace(pattern, "<mark>$1</mark>");
  }

  function buildBox(root) {
    var input = root.querySelector("[data-search-input]");
    var panel = root.querySelector("[data-search-panel]");
    var list = root.querySelector("[data-search-results]");
    var status = root.querySelector("[data-search-status]");
    var empty = root.querySelector("[data-search-empty]");
    var clear = root.querySelector("[data-search-clear]");
    if (!input || !panel || !list) return null;

    var lang = document.documentElement.getAttribute("lang") || "en";
    var active = -1;
    var current = [];

    function setExpanded(expanded) {
      input.setAttribute("aria-expanded", expanded ? "true" : "false");
      panel.hidden = !expanded;
    }

    function setActive(index) {
      active = index;
      Array.prototype.forEach.call(list.children, function (item, i) {
        item.classList.toggle("is-active", i === index);
        item.setAttribute("aria-selected", i === index ? "true" : "false");
      });
    }

    function render(entries, query, isLoading) {
      current = entries;
      list.innerHTML = "";
      if (status) status.hidden = !isLoading;
      if (empty) empty.hidden = isLoading || entries.length > 0;
      entries.forEach(function (entry) {
        var li = document.createElement("li");
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", "false");
        li.innerHTML =
          '<a class="quick-result" href="' + escapeHtml(entry.url) + '">' +
          '<span class="quick-result-title">' + highlight(entry.title, query) + "</span>" +
          '<span class="quick-result-badge">' + escapeHtml(entry.badge || entry.kind) + "</span>" +
          '<span class="quick-result-sub">' + highlight(entry.sub || "", query) + "</span>" +
          "</a>";
        list.appendChild(li);
      });
      setActive(entries.length ? 0 : -1);
      setExpanded(true);
    }

    function update() {
      var query = input.value.trim();
      if (clear) clear.hidden = query.length === 0;
      if (!query) {
        load().then(function (entries) {
          if (input.value.trim()) return;
          render(defaults(entries, lang), "", false);
        }).catch(function () { setExpanded(false); });
        return;
      }
      if (cache) {
        render(filter(cache, query, lang), query, false);
        return;
      }
      if (status) status.hidden = false;
      if (empty) empty.hidden = true;
      list.innerHTML = "";
      setExpanded(true);
      load().then(function (entries) {
        if (input.value.trim() === query) render(filter(entries, query, lang), query, false);
      }).catch(function () {
        if (status) status.hidden = true;
        if (empty) empty.hidden = false;
      });
    }

    var debounce = null;
    input.addEventListener("input", function () {
      if (debounce) clearTimeout(debounce);
      debounce = setTimeout(update, 40);
    });
    input.addEventListener("focus", function () {
      if (!input.value.trim() && !cache) load().catch(function () {});
      update();
    });
    input.addEventListener("keydown", function (event) {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        if (current.length) setActive((active + 1) % current.length);
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        if (current.length) setActive((active - 1 + current.length) % current.length);
      } else if (event.key === "Enter") {
        if (current.length && active >= 0) {
          event.preventDefault();
          window.location.href = current[active].url;
        }
      } else if (event.key === "Escape") {
        input.value = "";
        if (clear) clear.hidden = true;
        setExpanded(false);
      }
    });
    if (clear) {
      clear.addEventListener("click", function () {
        input.value = "";
        clear.hidden = true;
        input.focus();
        setExpanded(false);
      });
    }
    document.addEventListener("click", function (event) {
      if (!root.contains(event.target)) setExpanded(false);
    });
    return { root: root, update: update };
  }

  Array.prototype.forEach.call(document.querySelectorAll("[data-search-box]"), buildBox);

  /* ?q= 로 들어오면 검색 결과를 바로 펼칩니다 (허브 검색 폼 제출·외부 링크용). */
  function runQueryFromUrl() {
    if (typeof location === "undefined" || !location.search) return;
    var query = "";
    try {
      query = new URLSearchParams(location.search).get("q") || "";
    } catch (error) {
      return;
    }
    if (!query) return;
    var inlineInput = document.querySelector(".quick-search--inline [data-search-input]");
    var input = inlineInput || document.querySelector(".quick-search--overlay [data-search-input]");
    if (!input) return;
    if (!inlineInput && window.__MIRUI__ && window.__MIRUI__.openSearch) window.__MIRUI__.openSearch();
    input.value = query;
    input.dispatchEvent(new Event("input"));
  }

  runQueryFromUrl();
})();
