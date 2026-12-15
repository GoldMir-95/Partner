"""계산기·필터·검색 스크립트를 실제로 실행해 보는 개발용 테스트 (배포물에는 영향 없음).

quickjs와 esprima는 이 저장소의 의존성이 아닙니다. 검증할 때만 설치해서 씁니다.
    pip install -r tests/requirements-dev.txt
    python3 tests/run_js_tests.py
"""
from __future__ import annotations

import json
import pathlib
import sys

try:
    import quickjs
except ImportError:  # pragma: no cover
    sys.exit("quickjs가 필요합니다: pip install quickjs")

ROOT = pathlib.Path(__file__).resolve().parent.parent
JS = ROOT / "site" / "static" / "js"
ANANTA = ROOT / "data" / "games" / "ananta"
WEAPONS = json.loads((ANANTA / "weapons_sample.json").read_text(encoding="utf-8"))

PRELUDE = r"""
var __registry = {};
var __handlers = {};
function __mkEl(id, value) {
  var el = {
    id: id, value: value === undefined ? "" : value, tagName: "div", textContent: "",
    className: "", hidden: false, style: {}, children: [], checked: false,
    addEventListener: function (type, fn) { (el._h = el._h || {})[type] = fn; },
    appendChild: function (c) { el.children.push(c); return c; },
    setAttribute: function (k, v) { el["attr_" + k] = v; },
    getAttribute: function (k) { return el["attr_" + k] === undefined ? null : el["attr_" + k]; },
    querySelector: function () { return __mkEl("q", ""); },
    scrollIntoView: function () {},
    focus: function () {},
    classList: {
      _c: {},
      add: function (c) { this._c[c] = true; },
      remove: function (c) { delete this._c[c]; },
      toggle: function (c, on) {
        if (on === undefined) { on = !this._c[c]; }
        if (on) { this._c[c] = true; } else { delete this._c[c]; }
        return !!this._c[c];
      },
      contains: function (c) { return !!this._c[c]; }
    }
  };
  Object.defineProperty(el, "innerHTML", {
    get: function () { return el._html || ""; },
    set: function (v) { el._html = v; el.children = []; }
  });
  __registry[id] = el;
  return el;
}
var document = {
  documentElement: { getAttribute: function () { return "ko"; } },
  getElementById: function (id) { return __registry[id] || null; },
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; },
  createElement: function (tag) { var e = __mkEl("_" + Math.random(), ""); e.tagName = tag; return e; },
  addEventListener: function () {}
};
var window = globalThis;
var Intl = {
  NumberFormat: function (locale, opts) {
    opts = opts || {};
    var max = opts.maximumFractionDigits === undefined ? 3 : opts.maximumFractionDigits;
    this.format = function (n) {
      if (n === null || n === undefined || !isFinite(n)) return "∞";
      var s = Number(n).toFixed(max);
      var parts = s.split(".");
      parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
      if (parts.length > 1) { parts[1] = parts[1].replace(/0+$/, ""); if (!parts[1]) parts.pop(); }
      return parts.join(".");
    };
  }
};
window.localStorage = {
  _d: {},
  getItem: function (k) { return this._d[k] === undefined ? null : this._d[k]; },
  setItem: function (k, v) { this._d[k] = String(v); }
};
"""


