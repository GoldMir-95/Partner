#!/usr/bin/env python3
"""GMeta 소식 자동 수집 파이프라인 — 게임별 어댑터 구조.

게임마다 data/games/<slug>/updates.json 을 따로 두고, 그 안의 sources 를 adapter 로 실행합니다.
새 게임을 붙일 때 코드는 건드리지 않습니다. updates.json 만 만드세요.

    python3 scripts/fetch_updates.py                 # updates.json 이 있는 모든 게임
    python3 scripts/fetch_updates.py --game ananta   # 한 게임만
    python3 scripts/fetch_updates.py --dry-run --verbose
    python3 scripts/fetch_updates.py --source steam_news

adapter 목록
    steam_news    : Steam 뉴스 API (sources[].url 에 appid 포함 주소)
    official_site : 공식 사이트 뉴스 링크 파싱 (sources[].url)

원칙
    - 어떤 이유로든 기존 파일을 깨뜨리지 않습니다(임시 파일 → 원자적 교체).
    - 소스 하나가 실패해도 나머지 소스·나머지 게임은 계속합니다.
    - 변경이 없으면 해당 updates.json 을 건드리지 않습니다(불필요한 커밋 방지).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
REGISTRY = DATA / "registry.json"
REPORTS = ROOT / "reports"
DIFFS = REPORTS / "diffs"
ORIGIN = json.loads((ROOT / "config.json").read_text(encoding="utf-8")).get("site_origin", "https://gmeta.pages.dev")
USER_AGENT = f"gmeta-hub-bot/1.0 (+{ORIGIN})"
MAX_ITEMS = 80
RETRIES = 3


def log(message: str, *, error: bool = False) -> None:
    print(f"[fetch] {message}", file=sys.stderr if error else sys.stdout)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def clean_text(value: str, limit: int = 600) -> str:
    if not value:
        return ""
    text = re.sub(r"<br\s*/?>", " ", value, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit].rstrip()


def safe_url(url: str) -> str:
    if not url:
        return ""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return ""
    return url


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #
def http_get(url: str, timeout: int) -> bytes:
    last_error = None
    for attempt in range(1, RETRIES + 1):
        try:
            request = urllib.request.Request(url, headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json, text/html;q=0.9, */*;q=0.8",
                "Accept-Language": "en,ko;q=0.8",
            })
            with urllib.request.urlopen(request, timeout=timeout) as response:
                if response.status >= 400:
                    raise urllib.error.HTTPError(url, response.status, "HTTP error", response.headers, None)
                return response.read()
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < RETRIES:
                wait = 2 ** attempt
                log(f"재시도 {attempt}/{RETRIES - 1} — {url} ({exc}) · {wait}s 대기", error=True)
                time.sleep(wait)
    raise RuntimeError(f"요청 실패: {url} ({last_error})")


# --------------------------------------------------------------------------- #
# 어댑터
# --------------------------------------------------------------------------- #
def fetch_steam(source: dict, timeout: int) -> list[dict]:
    payload = json.loads(http_get(source["url"], timeout).decode("utf-8", "replace"))
    appnews = payload.get("appnews") or {}
    items = []
    for raw in appnews.get("newsitems", []) or []:
        gid = str(raw.get("gid") or "").strip()
        title = clean_text(raw.get("title", ""), 300)
        url = safe_url(raw.get("url", ""))
        if not gid or not title or not url:
            continue
        published = None
        if isinstance(raw.get("date"), (int, float)):
            published = datetime.fromtimestamp(int(raw["date"]), tz=timezone.utc)
        items.append({
            "source": source["id"],
            "source_id": gid,
            "type": classify(title + " " + clean_text(raw.get("contents", ""), 200)),
            "lang": guess_lang(title),
            "published_at": iso(published) if published else "",
            "url": url,
            "title": title,
            "summary_en": clean_text(raw.get("contents", ""), 400),
            "source_label": raw.get("feedlabel") or "Steam",
        })
    return items


class NewsLinkParser(HTMLParser):
    """공식 사이트의 뉴스 링크를 (url, 제목)으로 모읍니다."""

    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
            "meta", "param", "source", "track", "wbr"}

    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.links: list[tuple[str, str]] = []
        self._anchor: dict | None = None
        self._depth = 0

    def _flush(self) -> None:
        if not self._anchor:
            return
        title = clean_text(" ".join(self._anchor["title"]), 300)
        if not title:
            title = clean_text(" ".join(self._anchor["fallback"]), 200)
            title = re.split(r"(?<=[.!?])\s", title)[0][:160]
        if title and len(title) > 3:
            self.links.append((self._anchor["href"], title))
        self._anchor = None
        self._depth = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "a":
            self._flush()
            href = attributes.get("href") or ""
            if "/news/" in href:
                self._anchor = {
                    "href": urllib.parse.urljoin(self.base_url, href),
                    "title": [], "fallback": [], "title_depth": None, "title_done": False,
                }
            return
        if not self._anchor or tag in self.VOID:
            return
        self._depth += 1
        classes = attributes.get("class") or ""
        if self._anchor["title_depth"] is None and "title" in classes:
            self._anchor["title_depth"] = self._depth

    def handle_data(self, data):
        if not self._anchor:
            return
        anchor = self._anchor
        if anchor["title_depth"] is not None and not anchor["title_done"] and self._depth == anchor["title_depth"]:
            anchor["title"].append(data)
        else:
            anchor["fallback"].append(data)

    def handle_endtag(self, tag):
        if tag == "a":
            self._flush()
            return
        if not self._anchor or tag in self.VOID:
            return
        if self._anchor["title_depth"] == self._depth:
            self._anchor["title_done"] = True
        self._depth = max(0, self._depth - 1)


def fetch_official_site(source: dict, timeout: int) -> list[dict]:
    body = http_get(source["url"], timeout).decode("utf-8", "replace")
    parser = NewsLinkParser(source["url"])
    parser.feed(body)
    seen, items = set(), []
    for url, title in parser.links:
        url = safe_url(url)
        if not url or url in seen:
            continue
        seen.add(url)
        slug = url.rstrip("/").rsplit("/", 1)[-1].replace(".html", "")
        match = re.search(r"/(\d{8})/", url)
        published = ""
        if match:
            try:
                published = iso(datetime.strptime(match.group(1), "%Y%m%d").replace(tzinfo=timezone.utc))
            except ValueError:
                published = ""
        items.append({
            "source": source["id"],
            "source_id": slug or url,
            "type": classify(title),
            "lang": guess_lang(title),
            "published_at": published,
            "url": url,
            "title": title,
            "summary_en": "",
            "source_label": source.get("label", urllib.parse.urlparse(source["url"]).netloc),
        })
    return items


ADAPTERS = {"steam_news": fetch_steam, "official_site": fetch_official_site}


def classify(text: str) -> str:
    lowered = text.lower()
    if any(token in lowered for token in ("patch", "hotfix", "update notes", "패치", "更新")):
        return "patch"
    if any(token in lowered for token in ("maintenance", "notice", "점검", "公告", "お知らせ")):
        return "notice"
    return "news"


def guess_lang(text: str) -> str:
    if re.search(r"[\uac00-\ud7af]", text):
        return "ko"
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"
    if re.search(r"[\u0400-\u04ff]", text):
        return "ru"
    return "en"


# --------------------------------------------------------------------------- #
# 병합
# --------------------------------------------------------------------------- #
def merge(existing: list[dict], incoming: list[dict], stamp: str) -> tuple[list[dict], dict]:
    by_id = {item["id"]: item for item in existing if item.get("id")}
    added, updated = [], []

    for raw in incoming:
        item_id = f"{raw['source']}:{raw['source_id']}"
        current = by_id.get(item_id)
        if current is None:
            record = {
                "id": item_id,
                "source": raw["source"],
                "source_id": raw["source_id"],
                "type": raw["type"],
                "lang": raw["lang"],
                "published_at": raw["published_at"],
                "first_seen_at": stamp,
                "url": raw["url"],
                "title": raw["title"],
                "display_title": {"en": raw["title"]},
                "summary": ({"en": raw["summary_en"]} if raw.get("summary_en") else {}),
                "source_label": raw.get("source_label", ""),
                "auto": True,
            }
            by_id[item_id] = record
            added.append(record)
            continue

        changed_fields = []
        for field, value in (("title", raw["title"]), ("url", raw["url"]),
                             ("type", raw["type"]), ("published_at", raw["published_at"])):
            if value and current.get(field) != value:
                current[field] = value
                changed_fields.append(field)
        if changed_fields:
            updated.append({"id": item_id, "fields": changed_fields})
        current["auto"] = True
        current.setdefault("display_title", {"en": raw["title"]})
        current["display_title"].setdefault("en", raw["title"])
        if raw.get("summary_en") and not (current.get("summary") or {}).get("en"):
            current.setdefault("summary", {})["en"] = raw["summary_en"]

    items = sorted(by_id.values(),
                   key=lambda item: (item.get("published_at") or "", item.get("first_seen_at") or ""),
                   reverse=True)
    if len(items) > MAX_ITEMS:
        auto_items = [i for i in items if i.get("auto")]
        keep = {i["id"] for i in items if not i.get("auto")}
        for item in auto_items[: max(0, MAX_ITEMS - len(keep))]:
            keep.add(item["id"])
        items = [i for i in items if i["id"] in keep]

    diff = {
        "generated_at": stamp,
        "added": [{"id": i["id"], "title": i["title"], "url": i["url"],
                   "published_at": i.get("published_at", "")} for i in added],
        "updated": updated,
        "counts": {"before": len(existing), "after": len(items), "added": len(added), "updated": len(updated)},
    }
    return items, diff


def write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


# --------------------------------------------------------------------------- #
# 실행
# --------------------------------------------------------------------------- #
def game_dirs(args) -> list[Path]:
    """updates.json 을 가진 게임 폴더 목록."""
    if args.game:
        dirs = [GAMES_DIR / slug for slug in args.game]
        missing = [str(d) for d in dirs if not (d / "updates.json").exists()]
        if missing:
            log(f"updates.json 이 없는 게임: {', '.join(missing)}", error=True)
        return [d for d in dirs if (d / "updates.json").exists()]
    if not REGISTRY.exists():
        return []
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    dirs = []
    for game in registry.get("games", []):
        path = ROOT / game.get("data_dir", f"data/games/{game['slug']}")
        if (path / "updates.json").exists():
            dirs.append(path)
    return dirs


GAMES_DIR = DATA / "games"


def run_game(directory: Path, args, stamp: str) -> dict:
    slug = directory.name
    updates_path = directory / "updates.json"
    try:
        payload = json.loads(updates_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        log(f"{slug}: updates.json 파싱 실패 — 덮어쓰지 않고 건너뜁니다: {exc}", error=True)
        return {"slug": slug, "ok": False, "result": "invalid_json", "error": str(exc)[:300]}

    sources = [s for s in payload.get("sources", []) if s.get("enabled", True)]
    if args.source:
        sources = [s for s in sources if s["id"] in args.source]
    if not sources:
        log(f"{slug}: 실행할 소스가 없습니다 — 건너뜁니다")
        return {"slug": slug, "ok": True, "result": "no_sources", "sources": []}

    collected: list[dict] = []
    statuses = []
    for source in sources:
        adapter_name = source.get("adapter") or source["id"]
        adapter = ADAPTERS.get(adapter_name)
        if not adapter:
            log(f"{slug}: 알 수 없는 adapter {adapter_name!r} — 건너뜁니다", error=True)
            statuses.append({"id": source["id"], "adapter": adapter_name, "ok": False,
                             "error": "unknown adapter"})
            continue
        try:
            items = adapter(source, args.timeout)
            collected.extend(items)
            statuses.append({"id": source["id"], "adapter": adapter_name, "ok": True, "items": len(items)})
            log(f"{slug} · {source['id']}: {len(items)}건")
        except Exception as exc:  # 소스 하나의 실패가 전체를 멈추지 않게
            statuses.append({"id": source["id"], "adapter": adapter_name, "ok": False, "error": str(exc)[:300]})
            log(f"{slug} · {source['id']} 실패 — {exc}", error=True)

    if not any(s.get("ok") for s in statuses):
        log(f"{slug}: 모든 소스가 실패했습니다. 데이터를 건드리지 않습니다.", error=True)
        return {"slug": slug, "ok": False, "result": "all_sources_failed", "sources": statuses}

    existing = payload.get("items", [])
    items, diff = merge(existing, collected, stamp)
    changed = bool(diff["added"] or diff["updated"])
    diff["sources"] = statuses
    diff["game"] = slug
    log(f"{slug}: 변경 {'있음' if changed else '없음'} — 신규 {diff['counts']['added']}건, "
        f"갱신 {diff['counts']['updated']}건, 전체 {diff['counts']['after']}건")

    if args.verbose and diff["added"]:
        for item in diff["added"]:
            log(f"  + {item['published_at'][:10]} {item['title'][:90]}")

    if not args.dry_run and changed:
        payload["items"] = items
        payload["updated_at"] = stamp
        payload["last_run"] = {
            "started_at": stamp,
            "finished_at": iso(now_utc()),
            "result": "changed",
            "sources": statuses,
        }
        write_atomic(updates_path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        diff_path = DIFFS / f"{slug}-{stamp.replace(':', '').replace('-', '')}.json"
        write_atomic(diff_path, json.dumps(diff, ensure_ascii=False, indent=2) + "\n")
        log(f"{slug}: diff 저장 — {diff_path.relative_to(ROOT)}")

    return {"slug": slug, "ok": True, "result": "changed" if changed else "no_change",
            "counts": diff["counts"], "sources": statuses}


def main() -> int:
    parser = argparse.ArgumentParser(description="GMeta 게임별 소식 수집·diff 파이프라인")
    parser.add_argument("--game", action="append", default=None, help="게임 slug (여러 번 지정 가능)")
    parser.add_argument("--dry-run", action="store_true", help="파일을 쓰지 않고 결과만 출력")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--source", action="append", default=None, help="특정 소스 id만 실행")
    args = parser.parse_args()

    started = now_utc()
    stamp = iso(started)

    dirs = game_dirs(args)
    if not dirs:
        log("실행할 게임이 없습니다. data/games/<slug>/updates.json 을 먼저 만드세요.", error=True)
        return 2

    results = [run_game(directory, args, stamp) for directory in dirs]
    changed = [r["slug"] for r in results if r.get("result") == "changed"]
    failed = [r["slug"] for r in results if not r.get("ok")]

    if not args.dry_run:
        write_atomic(REPORTS / "last_run.json", json.dumps({
            "started_at": stamp,
            "finished_at": iso(now_utc()),
            "result": "changed" if changed else "no_change",
            "changed_games": changed,
            "failed_games": failed,
            "games": results,
        }, ensure_ascii=False, indent=2))

    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as fh:
            fh.write(f"changed={'true' if changed else 'false'}\n")
            fh.write(f"changed_games={','.join(changed)}\n")
            fh.write(f"failed_games={','.join(failed)}\n")

    if failed:
        log(f"일부 게임 수집 실패: {', '.join(failed)}", error=True)
        return 1
    log(f"완료 — 변경 {len(changed)}개 게임" + (f" ({', '.join(changed)})" if changed else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
