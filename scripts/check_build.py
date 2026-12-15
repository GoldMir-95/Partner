#!/usr/bin/env python3
"""dist/ 결과물 자체 점검 — 멀티게임 구조 대응.

    python3 scripts/check_build.py

확인 항목
  1. registry가 선언한 모든 페이지가 실제 파일로 존재하는지 (누락·잉여)
  2. 모든 HTML의 태그 짝, 남은 자리표시자, canonical·hreflang·OG·JSON-LD·h1
  3. 내부 링크·이미지·스크립트 경로와 #앵커가 실제로 이어지는지
  4. 게임별 화면 요구사항 (캐릭터 카드 수, 계산기 요소·데이터, 지도 핀, 통합 검색)
  5. sitemap.xml·feed.xml·robots.txt·_headers·검색 인덱스
  6. 데이터 파일(JSON) 유효성과 registry 일관성

실패하면 종료 코드 1. GitHub Actions에서 그대로 게이트로 쓸 수 있습니다.
"""
from __future__ import annotations

import json
import os
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ORIGIN = (os.environ.get("SITE_ORIGIN") or CONFIG["site_origin"]).rstrip("/")
LANGS = CONFIG["languages"]
SLUGS = CONFIG["lang_slugs"]
BASE_SOURCE = os.environ["SITE_BASE_PATH"] if "SITE_BASE_PATH" in os.environ else (CONFIG.get("base_path") or "")
BASE = (BASE_SOURCE or "").strip().rstrip("/")
if BASE and not BASE.startswith("/"):
    BASE = "/" + BASE
if BASE == "/":
    BASE = ""


def strip_base(path: str) -> str:
    """서브패스 접두사를 제거해 dist/ 안의 실제 파일 경로로 바꿉니다."""
    if BASE and path.startswith(BASE):
        return path[len(BASE):]
    return path

sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402  (경로·모듈 규칙을 빌더와 공유)

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}
OPTIONAL_CLOSE = {"p", "li", "td", "th", "tr", "option", "thead", "tbody"}

errors: list[str] = []
warnings: list[str] = []
_text_cache: dict[Path, str] = {}


def read(path: Path) -> str:
    if path not in _text_cache:
        _text_cache[path] = path.read_text(encoding="utf-8")
    return _text_cache[path]


class TagChecker(HTMLParser):
    def __init__(self, path: Path):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.stack: list[tuple[str, int]] = []
        self.problems: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            return
        self.stack.append((tag, self.getpos()[0]))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack:
            self.problems.append(f"{self.path}: </{tag}> (line {self.getpos()[0]}) 닫을 태그가 없음")
            return
        if self.stack[-1][0] == tag:
            self.stack.pop()
            return
        for index in range(len(self.stack) - 1, -1, -1):
            name, _line = self.stack[index]
            if name == tag:
                dangling = [t for t, _ in self.stack[index + 1:] if t not in OPTIONAL_CLOSE]
                if dangling:
                    self.problems.append(
                        f"{self.path}: </{tag}> 앞에 닫히지 않은 {dangling} (line {self.getpos()[0]})")
                del self.stack[index:]
                return
        self.problems.append(f"{self.path}: </{tag}> 에 대응하는 시작 태그 없음 (line {self.getpos()[0]})")

    def finish(self) -> list[str]:
        for tag, line in self.stack:
            if tag not in OPTIONAL_CLOSE:
                self.problems.append(f"{self.path}: <{tag}> 가 닫히지 않음 (line {line})")
        return self.problems


