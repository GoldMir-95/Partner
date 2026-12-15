#!/usr/bin/env python3
"""가이드 JSON의 한국어 문자열을 Gemini로 en / zh-Hant 번역해 채웁니다.

    python3 scripts/translate_guides.py data/guides/foo.json [...]

- {"ko": "..."} 형태의 모든 값을 모아 한 번에 번역하고, 같은 자리에 en·zh-Hant를 더합니다.
- 이미 en·zh-Hant가 있는 값은 건드리지 않습니다.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3-flash-preview")
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
BATCH_CHARS = 2200
MAX_ITEMS = 20

SYSTEM = (
    "You are a senior Korean-to-English and Korean-to-Traditional-Chinese localizer "
    "for a game information site. Translate faithfully and concisely, in the site's "
    "plain editorial voice (no marketing hype). Keep numbers, dates, prices, product "
    "names, platform names and proper nouns exactly; use official English names for "
    "games and characters, and Taiwan/Hong Kong Traditional Chinese (zh-Hant) wording "
    "with official Chinese game terms where they exist. Do not add or drop facts."
)


def collect(node, path=()):
    out = []
    if isinstance(node, dict):
        if "ko" in node and isinstance(node["ko"], str) and node["ko"].strip():
            out.append((path, node["ko"]))
        for key, value in node.items():
            if key in ("ko", "en", "zh-Hant"):
                continue
            out.extend(collect(value, path + (key,)))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            out.extend(collect(value, path + (index,)))
    return out


def get(node, path):
    for step in path:
        node = node[step]
    return node


def normalize_result(result, size: int) -> dict:
    """모델이 돌려준 JSON을 {index: {"en":…, "zh-Hant":…}} 로 평탄화합니다.

    모델은 같은 내용을 {index: {...}} · [ {...} ] · [ {index: {...}} ] 등으로
    제각각 감싸서 돌려주므로, en·zh-Hant를 가진 객체를 모두 찾아 키와 함께 모읍니다.
    """
    flat: dict[str, dict] = {}

    def rec(node, key):
        if isinstance(node, dict) and "en" in node and "zh-Hant" in node:
            flat[str(key)] = node
            return
        if isinstance(node, dict):
            for child_key, child in node.items():
                rec(child, child_key)
        elif isinstance(node, list):
            for index, child in enumerate(node):
                rec(child, index)

    rec(result, None)
    if size and "0" not in flat and all(str(i) in flat for i in range(1, size + 1)):
        return {str(i - 1): flat[str(i)] for i in range(1, size + 1)}
    if size and not all(str(i) in flat for i in range(size)) and len(flat) == size:
        ordered = [flat[key] for key in flat]
        return {str(i): ordered[i] for i in range(size)}
    return flat


def call_gemini(payload: dict, retries: int = 4) -> dict:
    key = os.environ["GEMINI_API_KEY"]
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps(payload, ensure_ascii=False)}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    last = ""
    for attempt in range(retries):
        req = urllib.request.Request(
            API.format(model=MODEL, key=key), data=data,
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=240) as response:
                raw = json.load(response)
            text = raw["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        except urllib.error.HTTPError as exc:
            last = f"{exc.code} {exc.read().decode('utf-8')[:200]}"
        except (TimeoutError, urllib.error.URLError) as exc:
            last = f"timeout {exc}"
        except (json.JSONDecodeError, KeyError) as exc:
            last = f"parse {exc}"
        time.sleep(4 * (attempt + 1))
    raise SystemExit(f"Gemini 호출 실패: {last}")


def main(paths: list[str]) -> int:
    for path_str in paths:
        path = Path(path_str)
        data = json.loads(path.read_text(encoding="utf-8"))
        items = [(p, t) for p, t in collect(data) if not (isinstance(get(data, p), dict) and get(data, p).get("en"))]
        print(f"[{path.name}] 번역 대상 {len(items)}개")
        batch: list[tuple[tuple, str]] = []
        size = 0
        done = 0
        def flush(batch):
            nonlocal done
            if not batch:
                return
            payload = {str(index): {"ko": text} for index, (_p, text) in enumerate(batch)}
            for attempt in range(2):
                result = call_gemini(payload)
                normalized = normalize_result(result, len(batch))
                if all(str(i) in normalized for i in range(len(batch))):
                    break
                if attempt == 1 and len(batch) > 1:
                    middle = len(batch) // 2
                    flush(batch[:middle])
                    flush(batch[middle:])
                    return
                if attempt == 1:
                    print("  ! 응답 형태:", type(result).__name__, str(result)[:300])
                    raise SystemExit(f"번역 실패: {batch[0][0]}")
            for index, (p, _text) in enumerate(batch):
                entry = get(data, p)
                got = normalized.get(str(index)) or {}
                en = (got.get("en") or "").strip()
                zh = (got.get("zh-Hant") or "").strip()
                if not en or not zh:
                    raise SystemExit(f"번역 누락: {p} → {got}")
                entry["en"] = en
                entry["zh-Hant"] = zh
            done += len(batch)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"  · {done}/{len(items)}")
        for item in items:
            if (size + len(item[1]) > BATCH_CHARS or len(batch) >= MAX_ITEMS) and batch:
                flush(batch)
                batch, size = [], 0
            batch.append(item)
            size += len(item[1])
        flush(batch)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[{path.name}] 완료")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
