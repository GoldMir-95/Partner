#!/usr/bin/env python3
"""OG(공유 미리보기) 대표 이미지 — NEXA 공용 한 장 (1200×630).

    python3 scripts/make_og.py

사이트 빌드에는 필요하지 않습니다. 완성본이 저장소에 들어 있으니,
문구나 색을 바꾸고 싶을 때만 실행하세요. 마크는 scripts/nexa_mark.py 의 좌표를
그대로 가져다 그리므로 헤더 로고·파비콘과 항상 같은 모양입니다.

출력: site/static/img/og-default.png  (base.html·독립 허브·루트 공용 OG 이미지)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    sys.exit("Pillow가 필요합니다:  pip install pillow")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import nexa_mark  # noqa: E402  (심볼 좌표를 한 곳에서 가져옵니다)

OUT = ROOT / "site" / "static" / "img" / "og-default.png"
W, H = 1200, 630

FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKkr-Regular.otf",
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf",
    "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf",
    "/usr/share/fonts/truetype/noto/NotoSansKR-Regular.otf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc",
    "C:/Windows/Fonts/malgun.ttf",
]
FALLBACK_FONTS = [
    "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    "/usr/share/fonts/opentype/unifont/unifont.otf",
]


def find_font() -> str:
    env = (os.environ.get("OG_FONT") or "").strip()
    if env and Path(env).exists():
        return env
    for path in FONT_CANDIDATES + FALLBACK_FONTS:
        if Path(path).exists():
            try:
                # 한글 글리프가 없으면 다음 후보로 (= 네모가 찍히는 일을 막습니다)
                if ImageFont.truetype(path, 24).getbbox("게")[2] > 0:
                    return path
            except Exception:
                continue
    return ""


def font(size: int, bold: bool = False):
    path = find_font()
    if not path:
        return ImageFont.load_default()
    try:
        return ImageFont.truetype(path, size, index=1 if bold and path.endswith(".ttc") else 0)
    except Exception:
        return ImageFont.truetype(path, size)


def main() -> int:
    base = Image.new("RGB", (W, H), (8, 9, 15))
    draw = ImageDraw.Draw(base, "RGBA")

    # 배경 그라데이션
    for y in range(H):
        t = y / H
        r = int(8 + 12 * (1 - t))
        g = int(9 + 4 * (1 - t))
        b = int(15 + 22 * (1 - t))
        draw.line([(0, y), (W, y)], fill=(r, g, b, 255))

    # 세 게임의 색을 각각 글로우로
    for cx, cy, color in ((110, 30, (255, 46, 99)), (W - 130, 90, (76, 201, 240)), (W - 300, H - 40, (52, 211, 153))):
        for i in range(280, 0, -4):
            alpha = int(52 * (1 - i / 280) ** 1.4)
            draw.ellipse([cx - i, cy - i, cx + i, cy + i], fill=color + (alpha,))

    # 그리드
    for x in range(0, W, 64):
        draw.line([(x, 0), (x, H)], fill=(255, 255, 255, 9))
    for y in range(0, H, 64):
        draw.line([(0, y), (W, y)], fill=(255, 255, 255, 9))

    # 상단 라벨
    draw.rectangle([72, 66, 470, 100], fill=(255, 46, 99, 36), outline=(255, 46, 99, 130), width=1)
    draw.text((88, 74), "GAME INFO HUB  ·  KO / EN / ZH-HANT", font=font(17), fill=(255, 130, 160))

    # 브랜드 마크 — 헤더·파비콘과 같은 NEXA 심볼 (scripts/nexa_mark.py)
    img = base.convert("RGBA")
    nexa_mark.draw_mark(img, (68, 130, 92), scale=6)
    base = img.convert("RGB")
    draw = ImageDraw.Draw(base, "RGBA")

    # 메인 타이틀
    draw.text((182, 132), "NEXA", font=font(104, bold=True), fill=(255, 255, 255))
    draw.text((186, 260), "게임 정보 허브 · Game info hub", font=font(34), fill=(200, 207, 224))
    draw.line([(186, 318), (560, 318)], fill=(255, 46, 99, 220), width=4)

    # 게임 칩
    chips = [("LoL 증바람", "26.24", (200, 170, 110)),
             ("POKÉMON CHAMPIONS", "DEC 2026", (255, 203, 5)),
             ("SILVER PALACE", "LIVE", (216, 180, 108)),
             ("ANANTA", "2027", (255, 46, 99))]
    name_font = font(19)
    date_font = font(13)
    x = 74
    for name, date, color in chips:
        name_w = draw.textlength(name, font=name_font)
        date_w = draw.textlength(date, font=date_font)
        width = int(name_w + date_w + 46)
        draw.rounded_rectangle([x, 352, x + width, 398], radius=10, fill=color + (28,), outline=color + (150,))
        draw.text((x + 14, 362), name, font=name_font, fill=(240, 244, 255))
        draw.text((x + width - 14 - date_w, 369), date, font=date_font, fill=color)
        x += width + 12

    # 서브 카피
    draw.text((74, 428), "티어표 · 계산기 · 도감 · 지도", font=font(27), fill=(176, 185, 206))
    draw.text((74, 470), "Tiers, calculators, databases, maps — one address", font=font(21), fill=(120, 130, 155))

    # 하단 메타
    draw.text((74, H - 104), "goldmir-95.github.io   |   static site built from data/registry.json", font=font(20), fill=(255, 209, 102))
    draw.text((74, H - 68), "unofficial fan site — game names and trademarks belong to their respective owners", font=font(17), fill=(111, 120, 145))
    draw.text((74, H - 40), "모든 수치에 출처와 확인일 — 확인되지 않은 값은 비워 둡니다", font=font(17), fill=(111, 120, 145))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    base.save(OUT, "PNG", optimize=True)
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