def check_html_shell(path: Path, *, require_meta: bool) -> str:
    raw = read(path)
    rel = path.relative_to(DIST).as_posix()
    parser = TagChecker(rel)
    parser.feed(raw)
    errors.extend(parser.finish())

    if re.search(r"\{\{[A-Za-z_]+\}\}", raw):
        errors.append(f"{rel}: 치환되지 않은 자리표시자 {{{{...}}}} 가 남아 있음")
    if "{{" in raw and "{{" in re.sub(r"\{\{[A-Za-z_]+\}\}", "", raw):
        errors.append(f"{rel}: 비정상 자리표시자 흔적")

    if require_meta:
        checks = {
            "title": r"<title>[^<]+</title>",
            "description": r'<meta name="description" content="[^"]+"',
            "canonical": r'<link rel="canonical" href="' + re.escape(ORIGIN) + r"/[^\"]*\"",
            "og:title": r'<meta property="og:title"',
            "og:image": r'<meta property="og:image" content="' + re.escape(ORIGIN) + r"/[^\"]+\"",
            "jsonld": r'<script type="application/ld\+json">',
        }
        for name, pattern in checks.items():
            if not re.search(pattern, raw):
                errors.append(f"{rel}: {name} 없음")

        for lang in LANGS:
            if f'hreflang="{lang}"' not in raw:
                errors.append(f"{rel}: hreflang {lang} 없음")
        if 'hreflang="x-default"' not in raw:
            errors.append(f"{rel}: hreflang x-default 없음")

        h1_count = len(re.findall(r"<h1[ >]", raw))
        if h1_count != 1:
            errors.append(f"{rel}: h1 개수 {h1_count}")

        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
            try:
                json.loads(block)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: JSON-LD 파싱 오류 {exc}")
    else:
        if 'name="robots" content="noindex' not in raw:
            errors.append(f"{rel}: 언어 바로가기/404 페이지에 noindex 가 없음")

    # 내부 링크·에셋·앵커
    check_internal_links(rel, raw)
    return raw


def check_internal_links(rel: str, raw: str) -> None:
    for attr in ("href", "src"):
        for value in re.findall(rf'{attr}="([^"]+)"', raw):
            if value.startswith(("http://", "https://", "mailto:", "data:", "javascript:")):
                continue
            if not value.startswith("/"):
                continue
            clean = value.split("?")[0]
            anchor = clean.split("#")[1] if "#" in clean else ""
            path_part = clean.split("#")[0]
            target = DIST / strip_base(path_part).lstrip("/")
            if path_part.endswith("/") or target.is_dir():
                target = target / "index.html"
            if not target.exists():
                errors.append(f"{rel}: 내부 링크 대상 없음 → {value}")
                continue
            if anchor and target.suffix == ".html":
                if f'id="{anchor}"' not in read(target) and f"id='{anchor}'" not in read(target):
                    errors.append(f"{rel}: 앵커 대상 없음 → {value}")


EXTRA_REQUIRED_META = {
    "title": r"<title>[^<]+</title>",
    "description": r'<meta name="description" content="[^"]+"',
    "og:title": r'<meta property="og:title"',
}


def check_extra_apps(site: "builder.Site") -> None:
    """site/extra/ 로 복사되는 독립 허브 앱 — 공통 틀을 안 쓰므로 별도 규칙으로 점검합니다."""
    ads_client = ((CONFIG.get("adsense") or {}).get("client") or "").strip()
    ads_enabled = bool((CONFIG.get("adsense") or {}).get("enabled")) and bool(ads_client)
    for app in site.extra_app_urls():
        rel = site.html_rel(app["url"])
        path = DIST / rel
        if not path.exists():
            errors.append(f"독립 허브 앱 누락: {app['url']} → dist/{rel}")
            continue
        raw = read(path)
        parser = TagChecker(rel)
        parser.feed(raw)
        errors.extend(parser.finish())
        if re.search(r"\{\{[A-Za-z_]+\}\}", raw):
            errors.append(f"{rel}: 치환되지 않은 자리표시자 {{{{...}}}} 가 남아 있음")
        for name, pattern in EXTRA_REQUIRED_META.items():
            if not re.search(pattern, raw):
                errors.append(f"{rel}: {name} 없음")
        canonical = f'<link rel="canonical" href="{ORIGIN}{app["url"]}">'
        if canonical not in raw:
            errors.append(f"{rel}: canonical 불일치 (기대 {ORIGIN}{app['url']})")
        if f'<link rel="alternate" hreflang="{app["lang"]}" href="{ORIGIN}{app["url"]}">' not in raw:
            errors.append(f"{rel}: hreflang {app['lang']} 없음")
        if f'<meta property="og:url" content="{ORIGIN}{app["url"]}">' not in raw:
            errors.append(f"{rel}: og:url 불일치")
        og_image = re.search(r'<meta property="og:image" content="([^"]+)"', raw)
        if not og_image or not og_image.group(1).startswith(ORIGIN + "/"):
            errors.append(f"{rel}: og:image 가 사이트 주소를 가리키지 않음")
        if len(re.findall(r"<h1[ >]", raw)) != 1:
            errors.append(f"{rel}: h1 개수 {len(re.findall(r'<h1[ >]', raw))}")
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', raw, re.S):
            try:
                json.loads(block)
            except json.JSONDecodeError as exc:
                errors.append(f"{rel}: JSON-LD 파싱 오류 {exc}")
        if not re.findall(r'<script type="application/ld\+json">', raw):
            errors.append(f"{rel}: JSON-LD 없음")
        if ads_enabled and f'pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ads_client}' not in raw:
            errors.append(f"{rel}: 애드센스 스크립트({ads_client})가 없음")
        # 같은 도메인의 다른 허브로 가는 링크가 실제로 있는지
        if f'href="{app["url"]}"' not in raw:
            errors.append(f"{rel}: 자기 자신으로 가는 허브 링크 없음")
        if f'href="{BASE}/"' not in raw:
            errors.append(f"{rel}: 허브 홈({BASE}/) 링크 없음")
        check_internal_links(rel, raw)
        _ = path


