"""site/extra/lol/index.html 재조립 (일회성).

기존 파일의 head(+기본 CSS)는 그대로 두고, </style> 앞에 QA 대응 CSS를 넣은 뒤
새 body(lol_body.new.html)와 새 데이터(lol-data.new.json)를 붙인다.
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent
HTML = ROOT / "site" / "extra" / "lol" / "index.html"
BODY = ROOT / "lol_body.new.html"
CSS = ROOT / "lol_add.css"
DATA = ROOT / "lol-data.new.json"

orig = HTML.read_text(encoding="utf-8")
marker = "</style>\n<link rel=\"stylesheet\" href=\"{{BASE}}/assets/css/nexa-chrome.css"
if marker not in orig:
    raise SystemExit("head 경계를 찾지 못했습니다")
head = orig.split(marker)[0]
head = head.rstrip() + "\n" + CSS.read_text(encoding="utf-8") + "\n</style>\n<link rel=\"stylesheet\" href=\"{{BASE}}/assets/css/nexa-chrome.css?v={{BUILD_ID}}\">\n</head>\n"

body = BODY.read_text(encoding="utf-8")
data = DATA.read_text(encoding="utf-8").strip()
body = body.replace("__LOL_DATA__", data)
if "__LOL_DATA__" in body:
    raise SystemExit("데이터 치환 실패")

out = head + body
HTML.write_text(out, encoding="utf-8")
print("written", HTML, len(out), "bytes")
print("script tag count", out.count("<script"), "style tags", out.count("<style"))
