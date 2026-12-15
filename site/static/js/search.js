/* NEXA — 통합 검색 (의존성 없음)
   빌드가 만든 /assets/data/search-<build>.json 을 처음 입력할 때 한 번만 불러와,
   게임·도구·통계·가이드·캐릭터를 즉시 좁혀 보여줍니다.

   지원하는 입력
     · 한글 / 영문 / 약칭        롤, lol, 증바람, 롤체, 포챔스, 실팰, 슬더스
     · 초성                      ㄹ, ㅇㅅ(원신), ㅁㅈ(명조), ㅍㅋㅁ(포켓몬)
     · 띄어쓰기 무시             실버팰리스 = 실버 팰리스
     · 간단한 오타 보정          포캣몬, 명조우 (한 글자까지)

   순수 필터 함수는 window.__MIRSEARCH__.filter / normalize 로 노출해 테스트합니다. */
(function () {
  "use strict";

  var INDEX_URL = (function () {
    var meta = document.querySelector('meta[name="search-index"]');
    return (meta && meta.getAttribute("content")) || "/assets/data/search.json";
  })();
  var MAX_RESULTS = 10;
  var RECENT_KEY = "nexa:recent-search:v1";
  var MAX_RECENT = 6;
  var cache = null;
  var pending = null;

  /* ---------------------------------------------------------------- 문자열 */
  var CHO = ["ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ", "ㅆ", "ㅇ",
             "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];
  var JAMO_ONLY = /^[\u3131-\u314e]+$/;   /* ㄱ~ㅎ (초성) */
  var SQUASH = /[\s\u00a0·,./|(){}'"’\-_·・:;+]+/g;

  function charInitial(ch) {
    var code = ch.charCodeAt(0);
    if (code >= 0xac00 && code <= 0xd7a3) {
      return CHO[Math.floor((code - 0xac00) / 588)];
    }
    return ch;
  }

  function initials(text) {
    var out = "";
    var value = String(text === null || text === undefined ? "" : text);
    for (var i = 0; i < value.length; i += 1) {
      var ch = value.charAt(i);
      if (/\s/.test(ch)) continue;
      out += charInitial(ch);
    }
    return out;
  }

  /* 화면 표시·토큰 비교용 — 구두점을 공백으로 바꾸고 공백을 하나로 줄입니다.
     NFKC 가 호환용 자모(ㄱ~ㅎ, U+3131~)를 조합용(U+1100~)으로 바꾸므로 초성만 되돌립니다. */
  function normalize(value) {
    return String(value === null || value === undefined ? "" : value)
      .toLowerCase()
      .normalize("NFKC")
      .replace(/[\u1100-\u1112]/g, function (ch) {
        return CHO[ch.charCodeAt(0) - 0x1100];
      })
      .replace(SQUASH, " ")
      .trim();
  }

  /* 부분 문자열 비교용 — 공백까지 지운 형태(띄어쓰기 무시). */
  function squish(value) {
    return normalize(value).replace(/ /g, "");
  }

  function levenshtein(a, b, limit) {
    if (a === b) return 0;
    if (Math.abs(a.length - b.length) > limit) return limit + 1;
    var prev = [];
    var cur = [];
    for (var j = 0; j <= b.length; j += 1) prev[j] = j;
    for (var i = 1; i <= a.length; i += 1) {
      cur[0] = i;
      var best = cur[0];
      for (var k = 1; k <= b.length; k += 1) {
        var cost = a.charAt(i - 1) === b.charAt(k - 1) ? 0 : 1;
        cur[k] = Math.min(prev[k] + 1, cur[k - 1] + 1, prev[k - 1] + cost);
        if (cur[k] < best) best = cur[k];
      }
      if (best > limit) return limit + 1;
      prev = cur;
      cur = [];
    }
    return prev[b.length];
  }

  function typoLimit(token) {
    if (token.length <= 2) return 0;
    if (token.length <= 5) return 1;
    return 2;
  }

  /* ---------------------------------------------------------------- 색인 준비 */
  function prepare(entry) {
    if (entry.__nx) return entry.__nx;
    var title = normalize(entry.title);
    var keys = normalize(entry.keys);
    var sub = normalize(entry.sub);
    var idx = {
      title: title,
      keys: keys,
      sub: sub,
      titleSquish: title.replace(/ /g, ""),
      keysSquish: (title + " " + keys).replace(/ /g, ""),
      subSquish: sub.replace(/ /g, ""),
      initials: initials(title),
      keysInitials: initials(title + " " + keys),
      words: (title + " " + keys + " " + sub).split(" ").filter(function (w) { return w.length > 1; })
    };
    entry.__nx = idx;
    return idx;
  }

  function kindBoost(kind) {
    if (kind === "game") return 6;
    if (kind === "tool") return 4;
    if (kind === "page") return 3;
    if (kind === "stats") return 3;
    return 1;
  }

  function fuzzyHit(idx, token) {
    var limit = typoLimit(token);
    if (!limit) return 0;
    for (var i = 0; i < idx.words.length; i += 1) {
      var word = idx.words[i];
      if (Math.abs(word.length - token.length) > limit) continue;
      if (levenshtein(word, token, limit) <= limit) return 2;
    }
    return 0;
  }

  function scoreEntry(entry, query) {
    var idx = prepare(entry);
    var q = normalize(query);
    var qs = q.replace(/ /g, "");
    if (!qs) return 0;

    /* 초성만 입력한 경우 — ㄹ, ㅇㅅ, ㅍㅋㅁ */
    if (JAMO_ONLY.test(qs)) {
      var hit = 0;
      if (idx.initials === qs) hit = 42;
      else if (idx.initials.indexOf(qs) === 0) hit = 34;
      else if (idx.initials.indexOf(qs) !== -1) hit = 22;
      else if (idx.keysInitials.indexOf(qs) !== -1) hit = 12;
      return hit ? hit + kindBoost(entry.kind) : 0;
    }

    var score = 0;
    if (idx.titleSquish === qs) score += 60;
    else if (idx.titleSquish.indexOf(qs) === 0) score += 44;
    else if (idx.titleSquish.indexOf(qs) !== -1) score += 34;
    if (idx.keysSquish.indexOf(qs) !== -1) score += 14;
    if (idx.subSquish.indexOf(qs) !== -1) score += 7;

    /* 여러 단어는 AND — 모든 단어가 어딘가에 걸려야 남깁니다. */
    var tokens = q.split(" ").filter(Boolean);
    var allTokens = true;
    for (var i = 0; i < tokens.length; i += 1) {
      var token = tokens[i];
      var tokenHit = 0;
      if (idx.titleSquish.indexOf(token) !== -1) tokenHit = 8;
      else if (idx.keysSquish.indexOf(token) !== -1) tokenHit = 5;
      else if (idx.subSquish.indexOf(token) !== -1) tokenHit = 3;
      else tokenHit = fuzzyHit(idx, token);       /* 오타 보정 */
      if (!tokenHit) {
        allTokens = false;
        break;
      }
      score += tokenHit;
    }
    if (!allTokens) return 0;
    if (!score) return 0;
    if (idx.titleSquish === qs) score += 12;
    return score + kindBoost(entry.kind);
  }

  function filter(entries, query, lang) {
    var q = normalize(query);
    if (!q) return [];
    var hits = [];
    for (var i = 0; i < entries.length; i += 1) {
      var entry = entries[i];
      if (lang && entry.lang && entry.lang !== lang) continue;
      var score = scoreEntry(entry, q);
      if (score > 0) hits.push({ entry: entry, score: score, order: i });
    }
    hits.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      return a.order - b.order;
    });
    /* '원신 계산기'처럼 두 단어가 한 항목에 같이 없으면, 앞 단어(게임 이름)만으로 다시 찾습니다. */
    if (!hits.length) {
      var tokens = q.split(" ").filter(Boolean);
      if (tokens.length > 1) return filter(entries, tokens[0], lang);
    }
    var top = hits.slice(0, MAX_RESULTS).map(function (hit) { return hit.entry; });
    return withRelated(top, hits, entries, lang);
  }

  /* 게임이 걸리면 같은 장르의 다른 게임을 '관련 게임'으로 두 개까지 덧붙입니다. */
  function withRelated(top, hits, entries, lang) {
    if (!top.length) return top;
    var genre = "";
    for (var i = 0; i < top.length; i += 1) {
      if (top[i].kind === "game" && top[i].genre) { genre = top[i].genre; break; }
    }
    if (!genre) return top;
    var have = {};
    top.forEach(function (entry) { have[entry.url] = true; });
    var added = 0;
    for (var j = 0; j < entries.length && added < 2; j += 1) {
      var entry = entries[j];
      if (entry.kind !== "game" || entry.genre !== genre) continue;
      if (have[entry.url]) continue;
      if (lang && entry.lang && entry.lang !== lang) continue;
      var copy = {};
      for (var key in entry) if (Object.prototype.hasOwnProperty.call(entry, key)) copy[key] = entry[key];
      delete copy.__nx;
      copy.related = true;
      copy.badge = entry.related_badge || copy.badge;
      top.push(copy);
      have[entry.url] = true;
      added += 1;
    }
    return top;
  }

  function defaults(entries, lang) {
    return entries.filter(function (entry) {
      return !lang || !entry.lang || entry.lang === lang;
    }).filter(function (entry) {
      return entry.kind === "game";
    }).slice(0, 5);
  }

  window.__MIRSEARCH__ = {
    filter: filter, normalize: normalize, squish: squish, initials: initials,
    defaults: defaults, score: scoreEntry
  };

  /* ---------------------------------------------------------------- 색인 로드 */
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

  /* ---------------------------------------------------------------- 최근 검색어 */
  function readRecent() {
    try {
      var raw = window.localStorage.getItem(RECENT_KEY);
      var list = raw ? JSON.parse(raw) : [];
      return Array.isArray(list) ? list.filter(function (x) { return typeof x === "string"; }) : [];
    } catch (error) {
      return [];
    }
  }

  function saveRecent(term) {
    var value = String(term || "").trim();
    if (value.length < 1) return;
    var list = readRecent().filter(function (x) { return x !== value; });
    list.unshift(value);
    try {
      window.localStorage.setItem(RECENT_KEY, JSON.stringify(list.slice(0, MAX_RECENT)));
    } catch (error) {}
  }

  function clearRecent() {
    try { window.localStorage.removeItem(RECENT_KEY); } catch (error) {}
  }

  /* ---------------------------------------------------------------- 그리기 */
  function escapeHtml(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function highlight(text, query) {
    var safe = escapeHtml(text);
    var q = squish(query);
    if (!q) return safe;
    var words = normalize(query).split(" ").filter(Boolean).sort(function (a, b) { return b.length - a.length; });
    for (var i = 0; i < words.length; i += 1) {
      var escaped = words[i].replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      safe = safe.replace(new RegExp("(" + escaped + ")", "i"), "<mark>$1</mark>");
    }
    return safe;
  }

  function thumbHtml(entry) {
    var color = entry.color || "#8b93a7";
    if (entry.img) {
      return '<span class="quick-result-thumb" style="--thumb-color:' + escapeHtml(color) + '">' +
        '<img src="' + escapeHtml(entry.img) + '" alt="" width="720" height="405" loading="lazy" decoding="async"></span>';
    }
    return '<span class="quick-result-thumb is-mark" style="--thumb-color:' + escapeHtml(color) + '">' +
      '<b>' + escapeHtml((entry.title || "?").trim().charAt(0)) + "</b></span>";
  }

  function resultHtml(entry, query) {
    var cat = entry.related ? "related" : (entry.cat || entry.kind || "game");
    var sub = entry.sub || "";
    if (entry.kind === "game" && entry.state) sub = sub ? sub + " · " + entry.state : entry.state;
    return '<a class="quick-result" href="' + escapeHtml(entry.url) + '">' +
      thumbHtml(entry) +
      '<span class="quick-result-main">' +
        '<span class="quick-result-title">' + highlight(entry.title, query) + "</span>" +
        '<span class="quick-result-sub">' + highlight(sub, query) + "</span>" +
      "</span>" +
      '<span class="quick-result-badge" data-cat="' + escapeHtml(cat) + '">' +
        escapeHtml(entry.badge || "") + "</span>" +
      "</a>";
  }

  function chipHtml(label, extra) {
    return '<button type="button" class="quick-chip"' + (extra || "") + ">" + escapeHtml(label) + "</button>";
  }

  function buildBox(root) {
    var input = root.querySelector("[data-search-input]");
    var panel = root.querySelector("[data-search-panel]");
    var list = root.querySelector("[data-search-results]");
    var chips = root.querySelector("[data-search-chips]");
    var status = root.querySelector("[data-search-status]");
    var empty = root.querySelector("[data-search-empty]");
    var clear = root.querySelector("[data-search-clear]");
    if (!input || !panel || !list) return null;

    var popular = (root.getAttribute("data-popular") || "").split("|").filter(Boolean);
    var labelRecent = root.getAttribute("data-label-recent") || "";
    var labelPopular = root.getAttribute("data-label-popular") || "";
    var labelClear = root.getAttribute("data-label-clear") || "";
    var labelTip = root.getAttribute("data-label-tip") || "";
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
        var link = item.querySelector ? item.querySelector("a") : null;
        if (link) link.classList.toggle("is-active", i === index);
        item.classList.toggle("is-active", i === index);
        item.setAttribute("aria-selected", i === index ? "true" : "false");
      });
    }

    function renderChips(show) {
      if (!chips) return;
      if (!show) {
        chips.hidden = true;
        chips.innerHTML = "";
        return;
      }
      var recent = readRecent();
      var html = "";
      if (recent.length) {
        html += '<div class="quick-chips-head"><span>' + escapeHtml(labelRecent) + "</span>" +
          '<button type="button" class="quick-chips-clear" data-search-clear-recent>' +
          escapeHtml(labelClear) + "</button></div>" +
          '<div class="quick-chips-row">' +
          recent.map(function (term) {
            return chipHtml(term, ' data-search-chip="' + escapeHtml(term) + '" data-recent="1"');
          }).join("") +
          "</div>";
      }
      if (popular.length) {
        html += '<div class="quick-chips-head"><span>' + escapeHtml(labelPopular) + "</span></div>" +
          '<div class="quick-chips-row">' +
          popular.map(function (term) {
            return chipHtml(term, ' data-search-chip="' + escapeHtml(term) + '"');
          }).join("") +
          "</div>";
      }
      if (labelTip) html += '<p class="quick-chips-tip">' + escapeHtml(labelTip) + "</p>";
      chips.innerHTML = html;
      chips.hidden = !html;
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
        li.innerHTML = resultHtml(entry, query);
        list.appendChild(li);
      });
      setActive(entries.length ? 0 : -1);
      setExpanded(true);
    }

    function runQuery(term) {
      var query = String(term || "").trim();
      if (!query) {
        load().then(function (entries) {
          if (input.value.trim()) return;
          renderChips(true);
          render(defaults(entries, lang), "", false);
        }).catch(function () { setExpanded(false); });
        return;
      }
      renderChips(false);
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
    function schedule() {
      if (debounce) clearTimeout(debounce);
      debounce = setTimeout(function () {
        var query = input.value.trim();
        if (clear) clear.hidden = query.length === 0;
        runQuery(query);
      }, 40);
    }

    input.addEventListener("input", schedule);
    input.addEventListener("focus", function () {
      if (!input.value.trim() && !cache) load().catch(function () {});
      runQuery(input.value.trim());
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
          saveRecent(input.value.trim());
          window.location.href = current[active].url;
        }
      } else if (event.key === "Escape") {
        input.value = "";
        if (clear) clear.hidden = true;
        setExpanded(false);
      }
    });
    /* 결과를 눌러 들어가면 그 검색어를 최근 검색어에 남깁니다. */
    list.addEventListener("click", function (event) {
      var node = event.target;
      while (node && node !== list && node.tagName !== "A") node = node.parentNode;
      if (!node || node.tagName !== "A") return;
      saveRecent(input.value.trim());
    });
    if (chips) {
      chips.addEventListener("click", function (event) {
        var node = event.target;
        while (node && node !== chips && node.tagName !== "BUTTON") node = node.parentNode;
        if (!node || node.tagName !== "BUTTON") return;
        if (node.hasAttribute("data-search-clear-recent")) {
          clearRecent();
          renderChips(true);
          return;
        }
        var term = node.getAttribute("data-search-chip") || node.textContent || "";
        if (!term) return;
        input.value = term;
        if (clear) clear.hidden = false;
        saveRecent(term);
        input.focus();
        runQuery(term);
      });
    }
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
    return { root: root, update: runQuery };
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