def expected_pages(site: "builder.Site") -> list[dict]:
    pages = []
    for lang in site.languages:
        pages.append({"lang": lang, "game": None, "page": "hub",
                      "url": site.url(lang, None, "hub")})
        for game in site.games:
            for module in game.modules_active():
                pages.append({"lang": lang, "game": game, "page": module,
                              "url": site.url(lang, game, module)})
        for page_id in builder.STATIC_PAGES:
            pages.append({"lang": lang, "game": None, "page": page_id,
                          "url": site.static_url(lang, page_id)})
        for guide in site.guides:
            pages.append({"lang": lang, "game": None, "page": "guide",
                          "url": site.guide_url(lang, guide)})
    return pages


def check_expected(site: "builder.Site", pages: list[dict]) -> None:
    for page in pages:
        rel = site.html_rel(page["url"])
        path = DIST / rel
        if not path.exists():
            errors.append(f"페이지 누락: {page['url']} → dist/{rel}")
            continue
        raw = read(path)
        canonical = f'<link rel="canonical" href="{ORIGIN}{page["url"]}">'
        if canonical not in raw:
            errors.append(f"{rel}: canonical 불일치 (기대 {ORIGIN}{page['url']})")
        if page["game"] is not None:
            if f'data-game="{page["game"].slug}"' not in raw:
                errors.append(f"{rel}: body[data-game] 불일치")
        if f'data-page="{page["page"]}"' not in raw:
            errors.append(f"{rel}: body[data-page] 불일치")
        if f'data-lang="{page["lang"]}"' not in raw:
            errors.append(f"{rel}: body[data-lang] 불일치")
        expected_lang = builder.HTML_LANGS.get(page["lang"], page["lang"])
        if f'<html lang="{expected_lang}"' not in raw:
            errors.append(f"{rel}: <html lang> 이 {expected_lang} 이 아님")

    produced = {p.relative_to(DIST).as_posix() for p in DIST.rglob("*.html")}
    expected = {site.html_rel(p["url"]) for p in pages}
    expected |= {"index.html", "404.html"}
    for game in site.games:
        expected.add(f"{game.slug}/index.html")
    for app in site.extra_app_urls():
        expected.add(site.html_rel(app["url"]))
    verification = CONFIG.get("verification") or {}
    if (verification.get("google_html_file") or "").strip():
        expected.add(f"{(verification.get('google_html_file') or '').strip()}.html")
    for extra in sorted(produced - expected):
        warnings.append(f"예상에 없는 HTML: dist/{extra}")


def check_hub(site: "builder.Site") -> None:
    # 허브 게임 그리드는 registry 게임 + site/extra/ 독립 허브를 함께 세운다.
    expected_cards = len(site.games) + len(site.extra_app_urls())
    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        raw = read(DIST / rel)
        cards = raw.count('class="card game-card"')
        if cards != expected_cards:
            errors.append(f"{rel}: 게임 카드 {cards}개 (기대 {expected_cards})")
        if "data-search-box" not in raw or "data-search-input" not in raw:
            errors.append(f"{rel}: 통합 검색 입력이 없음")
        for game in site.games:
            if site.url(lang, game, "home") not in raw:
                errors.append(f"{rel}: {game.slug} 카드 링크 없음")
        for app in site.extra_app_urls():
            if f'href="{app["url"]}"' not in raw:
                errors.append(f"{rel}: {app['slug']} 허브 카드 링크 없음")
        for anchor in ("id=\"games\"", "id=\"tools\"", "id=\"platform\"", "id=\"roadmap\""):
            if anchor not in raw:
                errors.append(f"{rel}: 허브 섹션 {anchor} 없음")
        if "data-nx-mega" not in raw or "data-genre-filter" not in raw:
            errors.append(f"{rel}: 상단 장르 드롭다운/홈 장르 필터가 없음")
        genre_cards = raw.count("data-genre-card")
        if genre_cards != expected_cards + len(site.soon_items()):
            errors.append(f"{rel}: 장르 카드 {genre_cards}개 (기대 {expected_cards + len(site.soon_items())})")