def run_calculator() -> int:
    payload = {
        "defenseConstant": 1000,
        "unit": "초",
        "activeId": "sample-ar-01",
        "weapons": [
            {"id": w["id"], "name": w["name"]["ko"], "base": w["base_damage"],
             "pellets": w["pellet_count"], "rpm": w["rpm"],
             "critRate": w["crit_rate"], "critMult": w["crit_multiplier"]}
            for w in WEAPONS["weapons"]
        ],
        "targets": [
            {"id": t["id"], "name": t["name"]["ko"], "hp": t["hp"],
             "defense": t["defense"], "resistance": t["resistance"]}
            for t in WEAPONS["targets"]
        ],
    }
    first = WEAPONS["weapons"][0]
    target = WEAPONS["targets"][0]

    setup = f"""
    {PRELUDE}
    window.__CALC__ = {json.dumps(payload, ensure_ascii=False)};
    var ids = {{
      "in-base": "{first['base_damage']}", "in-pellets": "{first['pellet_count']}",
      "in-rpm": "{first['rpm']}", "in-crit-rate": "{round(first['crit_rate']*100, 1)}",
      "in-crit-mult": "{first['crit_multiplier']}", "in-defense": "{target['defense']}",
      "in-k": "1000", "in-resistance": "{round(target['resistance']*100, 1)}",
      "in-hp": "{target['hp']}"
    }};
    for (var k in ids) {{ __mkEl(k, ids[k]); }}
    __mkEl("in-preset", "{first['id']}");
    __mkEl("in-target", "{target['id']}");
    __mkEl("btn-reset", "");
    ["out-effective","out-ttk","out-expected","out-noncrit","out-shots","out-mitigation","compare-body","chart"].forEach(function (id) {{ __mkEl(id, ""); }});
    """
    src = (JS / "calculator.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)

    get = ctx.eval
    effective = get('document.getElementById("out-effective").textContent')
    ttk = get('document.getElementById("out-ttk").textContent')
    mitigation = get('document.getElementById("out-mitigation").textContent')
    rows = get('document.getElementById("compare-body").children.length')
    chart_rows = get('document.getElementById("chart").children.length')

    base = first["base_damage"] * first["pellet_count"]
    crit = 1 + first["crit_rate"] * (first["crit_multiplier"] - 1)
    mitigation_v = target["defense"] / (target["defense"] + 1000)
    eff_dps = base * (first["rpm"] / 60) * crit * (1 - mitigation_v) * (1 - target["resistance"])
    expected_ttk = target["hp"] / eff_dps

    problems = []
    if f"{eff_dps:,.2f}" != effective:
        problems.append(f"유효 DPS 불일치: JS={effective} 기대={eff_dps:,.2f}")
    if not ttk.startswith(f"{expected_ttk:,.2f}"):
        problems.append(f"TTK 불일치: JS={ttk} 기대={expected_ttk:,.2f}")
    if mitigation != f"{mitigation_v*100:.1f}%":
        problems.append(f"감소율 불일치: JS={mitigation}")
    if rows != len(WEAPONS["weapons"]):
        problems.append(f"비교표 행 {rows} (기대 {len(WEAPONS['weapons'])})")
    if chart_rows != len(WEAPONS["weapons"]):
        problems.append(f"차트 행 {chart_rows} (기대 {len(WEAPONS['weapons'])})")

    ctx.eval('document.getElementById("in-base").value = "84"; document.getElementById("in-base")._h.input();')
    changed = get('document.getElementById("out-effective").textContent')
    if f"{eff_dps*2:,.2f}" != changed:
        problems.append(f"입력 변경 후 재계산 실패: {changed} (기대 {eff_dps*2:,.2f})")

    ctx.eval('document.getElementById("in-preset").value = "sample-dmr-01"; document.getElementById("in-preset")._h.change();')
    swapped = get('document.getElementById("in-base").value')
    if str(swapped) != str(WEAPONS["weapons"][2]["base_damage"]):
        problems.append(f"프리셋 교체 실패: in-base={swapped}")

    print(f"[js] calculator.js — 유효 DPS {effective} · TTK {ttk} · 감소율 {mitigation} · 표 {rows}행 · 차트 {chart_rows}행")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_characters_filter() -> int:
    cards = "".join(
        f'__mkEl("c{i}", ""); __registry["c{i}"].setAttribute("data-status", "{s}");'
        f'__registry["c{i}"].setAttribute("data-search", "{q}");'
        for i, (s, q) in enumerate([("official_playable", "captain 캡틴"), ("reported", "aileen 아이린"),
                                    ("npc", "victor 빅터")])
    )
    setup = f"""
    {PRELUDE}
    var cards = [];
    {cards}
    for (var i = 0; i < 3; i++) cards.push(__registry["c" + i]);
    document.querySelectorAll = function (sel) {{
      if (sel === "[data-char-card]") return cards;
      return [];
    }};
    document.querySelector = function (sel) {{
      if (sel === "[data-char-search]") return __registry["search"];
      if (sel === "[data-char-count]") return __registry["countEl"];
      if (sel === "[data-char-empty]") return __registry["emptyEl"];
      return null;
    }};
    __mkEl("search", "");
    var count = __mkEl("countEl", ""); count.setAttribute("data-template", "{{n}}명 표시");
    __registry["countEl"] = count;
    var empty = __mkEl("emptyEl", ""); empty.hidden = true;
    """
    src = (JS / "characters.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)

    visible = ctx.eval("cards.filter(function(c){return !c.hidden}).length")
    problems = []
    if visible != 3:
        problems.append(f"초기 표시 카드 {visible} (기대 3)")
    print(f"[js] characters.js — 초기 표시 {visible}장")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_map_filter() -> int:
    setup = f"""
    {PRELUDE}
    window.localStorage.setItem("gmeta:ananta:visited:v1", JSON.stringify(["m1"]));
    window.__MAP__ = {{"storageKey": "gmeta:ananta:visited:v1"}};
    function pin(id, district, layer) {{
      var p = __mkEl("pin_" + id, "");
      p.setAttribute("data-marker-id", id);
      p.setAttribute("data-district", district);
      p.setAttribute("data-layer", layer);
      return p;
    }}
    var pins = [pin("m1", "downtown", "ground"), pin("m2", "chongxiao", "sky")];
    function item(id, district, layer) {{
      var it = __mkEl("item_" + id, "");
      it.setAttribute("data-marker-item", id);
      it.setAttribute("data-district", district);
      it.setAttribute("data-layer", layer);
      it.box = __mkEl("box_" + id, "");
      it.querySelector = function () {{ return it.box; }};
      it.scrollIntoView = function () {{}};
      return it;
    }}
    var items = [item("m1", "downtown", "ground"), item("m2", "chongxiao", "sky")];
    var districtSel = __mkEl("districtSel", "all");
    var layerAll = __mkEl("layerAll", ""); layerAll.setAttribute("data-layer-filter", "all");
    var layerGround = __mkEl("layerGround", ""); layerGround.setAttribute("data-layer-filter", "ground");
    var layerButtons = [layerAll, layerGround];
    var emptyEl = __mkEl("emptyEl", ""); emptyEl.hidden = true;
    var progressBar = __mkEl("progressBar", "");
    var progressText = __mkEl("progressText", ""); progressText.setAttribute("data-template", "{{done}} / {{total}} 완료");
    var resetBtn = __mkEl("resetBtn", "");
    document.querySelectorAll = function (sel) {{
      if (sel === "[data-marker-id]") return pins;
      if (sel === "[data-marker-item]") return items;
      if (sel === "[data-layer-filter]") return layerButtons;
      return [];
    }};
    document.querySelector = function (sel) {{
      if (sel === "[data-filter-district]") return districtSel;
      if (sel === "[data-map-empty]") return emptyEl;
      if (sel === "[data-progress-bar]") return progressBar;
      if (sel === "[data-progress-text]") return progressText;
      if (sel === "[data-progress-reset]") return resetBtn;
      return null;
    }};
    """
    src = (JS / "map.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)

    problems = []
    progress = ctx.eval("progressText.textContent")
    if progress != "1 / 2 완료":
        problems.append(f"초기 진행률 {progress!r} (기대 '1 / 2 완료')")
    if not ctx.eval('pins[0].classList.contains("is-done")'):
        problems.append("저장된 진행률이 핀에 반영되지 않음")

    ctx.eval('districtSel.value = "chongxiao"; districtSel._h.change();')
    if not ctx.eval("items[0].hidden"):
        problems.append("구역 필터로 목록이 숨겨지지 않음")
    if ctx.eval('pins[0].getAttribute("data-layer-hidden")') != "true":
        problems.append("구역 필터로 핀이 숨겨지지 않음")

    ctx.eval("items[1].box.checked = true; items[1].box._h.change();")
    progress2 = ctx.eval("progressText.textContent")
    if progress2 != "2 / 2 완료":
        problems.append(f"체크 후 진행률 {progress2!r}")

    print(f"[js] map.js — 초기 '{progress}' · 필터·체크 후 '{progress2}'")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_search_filter() -> int:
    entries = [
        {"kind": "game", "lang": "ko", "title": "아난타", "sub": "2027-01-15 출시",
         "url": "/ko/ananta/", "badge": "운영 중", "cat": "game", "keys": "ananta 아난타 넷이즈 netease"},
        {"kind": "game", "lang": "en", "title": "ANANTA", "sub": "Launch 2027-01-15",
         "url": "/en/ananta/", "badge": "Active", "cat": "game", "keys": "ananta netease"},
        {"kind": "game", "lang": "ko", "title": "포켓몬 챔피언스", "sub": "18타입 상성",
         "url": "/pokemon/", "badge": "게임", "cat": "game", "keys": "포켓몬 포챔스 pokemon champions 상성 타입"},
        {"kind": "game", "lang": "ko", "title": "실버 팰리스", "sub": "추리 어드벤처",
         "url": "/silver-palace/", "badge": "게임", "cat": "game", "keys": "실팰 silver palace 실버팰리스"},
        {"kind": "character", "lang": "ko", "title": "캡틴", "sub": "주인공 · A.C.D. 특수 태스크포스 캡틴",
         "url": "/ko/ananta/characters/#char-captain", "badge": "캐릭터", "cat": "character", "keys": "captain 캡틴 A.C.D."},
        {"kind": "page", "lang": "ko", "title": "아난타 · 피해 계산기", "sub": "DPS와 TTK를 실시간 계산",
         "url": "/ko/ananta/tools/calculator/", "badge": "도구", "cat": "tool", "keys": "아난타 계산기 calculator dps"},
        {"kind": "page", "lang": "ko", "title": "아난타 · 지도 허브", "sub": "노바시티 구역 필터",
         "url": "/ko/ananta/map/", "badge": "도구", "cat": "tool", "keys": "아난타 지도 map 노바시티"},
    ]
    setup = f"""
    {PRELUDE}
    document.documentElement.getAttribute = function () {{ return "ko"; }};
    """
    src = (JS / "search.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)
    ctx.eval(f"var entries = {json.dumps(entries, ensure_ascii=False)};")

    problems = []
    def search(query, lang="ko"):
        raw = ctx.eval(f'JSON.stringify(__MIRSEARCH__.filter(entries, {json.dumps(query, ensure_ascii=False)}, "{lang}"))')
        return json.loads(raw)

    captain = search("캡")
    if not captain or captain[0]["title"] != "캡틴":
        problems.append(f"'캡' 검색 1위가 캡틴이 아님: {captain}")
    calc = search("계산기")
    if not calc or "/tools/calculator/" not in calc[0]["url"]:
        problems.append(f"'계산기' 검색 결과 오류: {calc}")
    english = search("ananta", "en")
    if not english or english[0]["lang"] != "en":
        problems.append(f"영어 검색이 en 항목으로 좁혀지지 않음: {english}")
    none = search("없는검색어")
    if none:
        problems.append(f"없는 검색어에 결과가 나옴: {none}")
    spaced = ctx.eval('__MIRSEARCH__.normalize("아난타 · 캐릭터")')
    if spaced != "아난타 캐릭터":
        problems.append(f"normalize 결과 {spaced!r}")
    # 띄어쓰기 두 토큰 AND 매칭
    both = search("아난타 지도")
    if not both or "/map/" not in both[0]["url"]:
        problems.append(f"두 토큰 AND 검색 오류: {both}")

    # 초성·띄어쓰기 무시·오타 보정
    chosung = search("ㅇㄴㅌ")
    if not chosung or chosung[0]["title"] != "아난타":
        problems.append(f"초성 'ㅇㄴㅌ' 결과 오류: {chosung}")
    no_space = search("실버팰리스")
    if not no_space or no_space[0]["title"] != "실버 팰리스":
        problems.append(f"띄어쓰기 무시 검색 오류: {no_space}")
    typo = search("포캣몬")
    if not typo or not typo[0]["url"].startswith("/pokemon/"):
        problems.append(f"오타 보정 검색 오류: {typo}")

    print(f"[js] search.js — '캡'→{captain[0]['title'] if captain else '없음'} · "
          f"'계산기'→{calc[0]['title'] if calc else '없음'} · 두 토큰→{both[0]['title'] if both else '없음'} · "
          f"'ㅇㄴㅌ'→{chosung[0]['title'] if chosung else '없음'} · '포캣몬'→{typo[0]['title'] if typo else '없음'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_search_index() -> int:
    """빌드된 실제 검색 인덱스로 약칭·초성·오타 입력을 확인합니다 (게임 14종 전부)."""
    indexes = sorted((ROOT / "dist" / "assets" / "data").glob("search-*.json"))
    if not indexes:
        print("[js] 실패: dist/assets/data/search-*.json 이 없습니다 — build.py 를 먼저 실행하세요.",
              file=sys.stderr)
        return 1
    entries = json.loads(indexes[-1].read_text(encoding="utf-8")).get("entries") or []
    src = (JS / "search.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(PRELUDE)
    ctx.eval('document.documentElement.getAttribute = function () { return "ko"; };')
    ctx.eval(src)
    ctx.eval(f"var entries = {json.dumps(entries, ensure_ascii=False)};")

    def search(query, lang="ko"):
        raw = ctx.eval(f'JSON.stringify(__MIRSEARCH__.filter(entries, {json.dumps(query, ensure_ascii=False)}, "{lang}"))')
        return json.loads(raw)

    # (검색어, 1위 결과 주소에 반드시 들어 있어야 하는 조각)
    cases = [
        ("롤", "/lol/"), ("LoL", "/lol/"), ("증바람", "/lol/"),
        ("포켓몬", "/pokemon/"), ("포챔스", "/pokemon/"),
        ("원신", "/genshin/"), ("실버 팰리스", "/silver-palace/"), ("실팰", "/silver-palace/"),
        ("무한대", "/ananta/"), ("롤체", "/tft/"), ("슬더스", "/sts2/"), ("붕스", "/starrail/"),
        ("메이플", "/maplestory/"), ("명조", "/wuwa/"), ("아크", "/arc-raiders/"), ("배그", "/dednet/"),
        ("ㄹ", "/lol/"), ("ㅇㅅ", "/genshin/"), ("ㅁㅈ", "/wuwa/"), ("ㅍㅋㅁ", "/pokemon/"),
        ("실버팰리스", "/silver-palace/"), ("포캣몬", "/pokemon/"),
    ]
    problems = []
    for query, fragment in cases:
        result = search(query)
        if not result:
            problems.append(f"'{query}' 결과 0건")
        elif fragment not in result[0]["url"]:
            problems.append(f"'{query}' 1위가 {result[0]['url']} (기대 {fragment})")
    # 여러 단어 + 하위 도구
    depth = search("포켓몬 상성")
    if not any("/pokemon/#tab-type" in item["url"] for item in depth):
        problems.append(f"'포켓몬 상성'에서 타입 상성 도구를 찾지 못함: {[i['url'] for i in depth]}")
    tiers = search("티어표")
    if not tiers:
        problems.append("'티어표' 결과 0건")
    # 영어 페이지에서도 독립 허브가 잡히는지
    en = search("league", "en")
    if not en or "/lol/" not in en[0]["url"]:
        problems.append(f"영문 'league' 검색 오류: {[i['url'] for i in en[:3]]}")
    # 카테고리 배지 값
    badges = {item.get("cat") for item in search("계산기")}
    if not badges & {"tool", "stats"}:
        problems.append(f"검색 결과 카테고리 값이 없음: {badges}")

    print(f"[js] search index — 항목 {len(entries)}건 · 검증 {len(cases)}개 검색어 · "
          f"'롤'→{search('롤')[0]['title'] if search('롤') else '없음'} · "
          f"'ㅍㅋㅁ'→{search('ㅍㅋㅁ')[0]['title'] if search('ㅍㅋㅁ') else '없음'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_genre_filter() -> int:
    """홈 장르 필터 — 탭을 누르면 카드와 묶음 제목이 같이 걸러지는지."""
    setup = f"""
    {PRELUDE}
    function card(genre) {{
      var el = __mkEl("card" + Math.random(), "");
      el.setAttribute("data-genre-card", "");
      el.setAttribute("data-genre", genre);
      el.hidden = false;
      return el;
    }}
    function tab(genre, selected) {{
      var el = __mkEl("tab" + Math.random(), "");
      el.setAttribute("data-genre-filter", genre);
      el.setAttribute("aria-selected", selected ? "true" : "false");
      return el;
    }}
    var battleCards = [card("battle"), card("battle")];
    var rpgCards = [card("rpg")];
    var allCards = battleCards.concat(rpgCards);
    var battleBlock = __mkEl("blockBattle", "");
    battleBlock.setAttribute("data-genre-group", "battle");
    battleBlock.querySelectorAll = function () {{ return battleCards; }};
    var rpgBlock = __mkEl("blockRpg", "");
    rpgBlock.setAttribute("data-genre-group", "rpg");
    rpgBlock.querySelectorAll = function () {{ return rpgCards; }};
    var blocks = [battleBlock, rpgBlock];
    var tabs = [tab("all", true), tab("battle", false)];
    document.querySelectorAll = function (sel) {{
      if (sel === "[data-genre-filter]") return tabs;
      if (sel === "[data-genre-card]") return allCards;
      if (sel === "[data-genre-group]") return blocks;
      return [];
    }};
    """
    src = (JS / "genre.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)

    problems = []
    start = ctx.eval("allCards.filter(function(c){return !c.hidden}).length")
    if start != 3:
        problems.append(f"초기 표시 카드 {start} (기대 3)")

    ctx.eval("tabs[1]._h.click()")
    battle_only = ctx.eval("allCards.filter(function(c){return !c.hidden}).length")
    if battle_only != 2:
        problems.append(f"'전략' 탭 후 표시 카드 {battle_only} (기대 2)")
    if not ctx.eval("rpgCards[0].hidden"):
        problems.append("다른 장르 카드가 숨겨지지 않음")
    if not ctx.eval("rpgBlock.hidden"):
        problems.append("빈 장르 묶음 제목이 숨겨지지 않음")
    if ctx.eval('tabs[1].getAttribute("aria-selected")') != "true":
        problems.append("선택한 탭의 aria-selected 가 true 가 아님")
    if ctx.eval('tabs[0].getAttribute("aria-selected")') != "false":
        problems.append("나머지 탭의 aria-selected 가 false 가 아님")

    ctx.eval("tabs[0]._h.click()")
    back = ctx.eval("allCards.filter(function(c){return !c.hidden}).length")
    if back != 3 or ctx.eval("rpgBlock.hidden"):
        problems.append(f"'전체' 탭 복귀 실패 (표시 {back}, rpg 묶음 숨김 {ctx.eval('rpgBlock.hidden')})")

    print(f"[js] genre.js — 초기 {start}장 · '전략' 탭 {battle_only}장 · '전체' 복귀 {back}장")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_hub_personal() -> int:
    """허브 개인화 — ★ 즐겨찾기 토글·목록·최근 방문 바 (P1 #08 #09)."""
    setup = f"""
    {PRELUDE}
    var __click = null;
    document.addEventListener = function (type, fn) {{ if (type === "click") __click = fn; }};
    document.body = __mkEl("body", "");
    document.body.hasAttribute = function () {{ return false; }};
    function makeCard(slug, name, url, color) {{
      var el = __mkEl("card_" + slug, "");
      el.hasAttribute = function (k) {{ return this["attr_" + k] !== undefined; }};
      el.setAttribute("data-slug", slug);
      el.style = {{ getPropertyValue: function () {{ return color; }} }};
      el.querySelector = function (sel) {{
        if (sel === "a.game-card-main") {{ var a = __mkEl("a_" + slug, ""); a.getAttribute = function (k) {{ return k === "href" ? url : null; }}; return a; }}
        if (sel === ".game-card-name") {{ var n = __mkEl("n_" + slug, ""); n.childNodes = [{{ textContent: name }}]; return n; }}
        return null;
      }};
      return el;
    }}
    function makeButton(slug, name, url, color) {{
      var b = __mkEl("btn_" + slug, "");
      b.tagName = "BUTTON";
      b.hasAttribute = function (k) {{ return this["attr_" + k] !== undefined; }};
      b.setAttribute("data-fav-toggle", slug);
      b.setAttribute("data-fav-name", name);
      b.setAttribute("data-fav-url", url);
      b.setAttribute("data-fav-color", color);
      b.setAttribute("data-fav-img", "");
      b.setAttribute("data-fav-label", "즐겨찾기에 추가");
      b.setAttribute("data-fav-label-on", "즐겨찾기에서 빼기");
      return b;
    }}
    var cards = [makeCard("lol", "리그 오브 레전드", "/lol/", "#c8aa6e"),
                 makeCard("tft", "전략적 팀 전투", "/tft/", "#eab308")];
    var buttons = [makeButton("lol", "리그 오브 레전드", "/lol/", "#c8aa6e"),
                   makeButton("tft", "전략적 팀 전투", "/tft/", "#eab308")];
    var favList = __mkEl("favList", "");
    var favEmpty = __mkEl("favEmpty", ""); favEmpty.hidden = false;
    var favCount = __mkEl("favCount", ""); favCount.hidden = true;
    var favClear = __mkEl("favClear", ""); favClear.hidden = true;
    var recentBlock = __mkEl("recentBlock", ""); recentBlock.hidden = true;
    var recentList = __mkEl("recentList", "");
    document.querySelectorAll = function (sel) {{
      if (sel === "[data-slug]") return cards;
      if (sel === "[data-fav-toggle]") return buttons;
      return [];
    }};
    document.querySelector = function (sel) {{
      if (sel === "[data-fav-list]") return favList;
      if (sel === "[data-fav-empty]") return favEmpty;
      if (sel === "[data-fav-count]") return favCount;
      if (sel === "[data-fav-clear]") return favClear;
      if (sel === "[data-recent-block]") return recentBlock;
      if (sel === "[data-recent-list]") return recentList;
      if (sel === "[data-fav-toggle=\\"lol\\"]") return buttons[0];
      return null;
    }};
    window.localStorage.setItem("nexa:visited:v1", JSON.stringify([
      {{ slug: "lol", title: "LoL", url: "/lol/", t: 1 }}, {{ slug: "tft", title: "TFT", url: "/tft/", t: 2 }}
    ]));
    """
    src = (JS / "hub.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)

    problems = []
    if not ctx.eval("recentBlock.hidden") is False:
        problems.append("최근 방문 바가 보이지 않음")
    if ctx.eval("recentList.children.length") != 2:
        problems.append(f"최근 방문 칩 {ctx.eval('recentList.children.length')}개 (기대 2)")
    if ctx.eval("favEmpty.hidden") is not False:
        problems.append("즐겨찾기가 비었을 때 안내가 보이지 않음")

    ctx.eval('__click({ target: buttons[0], preventDefault: function () {} });')
    stored = json.loads(ctx.eval('window.localStorage.getItem("nexa:favs:v1")'))
    if not stored or stored[0]["slug"] != "lol":
        problems.append(f"★ 클릭 후 저장된 즐겨찾기 오류: {stored}")
    if ctx.eval('buttons[0].getAttribute("aria-pressed")') != "true":
        problems.append("★ 클릭 후 aria-pressed 가 true 가 아님")
    if ctx.eval("favList.children.length") != 1 or ctx.eval("favEmpty.hidden") is not True:
        problems.append("즐겨찾기 목록/안내 상태 오류")

    ctx.eval('__click({ target: buttons[0], preventDefault: function () {} });')
    stored = json.loads(ctx.eval('window.localStorage.getItem("nexa:favs:v1")'))
    if stored:
        problems.append(f"★ 다시 클릭해도 즐겨찾기가 지워지지 않음: {stored}")

    print(f"[js] hub.js — 최근 방문 {ctx.eval('recentList.children.length')}건 · "
          f"즐겨찾기 토글 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_search_ui() -> int:
    """검색창 비어 있을 때 최근/인기 검색어 칩과 결과 목록이 실제로 그려지는지 (P1 #10)."""
    entries = [
        {"kind": "game", "lang": "ko", "title": "리그 오브 레전드", "sub": "증강 3택 비교",
         "url": "/lol/", "badge": "게임", "cat": "game", "keys": "롤 lol 증바람",
         "img": "/assets/img/games/lol.webp", "color": "#c8aa6e", "state": "정식 출시 · 데이터 연동 완료"},
        {"kind": "tool", "lang": "ko", "title": "증바람 3택 비교기", "sub": "리그 오브 레전드",
         "url": "/lol/#tab-mayhem", "badge": "도구", "cat": "tool", "keys": "증바람 롤 lol"},
    ]
    setup = f"""
    {PRELUDE}
    document.documentElement.getAttribute = function () {{ return "ko"; }};
    setTimeout = function (fn) {{ fn(); return 1; }};
    clearTimeout = function () {{}};
    window.fetch = function () {{
      return Promise.resolve({{ ok: true, json: function () {{ return Promise.resolve({{ entries: ENTRY_DATA }}); }} }});
    }};
    var ENTRY_DATA = {json.dumps(entries, ensure_ascii=False)};
    var input = __mkEl("q", ""); input.tagName = "INPUT";
    var panel = __mkEl("panel", ""); panel.hidden = true;
    var list = __mkEl("list", "");
    var chips = __mkEl("chips", ""); chips.hidden = true;
    var status = __mkEl("status", ""); status.hidden = true;
    var empty = __mkEl("empty", ""); empty.hidden = true;
    var clearBtn = __mkEl("clear", ""); clearBtn.hidden = true;
    var root = __mkEl("root", "");
    root.getAttribute = function (k) {{
      if (k === "data-popular") return "롤 증바람|포켓몬 상성|실버 팰리스";
      if (k === "data-label-recent") return "최근 검색어";
      if (k === "data-label-popular") return "인기 검색어";
      if (k === "data-label-clear") return "전체 지우기";
      if (k === "data-label-tip") return "초성도 됩니다";
      return null;
    }};
    root.contains = function () {{ return true; }};
    root.querySelector = function (sel) {{
      return {{"[data-search-input]": input, "[data-search-panel]": panel, "[data-search-results]": list,
        "[data-search-chips]": chips, "[data-search-status]": status, "[data-search-empty]": empty,
        "[data-search-clear]": clearBtn}}[sel] || null;
    }};
    document.querySelectorAll = function (sel) {{ return sel === "[data-search-box]" ? [root] : []; }};
    window.localStorage.setItem("nexa:recent-search:v1", JSON.stringify(["실버 팰리스"]));
    """
    src = (JS / "search.js").read_text(encoding="utf-8")
    ctx = quickjs.Context()
    ctx.eval(setup)
    ctx.eval(src)
    for _ in range(20):
        if not ctx.execute_pending_job():
            break

    problems = []
    ctx.eval("input.value = ''; input._h.focus();")
    for _ in range(20):
        if not ctx.execute_pending_job():
            break
    chips_html = ctx.eval("chips.innerHTML")
    for needle in ("최근 검색어", "실버 팰리스", "인기 검색어", "롤 증바람", "초성도 됩니다"):
        if needle not in (chips_html or ""):
            problems.append(f"칩 영역에 '{needle}' 없음")
    if ctx.eval("list.children.length") < 1:
        problems.append("비어 있을 때 기본 게임 목록이 없음")

    ctx.eval("input.value = '증바람'; input._h.input();")
    for _ in range(20):
        if not ctx.execute_pending_job():
            break
    first = ctx.eval("list.children.length ? list.children[0].innerHTML : ''")
    if "3택 비교기" not in (first or "") or "<mark>" not in (first or ""):
        problems.append("'증바람' 검색 결과가 그려지지 않음")
    if 'data-cat="tool"' not in (first or ""):
        problems.append("결과 배지(카테고리)가 없음")
    if "quick-result-thumb" not in (first or ""):
        problems.append("결과 썸네일이 없음")

    print(f"[js] search ui — 칩 {len(chips_html or '')}자 · '증바람' 결과 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_visit_recorder() -> int:
    """chrome.js — 독립 허브 방문은 '최근 방문'에 남기고, 멀티게임 허브 페이지는 남기지 않는다 (P1 #09)."""
    src = (JS / "chrome.js").read_text(encoding="utf-8")
    prelude = '''
    var __store = {};
    var window = globalThis;
    window.localStorage = {
      getItem: function (k) { return __store[k] === undefined ? null : __store[k]; },
      setItem: function (k, v) { __store[k] = String(v); },
      removeItem: function (k) { delete __store[k]; }
    };
    var __drop = function () {};
    var document = {
      body: { hasAttribute: function (n) { return __isBase; } },
      querySelector: function (sel) {
        if (sel === 'link[rel="canonical"]') return { getAttribute: function () { return __canonical; } };
        if (sel === '.nx-brand-title') return { textContent: __brand };
        return null;
      },
      querySelectorAll: function () { return []; },
      addEventListener: __drop
    };
    '''
    problems = []
    cases = [
        # (base 페이지인가, canonical, brand, hash, 기대 slug)
        (False, "https://goldmir-95.github.io/lol/", "리그 오브 레전드", "#tab-augments", "lol"),
        (False, "https://goldmir-95.github.io/wuwa/", "명조", "", "wuwa"),
        (False, "https://goldmir-95.github.io/ko/", "게임 허브", "", None),
        (True, "https://goldmir-95.github.io/ko/ananta/", "무한대(ANANTA)", "", None),
    ]
    for is_base, canonical, brand, hash, expected in cases:
        ctx = quickjs.Context()
        ctx.eval(
            "var __isBase = " + ("true" if is_base else "false") + ";"
            "var __canonical = %s; var __brand = %s; var location = {hash: %s};"
            % (json.dumps(canonical), json.dumps(brand, ensure_ascii=False), json.dumps(hash))
        )
        ctx.eval(prelude)
        ctx.eval(src)
        raw = ctx.eval('__store["nexa:visited:v1"] || ""')
        items = json.loads(raw) if raw else []
        got = items[0]["slug"] if items else None
        if got != expected:
            problems.append(f"{canonical} → 기록 {got!r} (기대 {expected!r})")
        elif expected and not items[0]["url"].startswith(canonical.replace("https://goldmir-95.github.io", "")):
            problems.append(f"{canonical} 기록 주소 {items[0]['url']!r}")

    print(f"[js] chrome.js — 방문 기록 {len(cases)}개 경우 확인")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def run_analytics() -> int:
    """chrome.js — 로컬 행동 집계 (P2 #17): 조회·검색(0건 포함)·즐겨찾기·NEXA_TRACK 훅."""
    src = (JS / "chrome.js").read_text(encoding="utf-8")
    prelude = '''
    var __store = {};
    var window = globalThis;
    window.localStorage = {
      getItem: function (k) { return __store[k] === undefined ? null : __store[k]; },
      setItem: function (k, v) { __store[k] = String(v); },
      removeItem: function (k) { delete __store[k]; }
    };
    var __timers = [];
    var setTimeout = function (fn) { __timers.push(fn); return __timers.length; };
    var clearTimeout = function () {};
    var __flush = function () { var list = __timers; __timers = []; list.forEach(function (f) { f(); }); };
    var __handlers = {};
    var __results = { count: 0, empty: true };
    var __favButton = {
      getAttribute: function (k) {
        if (k === "data-fav-toggle") return "lol";
        if (k === "aria-pressed") return "true";
        return null;
      },
      closest: function (sel) { return sel === "[data-fav-toggle]" ? __favButton : null; }
    };
    var document = {
      body: {
        hasAttribute: function (n) { return n === "data-page"; },
        getAttribute: function (n) {
          if (n === "data-page") return "hub";
          if (n === "data-game") return "";
          return null;
        }
      },
      documentElement: { getAttribute: function () { return "ko"; } },
      referrer: "",
      querySelector: function (sel) {
        if (sel === "[data-search-results]") return { children: { length: __results.count } };
        if (sel === "[data-search-empty]") return { hidden: !__results.empty };
        if (sel === "[data-search-input]") return { value: "" };
        return null;
      },
      querySelectorAll: function () { return []; },
      addEventListener: function (type, fn) { __handlers[type] = fn; }
    };
    var location = { pathname: "/ko/", hash: "", host: "goldmir-95.github.io" };
    '''
    ctx = quickjs.Context()
    ctx.eval(prelude)
    ctx.eval(src)

    problems = []
    if not ctx.eval('typeof window.NEXA_TRACK === "function"'):
        problems.append("window.NEXA_TRACK 훅이 없음")
    if not ctx.eval('typeof window.NEXA_ANALYTICS === "object"'):
        problems.append("window.NEXA_ANALYTICS 가 없음")

    pages = ctx.eval('window.NEXA_ANALYTICS.summary().pageviews.total')
    if pages != 1:
        problems.append(f"페이지 조회 {pages}건 (기대 1)")
    if not ctx.eval('!!window.NEXA_ANALYTICS.summary().pageviews.paths["/ko/"]'):
        problems.append("조회 경로가 집계되지 않음")

    ctx.eval('window.NEXA_TRACK("custom_event", { key: "value" });')
    if not ctx.eval('window.NEXA_ANALYTICS.read().events.some(function (e) { return e.e === "custom_event" && e.key === "value"; })'):
        problems.append("NEXA_TRACK 으로 넣은 이벤트가 남지 않음")

    # 결과 0건 검색 — 입력이 멈추면 한 건으로 셉니다.
    ctx.eval('''
    __handlers.input({ target: { hasAttribute: function (n) { return n === "data-search-input"; }, value: "없는검색어" } });
    __flush();
    ''')
    summary = json.loads(ctx.eval('JSON.stringify(window.NEXA_ANALYTICS.summary().searches)'))
    if summary["total"] != 1 or summary["empty"] != 1:
        problems.append(f"0건 검색 집계 {summary} (기대 total 1 · empty 1)")

    # 결과가 있는 검색
    ctx.eval('__results.count = 3; __results.empty = false;')
    ctx.eval('''
    __handlers.input({ target: { hasAttribute: function (n) { return n === "data-search-input"; }, value: "포켓몬" } });
    __flush();
    ''')
    summary = json.loads(ctx.eval('JSON.stringify(window.NEXA_ANALYTICS.summary().searches)'))
    terms = {item["q"]: item for item in summary["top"]}
    if summary["total"] != 2 or summary["empty"] != 1:
        problems.append(f"검색 집계 {summary} (기대 total 2 · empty 1)")
    elif terms.get("포켓몬", {}).get("empty") != 0:
        problems.append(f"결과가 있는 검색이 0건으로 잡힘: {terms.get('포켓몬')}")

    # 즐겨찾기 토글 — hub.js 가 aria-pressed 를 바꾼 뒤 값을 읽습니다.
    ctx.eval('__handlers.click({ target: __favButton });')
    ctx.eval('__flush();')
    favs = json.loads(ctx.eval('JSON.stringify(window.NEXA_ANALYTICS.read().favorites)'))
    if favs.get("add") != 1 or not favs.get("items", {}).get("lol", {}).get("on"):
        problems.append(f"즐겨찾기 집계 {favs}")

    stored = ctx.eval('window.localStorage.getItem("nexa:analytics:v1")')
    if not stored or '"v":1' not in stored:
        problems.append("저장 키 nexa:analytics:v1 이 없거나 형식이 다름")

    ctx.eval('window.NEXA_ANALYTICS.clear();')
    if ctx.eval('window.NEXA_ANALYTICS.read().pageviews.total') != 0:
        problems.append("clear() 후에도 집계가 남음")

    print(f"[js] chrome.js 분석 — 조회 {pages}건 · 검색 0건 {summary['empty']}건 · 즐겨찾기 {'OK' if not problems else '오류'}")
    for problem in problems:
        print(f"[js] 실패: {problem}", file=sys.stderr)
    return 0 if not problems else 1


def main() -> int:
    codes = [run_calculator(), run_characters_filter(), run_map_filter(), run_search_filter(),
             run_genre_filter(), run_search_index(), run_hub_personal(), run_search_ui(),
             run_visit_recorder(), run_analytics()]
    if any(codes):
        print("[js] 일부 테스트 실패", file=sys.stderr)
        return 1
    print("[js] 모든 스크립트 동작 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
