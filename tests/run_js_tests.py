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
         "url": "/ko/ananta/", "badge": "운영 중", "keys": "ananta 아난타 넷이즈 netease"},
        {"kind": "game", "lang": "en", "title": "ANANTA", "sub": "Launch 2027-01-15",
         "url": "/en/ananta/", "badge": "Active", "keys": "ananta netease"},
        {"kind": "character", "lang": "ko", "title": "캡틴", "sub": "주인공 · A.C.D. 특수 태스크포스 캡틴",
         "url": "/ko/ananta/characters/#char-captain", "badge": "캐릭터", "keys": "captain 캡틴 A.C.D."},
        {"kind": "page", "lang": "ko", "title": "아난타 · 피해 계산기", "sub": "DPS와 TTK를 실시간 계산",
         "url": "/ko/ananta/tools/calculator/", "badge": "페이지", "keys": "아난타 계산기 calculator dps"},
        {"kind": "page", "lang": "ko", "title": "아난타 · 지도 허브", "sub": "노바시티 구역 필터",
         "url": "/ko/ananta/map/", "badge": "페이지", "keys": "아난타 지도 map 노바시티"},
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

    print(f"[js] search.js — '캡'→{captain[0]['title'] if captain else '없음'} · "
          f"'계산기'→{calc[0]['title'] if calc else '없음'} · 두 토큰→{both[0]['title'] if both else '없음'}")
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


def main() -> int:
    codes = [run_calculator(), run_characters_filter(), run_map_filter(), run_search_filter(), run_genre_filter()]
    if any(codes):
        print("[js] 일부 테스트 실패", file=sys.stderr)
        return 1
    print("[js] 모든 스크립트 동작 확인")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