def check_genres(site: "builder.Site") -> None:
    """장르 묶음 — 홈 필터와 상단 드롭다운이 같은 목록을 쓰고, 없는 허브로 링크하지 않는지."""
    soon = site.soon_items()
    if not site.genre_groups:
        errors.append("data/genres.json: 장르 묶음이 없음")
        return
    # 순차 오픈(soon) 게임은 0개일 수 있습니다 — 전 타이틀이 허브로 열리면 그렇게 됩니다.
    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        raw = read(DIST / rel)
        for group in site.genre_groups:
            genre_id = group["id"]
            if f'data-genre-filter="{genre_id}"' not in raw:
                errors.append(f"{rel}: 장르 필터 탭 {genre_id} 없음")
            if f'data-genre-group="{genre_id}"' not in raw:
                errors.append(f"{rel}: 장르 묶음 {genre_id} 없음")
            if site.genre_label(genre_id, lang) not in raw:
                errors.append(f"{rel}: 장르 이름 {genre_id} 가 본문에 없음")
        count = raw.count("game-card--soon")
        if count != len(soon):
            errors.append(f"{rel}: 순차 오픈 카드 {count}개 (기대 {len(soon)})")
        if re.search(r'<a[^>]*game-card--soon', raw):
            errors.append(f"{rel}: 순차 오픈 카드가 링크(<a>)로 나감 — 404 가 생깁니다")
        for item in soon:
            if site.P.get(item["meta"]["name_key"], lang) not in raw:
                errors.append(f"{rel}: 순차 오픈 {item['slug']} 이름이 없음")
    for app in site.extra_app_urls():
        rel = site.html_rel(app["url"])
        raw = read(DIST / rel)
        if "data-nx-mega" not in raw:
            errors.append(f"{rel}: 상단 '전체 게임' 드롭다운이 없음")
        if "nx-mega-panel" not in raw:
            errors.append(f"{rel}: 드롭다운 패널이 없음")


def check_game_pages(site: "builder.Site") -> None:
    for game in site.games:
        for lang in LANGS:
            home_rel = site.html_rel(site.url(lang, game, "home"))
            home = read(DIST / home_rel)
            if game.title(lang) not in home:
                errors.append(f"{home_rel}: 게임 이름이 본문에 없음")
            if "characters" in game.modules:
                rel = site.html_rel(site.url(lang, game, "characters"))
                raw = read(DIST / rel)
                people = game.characters.get("characters", [])
                count = raw.count("data-char-card")
                if count != len(people):
                    errors.append(f"{rel}: 캐릭터 카드 {count}개 (기대 {len(people)})")
                if "data-char-search" not in raw or "data-status-filter" not in raw:
                    errors.append(f"{rel}: 필터·검색 UI 없음")
                for person in people:
                    if f'id="char-{person["id"]}"' not in raw:
                        errors.append(f"{rel}: 캐릭터 앵커 char-{person['id']} 없음")
                    if tr_safe(person.get("name"), lang) not in raw:
                        errors.append(f"{rel}: 캐릭터 {person['id']} 이름이 본문에 없음")
            if "calculator" in game.modules:
                rel = site.html_rel(site.url(lang, game, "calculator"))
                raw = read(DIST / rel)
                for element in ("out-effective", "out-ttk", "compare-body", "chart",
                                "in-preset", "in-target", "in-k"):
                    if element not in raw:
                        errors.append(f"{rel}: 계산기 요소 누락 → {element}")
                payload = re.search(r"window\.__CALC__ = (\{.*?\});</script>", raw, re.S)
                if not payload:
                    errors.append(f"{rel}: window.__CALC__ 데이터 없음")
                else:
                    try:
                        data = json.loads(payload.group(1))
                        if not data.get("weapons") or not data.get("targets"):
                            errors.append(f"{rel}: __CALC__ 에 무기/목표 데이터 없음")
                        if len(data["weapons"]) != len(game.weapons.get("weapons", [])):
                            errors.append(f"{rel}: __CALC__ 무기 수 불일치")
                    except json.JSONDecodeError as exc:
                        errors.append(f"{rel}: __CALC__ JSON 오류 {exc}")
                if game.weapons.get("sample_mode") and "샘플" not in raw and "Sample" not in raw and "範例" not in raw:
                    errors.append(f"{rel}: 샘플 모드인데 샘플 표기가 없음")
            if "map" in game.modules:
                rel = site.html_rel(site.url(lang, game, "map"))
                raw = read(DIST / rel)
                if "map-pin" not in raw:
                    errors.append(f"{rel}: 지도 핀 마커 없음")
                if "data-progress-bar" not in raw:
                    errors.append(f"{rel}: 진행률 UI 없음")
                storage = f"gmeta:{game.slug}:visited:v1"
                if storage not in raw:
                    errors.append(f"{rel}: 지도 저장 키({storage}) 없음")
                if game.locations.get("sample_mode") and "샘플" not in raw and "Sample" not in raw and "範例" not in raw:
                    errors.append(f"{rel}: 샘플 지도인데 샘플 표기가 없음")


def tr_safe(value, lang: str) -> str:
    if isinstance(value, dict):
        return value.get(lang) or value.get("en") or ""
    return "" if value is None else str(value)


def check_sitemap(site: "builder.Site", pages: list[dict]) -> None:
    path = DIST / "sitemap.xml"
    if not path.exists():
        errors.append("sitemap.xml 없음")
        return
    try:
        tree = ElementTree.parse(path)
    except ElementTree.ParseError as exc:
        errors.append(f"sitemap.xml 파싱 오류: {exc}")
        return
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9",
          "x": "http://www.w3.org/1999/xhtml"}
    urls = tree.getroot().findall("s:url", ns)
    extra_apps = [a for a in site.extra_app_urls() if a["sitemap"]]
    if len(urls) != len(pages) + len(extra_apps):
        errors.append(f"sitemap.xml: url {len(urls)}개 (기대 {len(pages) + len(extra_apps)}개)")
    expected = {ORIGIN + p["url"] for p in pages}
    extra_expected = {ORIGIN + a["url"] for a in extra_apps}
    for url in urls:
        loc = (url.findtext("s:loc", "", ns) or "").strip()
        if loc in extra_expected:
            rel = strip_base(loc[len(ORIGIN):]).strip("/")
            if not (DIST / rel / "index.html").exists():
                errors.append(f"sitemap.xml: 파일 없음 → {loc}")
            alternates = url.findall("x:link", ns)
            langs = {a.get("hreflang") for a in alternates}
            if not langs or not langs <= set(LANGS) | {"x-default"} or "x-default" not in langs:
                errors.append(f"sitemap.xml: {loc} 의 hreflang 링크 {sorted(langs)}")
            if not url.findtext("s:lastmod", "", ns):
                errors.append(f"sitemap.xml: {loc} lastmod 없음")
            continue
        if loc not in expected:
            errors.append(f"sitemap.xml: 등록되지 않은 주소 → {loc}")
            continue
        rel = loc[len(ORIGIN):]
        rel = strip_base(rel).strip("/")
        if not (DIST / rel / "index.html").exists():
            errors.append(f"sitemap.xml: 파일 없음 → {loc}")
        alternates = url.findall("x:link", ns)
        if len(alternates) != len(LANGS) + 1:
            errors.append(f"sitemap.xml: {loc} 의 hreflang 링크 {len(alternates)}개")
        if not url.findtext("s:lastmod", "", ns):
            errors.append(f"sitemap.xml: {loc} lastmod 없음")


def check_feed() -> None:
    path = DIST / "feed.xml"
    if not path.exists():
        errors.append("feed.xml 없음")
        return
    try:
        tree = ElementTree.parse(path)
    except ElementTree.ParseError as exc:
        errors.append(f"feed.xml 파싱 오류: {exc}")
        return
    if tree.getroot().tag != "rss":
        errors.append("feed.xml 루트가 rss가 아님")
    items = tree.getroot().findall("./channel/item")
    if not items:
        errors.append("feed.xml 에 item 이 없음")
    for item in items:
        link = (item.findtext("link") or "").strip()
        if not link.startswith(("http://", "https://")):
            errors.append(f"feed.xml: item link 가 절대 주소가 아님 → {link!r}")


def check_robots_headers() -> None:
    robots = DIST / "robots.txt"
    if not robots.exists():
        errors.append("robots.txt 없음")
    elif f"Sitemap: {ORIGIN}{BASE}/sitemap.xml" not in read(robots):
        errors.append("robots.txt 에 Sitemap 주소가 없음")
    headers = DIST / "_headers"
    if not headers.exists():
        errors.append("_headers 없음")
    elif "/assets/*" not in read(headers):
        errors.append("_headers 에 /assets/* 캐시 규칙이 없음")


def check_verification_files() -> None:
    """검색엔진 소유확인 HTML 파일 — dist/ 루트에 정확한 한 줄로 있어야 합니다."""
    verification = CONFIG.get("verification") or {}
    token = (verification.get("google_html_file") or "").strip()
    if not token:
        return
    rel = f"{token}.html"
    path = DIST / rel
    if not path.exists():
        errors.append(f"소유확인 파일 없음 → dist/{rel}")
        return
    body = path.read_bytes().decode("utf-8")
    expected = f"google-site-verification: {rel}"
    if body.rstrip("\r\n") != expected:
        errors.append(f"dist/{rel}: 본문이 다름 → {body!r} (기대 {expected!r})")


def check_search_index(site: "builder.Site") -> None:
    hub = read(DIST / site.html_rel(site.url("ko", None, "hub")))
    match = re.search(r'<meta name="search-index" content="([^"]+)">', hub)
    if not match:
        errors.append("허브에 search-index meta 태그가 없음")
        return
    rel = strip_base(match.group(1)).lstrip("/")
    path = DIST / rel
    if not path.exists():
        errors.append(f"검색 인덱스 파일 없음 → /{rel}")
        return
    try:
        payload = json.loads(read(path))
    except json.JSONDecodeError as exc:
        errors.append(f"{rel} 파싱 오류: {exc}")
        return
    entries = payload.get("entries") or []
    if not entries:
        errors.append(f"{rel} 에 항목이 없음")
    by_lang = {lang: 0 for lang in LANGS}
    seen_urls = set()
    for entry in entries:
        for field in ("lang", "kind", "title", "url", "keys"):
            if not entry.get(field):
                errors.append(f"{rel}: {field} 누락 → {entry}")
        lang = entry.get("lang")
        if lang not in by_lang:
            errors.append(f"{rel}: 알 수 없는 언어 {lang}")
        else:
            by_lang[lang] += 1
        url = entry.get("url", "")
        path_part = strip_base(url.split("#")[0])
        target = DIST / path_part.lstrip("/")
        if path_part.endswith("/"):
            target = target / "index.html"
        if not target.exists():
            errors.append(f"{rel}: 대상 없음 → {url}")
        anchor = url.split("#")[1] if "#" in url else ""
        if anchor and target.exists() and f'id="{anchor}"' not in read(target):
            errors.append(f"{rel}: 앵커 없음 → {url}")
        key = (lang, url)
        if key in seen_urls:
            warnings.append(f"{rel}: 중복 항목 {url} ({lang})")
        seen_urls.add(key)
    for lang, count in by_lang.items():
        if count < 2 + len(site.games):
            errors.append(f"{rel}: {lang} 항목 {count}개 — 너무 적음")
    for game in site.games:
        if not any(game.slug in e.get("url", "") for e in entries):
            errors.append(f"{rel}: {game.slug} 항목 없음")


def check_data(site: "builder.Site") -> None:
    """registry·게임 데이터의 교차 일관성."""
    for game in site.games:
        for lang in LANGS:
            if not tr_safe(game.meta.get("titles"), lang):
                errors.append(f"{game.slug}: titles.{lang} 없음")
        theme = game.theme or {}
        for key in ("accent", "accent_soft", "gradient", "mark"):
            if not theme.get(key):
                errors.append(f"{game.slug}: theme.{key} 없음")
        if theme.get("accent") and not re.fullmatch(r"#[0-9a-fA-F]{6}", theme["accent"]):
            errors.append(f"{game.slug}: theme.accent 형식 오류 {theme['accent']!r}")
        if game.status == "active" and not game.meta.get("facts"):
            warnings.append(f"{game.slug}: active 게임인데 facts 가 없음")
        if game.updates:
            sources = game.updates.get("sources", [])
            if not sources:
                warnings.append(f"{game.slug}: updates.json 에 sources 가 없음")

    raw = read(DIST / site.html_rel(site.url("ko", None, "hub")))
    for game in site.games:
        if game.title("ko") not in raw:
            errors.append(f"ko 허브에 {game.slug} 이름이 없음")
    for game in site.games:
        if "characters" in game.modules:
            chars_page = read(DIST / site.html_rel(site.url("ko", game, "characters")))
            if chars_page.count("data-char-card") != len(game.characters.get("characters", [])):
                errors.append(f"{game.slug}: ko 캐릭터 카드 수 불일치")


def check_track3(site: "builder.Site") -> None:
    """통합 검색·상태 분리·대표 이미지·즐겨찾기 (P0 #01 / P1 #03 #06 #07 #08 #09)."""
    hub_rel = site.html_rel(site.url("ko", None, "hub"))
    hub = read(DIST / hub_rel)

    # --- 검색 색인: 독립 허브까지 14개 타이틀 전부 + 하위 도구 ---
    match = re.search(r'<meta name="search-index" content="([^"]+)">', hub)
    if match:
        path = DIST / strip_base(match.group(1)).lstrip("/")
        if path.exists():
            try:
                entries = json.loads(read(path)).get("entries") or []
            except json.JSONDecodeError:
                entries = []
            urls = {entry.get("url", "") for entry in entries}
            for app in site.extra_app_urls():
                if app["url"] not in urls:
                    errors.append(f"검색 색인에 독립 허브 없음 → {app['url']}")
                tool_urls = [u for u in urls if u.startswith(app["url"] + "#")]
                if not tool_urls:
                    errors.append(f"검색 색인에 {app['slug']} 하위 툴이 없음")
            for entry in entries:
                if not entry.get("cat"):
                    errors.append(f"검색 색인 항목에 카테고리(cat) 없음 → {entry.get('url')}")
                    break
            if not any(entry.get("cat") == "related" for entry in entries):
                pass  # 관련 게임은 검색어에 따라 클라이언트가 붙입니다

    # --- 게임 상태 / 데이터 상태가 카드·출시 일정에 같이 ---
    game_state_label = site.P.get("state.label.game", "ko")
    data_state_label = site.P.get("state.label.data", "ko")
    if game_state_label not in hub or data_state_label not in hub:
        errors.append(f"{hub_rel}: 게임 상태·데이터 상태 라벨이 없음")
    expected_cards = len(site.games) + len(site.extra_app_urls())
    rows = re.findall(r'<li class="release-row">(.*?)</li>', hub, re.S)
    # 카드 1장당 상태 칩 2개 + 출시 일정 줄(플랫폼 도구 제외) 당 2개
    expected_chips = (expected_cards + len(rows)) * 2
    if hub.count('class="state-chip"') < expected_chips:
        errors.append(f"{hub_rel}: 상태 칩이 부족함 (카드 {expected_cards}개 + 출시 일정 {len(rows)}줄 = {expected_chips}개)")
    # 플랫폼 도구는 '게임 상태 · 정식 출시' 대신 '도구 · 상시 운영' 으로, 출시 일정 표에서는 제외
    tool_label = site.P.get("state.label.tool", "ko")
    tool_text = site.P.get("state.tool.live", "ko")
    if tool_label not in hub or tool_text not in hub:
        errors.append(f"{hub_rel}: 플랫폼 도구 상태 표기('{tool_label} · {tool_text}')가 없음")
    for slug in builder.PLATFORM_TOOLS:
        if slug not in builder.EXTRA_APPS:
            continue
        href = f'href="{site.extra_app_href(slug)}"'
        for index, row in enumerate(rows):
            if href in row:
                errors.append(f"{hub_rel}: 출시 일정 {index + 1}번째 줄에 플랫폼 도구 {slug} 가 들어감")
    for index, row in enumerate(rows):
        if 'class="state-chip"' not in row:
            errors.append(f"{hub_rel}: 출시 일정 {index + 1}번째 줄에 상태 칩이 없음")

    # --- 대표 이미지 (P1 #07) — data/apps.json 에 메타가 있는 타이틀과 registry 게임 ---
    covered = [game.slug for game in site.games] + [slug for slug in builder.EXTRA_APPS if slug in site.apps_meta]
    for slug in covered:
        cover = site.cover_url(slug)
        if not cover:
            errors.append(f"대표 이미지 없음 → site/static/img/games/{slug}.webp")
            continue
        rel = strip_base(cover).lstrip("/")
        if not (DIST / rel).exists():
            errors.append(f"대표 이미지가 dist에 없음 → {cover}")
        if cover not in hub:
            errors.append(f"{hub_rel}: {slug} 카드에 대표 이미지가 없음")

    # --- 즐겨찾기·최근 방문·퀵 패널 접기 (P1 #06 #08 #09) ---
    for marker in ("data-hub-personal", "data-fav-list", "data-recent-list", "data-fav-toggle", "data-quick-expand"):
        if marker not in hub:
            errors.append(f"{hub_rel}: {marker} 없음")
    favs = hub.count("data-fav-toggle=\"")
    if favs < expected_cards:
        errors.append(f"{hub_rel}: 즐겨찾기 버튼 {favs}개 (카드 {expected_cards}개)")
    extras_hidden = hub.count('class="is-extra" hidden')
    expected_hidden = max(0, len(builder.HUB_QUICK_LINKS) - builder.HUB_QUICK_VISIBLE)
    if extras_hidden != expected_hidden:
        errors.append(f"{hub_rel}: 접힌 바로가기 {extras_hidden}개 (기대 {expected_hidden}개)")

    # --- 메인 카피 (P1 #07) ---
    for lang in LANGS:
        rel = site.html_rel(site.url(lang, None, "hub"))
        raw = read(DIST / rel)
        if site.P.get("hub.title_accent", lang) not in raw:
            errors.append(f"{rel}: 메인 카피가 없음")


def check_brand_and_locale(site: "builder.Site") -> None:
    """브랜드 자산 통일(P3 #18)과 en·zh-hant 페이지의 한국어 잔재 0건(P2 #15)."""
    og_url = site.og_image_url()
    mark_url = site.asset_url(builder.BRAND_MARK_PATH)
    letter_mark = '<span class="nx-brand-mark" aria-hidden="true">N</span>'
    for path in DIST.rglob("*.html"):
        rel = path.relative_to(DIST).as_posix()
        raw = read(path)
        if 'property="og:image"' in raw and og_url not in raw:
            errors.append(f"{rel}: og:image 가 공용 이미지({og_url})가 아님")
        if 'class="nx-brand"' in raw:
            if mark_url not in raw:
                errors.append(f"{rel}: 상단 로고가 NEXA 심볼({mark_url})이 아님")
            if letter_mark in raw:
                errors.append(f"{rel}: 글자 로고(N)가 남아 있음")
        icons = re.findall(r'<link rel="icon"[^>]*>', raw)
        if icons and not any(builder.FAVICON_PATH in tag for tag in icons):
            errors.append(f"{rel}: 파비콘이 공용 심볼({builder.FAVICON_PATH})이 아님")

    hangul = re.compile(r"[\uac00-\ud7a3]")
    for lang in LANGS:
        if lang == "ko":
            continue
        folder = DIST / SLUGS[lang]
        if not folder.exists():
            continue
        for path in sorted(folder.rglob("*.html")):
            rel = path.relative_to(DIST).as_posix()
            raw = read(path)
            # 언어 전환기의 '한국어'는 그 언어의 이름이라 원문 그대로 둠니다.
            raw = re.sub(r'<a [^>]*hreflang="ko"[^>]*>한국어</a>', "", raw)
            found = hangul.findall(raw)
            if found:
                errors.append(f"{rel}: {lang} 페이지에 번역되지 않은 한국어가 {len(found)}자 있음")


def main() -> int:
    if not DIST.exists():
        print("dist/가 없습니다. 먼저 python3 scripts/build.py 를 실행하세요.", file=sys.stderr)
        return 1

    site = builder.Site(ORIGIN)
    pages = expected_pages(site)

    for page in pages:
        path = DIST / site.html_rel(page["url"])
        if path.exists():
            check_html_shell(path, require_meta=True)
    for extra in (DIST / "index.html", DIST / "404.html"):
        if not extra.exists():
            errors.append(f"{extra.name} 없음")
        else:
            check_html_shell(extra, require_meta=extra.name == "404.html")
    for game in site.games:
        shortcut = DIST / game.slug / "index.html"
        if not shortcut.exists():
            errors.append(f"/{game.slug}/ 바로가기 페이지 없음")
        else:
            check_html_shell(shortcut, require_meta=False)

    check_expected(site, pages)
    check_extra_apps(site)
    check_hub(site)
    check_genres(site)
    check_game_pages(site)
    check_sitemap(site, pages)
    check_feed()
    check_robots_headers()
    check_verification_files()
    check_search_index(site)
    check_track3(site)
    check_brand_and_locale(site)
    check_data(site)

    print(f"[check] 콘텐츠 페이지 {len(pages)}개 · HTML {len(list(DIST.rglob('*.html')))}개 · "
          f"오류 {len(errors)} · 경고 {len(warnings)}")
    for warning in warnings:
        print(f"  경고: {warning}")
    for error in errors:
        print(f"  오류: {error}", file=sys.stderr)
    return 0 if not errors and not warnings else 1


if __name__ == "__main__":
    raise SystemExit(main())
