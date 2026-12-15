#!/usr/bin/env python3
"""NEXA 심볼 — 한 벌의 좌표로 SVG·파비콘·OG 마크를 그립니다.

    python3 scripts/nexa_mark.py            # site/static/img/nexa-mark.svg · favicon.svg 다시 쓰기
    python3 scripts/nexa_mark.py --preview  # 확인용 PNG(64·128·256px)를 reports/ 에 남기기

이 파일이 심볼의 유일한 정의입니다. scripts/make_og.py 도 여기서 같은 좌표를 가져가
OG 대표 이미지 안의 마크를 그리므로, 헤더 로고 · 파비콘 · 공유 이미지가 어긋나지 않습니다.

디자인
  · 판(plate): 위 오른쪽 모서리를 45°로 잘라 낸 둥근 사각형 — '다음 화면으로 넘어가는 카드'를 닮은 형태.
  · 심볼(N): 세로획 두 개와 대각획 하나. 획 두께를 같게 두고 마이터로 꺾어 기하학적인 인상을 남깁니다.
  · 색: NEXA 기본 강조색(#ff2e63) → 보라(#a78bfa) → 시안(#4cc9f0) 그라데이션.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "site" / "static" / "img"

# ---- 기하 (viewBox 64×64 기준) -------------------------------------------- #
VIEW = 64.0
PLATE_INSET = 1.0                 # 판 바깥 여백
PLATE_R = 14.0                    # 둥근 모서리 반지름
PLATE_CHAMFER = 17.0              # 위 오른쪽 45° 컷 길이
N_LEFT, N_RIGHT = 20.0, 44.0      # N 세로획 중심선
N_TOP, N_BOTTOM = 15.5, 48.5      # N 위·아래 끝
N_STROKE = 7.0                    # 획 두께

# 그라데이션 — 판 테두리와 N 이 같은 방향을 씁니다.
STOPS = ((0.0, (0xFF, 0x3D, 0x6E)), (0.52, (0xB3, 0x8B, 0xFA)), (1.0, (0x4C, 0xC9, 0xF0)))
GRAD_FROM = (17.0, 13.0)
GRAD_TO = (47.0, 51.0)


def _lerp(a, b, t):
    return a + (b - a) * t


def sample_stops(t: float) -> tuple[int, int, int]:
    """0~1 위치의 그라데이션 색."""
    t = min(1.0, max(0.0, t))
    for index in range(len(STOPS) - 1):
        t0, c0 = STOPS[index]
        t1, c1 = STOPS[index + 1]
        if t <= t1:
            k = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return tuple(int(round(_lerp(c0[i], c1[i], k))) for i in range(3))
    return STOPS[-1][1]


def gradient_t(point: tuple[float, float]) -> float:
    """점이 그라데이션 축에서 몇 % 위치인지."""
    dx = GRAD_TO[0] - GRAD_FROM[0]
    dy = GRAD_TO[1] - GRAD_FROM[1]
    den = dx * dx + dy * dy
    return min(1.0, max(0.0, ((point[0] - GRAD_FROM[0]) * dx + (point[1] - GRAD_FROM[1]) * dy) / den))


def hex_color(t: float) -> str:
    return "#%02x%02x%02x" % sample_stops(t)


# ---- 판(plate) 외곽선 ------------------------------------------------------ #
def plate_outline(inset: float = PLATE_INSET, radius: float = PLATE_R,
                  chamfer: float = PLATE_CHAMFER, arc_steps: int = 14) -> list[tuple[float, float]]:
    """둥근 사각형에서 위 오른쪽 모서리만 45°로 잘라 낸 외곽선 점 목록 (시계 방향)."""
    lo, hi = inset, VIEW - inset
    r = radius
    mid = hi - chamfer          # 컷이 시작하는 위쪽 x
    cut_y = lo + chamfer        # 컷이 끝나는 오른쪽 y
    points: list[tuple[float, float]] = []

    def arc(cx: float, cy: float, start: float, end: float) -> None:
        for step in range(arc_steps + 1):
            angle = start + (end - start) * step / arc_steps
            points.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))

    points.append((lo + r, lo))                       # 위쪽 변 시작
    points.append((mid, lo))                          # 컷 시작
    points.append((hi, cut_y))                        # 45° 컷
    points.append((hi, hi - r))                       # 오른쪽 변
    arc(hi - r, hi - r, 0.0, math.pi / 2)             # 아래 오른쪽
    points.append((lo + r, hi))                       # 아래쪽 변
    arc(lo + r, hi - r, math.pi / 2, math.pi)         # 아래 왼쪽
    points.append((lo, lo + r))                       # 왼쪽 변
    arc(lo + r, lo + r, math.pi, 1.5 * math.pi)       # 위 왼쪽
    return points


def plate_path(inset: float = PLATE_INSET, radius: float = PLATE_R,
               chamfer: float = PLATE_CHAMFER) -> str:
    """SVG path — plate_outline 과 같은 형태를 호 명령으로 적습니다."""
    lo, hi = inset, VIEW - inset
    r = radius
    mid = hi - chamfer
    cut_y = lo + chamfer
    return (f"M{_n(lo + r)} {_n(lo)}"
            f"H{_n(mid)}L{_n(hi)} {_n(cut_y)}"
            f"V{_n(hi - r)}"
            f"A{_n(r)} {_n(r)} 0 0 1 {_n(hi - r)} {_n(hi)}"
            f"H{_n(lo + r)}"
            f"A{_n(r)} {_n(r)} 0 0 1 {_n(lo)} {_n(hi - r)}"
            f"V{_n(lo + r)}"
            f"A{_n(r)} {_n(r)} 0 0 1 {_n(lo + r)} {_n(lo)}Z")


def _n(value: float) -> str:
    return ("%.2f" % value).rstrip("0").rstrip(".")


# ---- N 심볼 외곽선 --------------------------------------------------------- #
def _clip_polygon(points, box):
    """Sutherland–Hodgman — 마이터로 삐져나온 뾰족한 끝을 N 상자에 맞춰 자릅니다."""
    x0, y0, x1, y1 = box

    def clip(poly, inside, cross):
        out = []
        count = len(poly)
        for index in range(count):
            cur = poly[index]
            prev = poly[index - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(cross(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(cross(prev, cur))
        return out

    def cut_x(edge):
        def cross(a, b):
            t = (edge - a[0]) / (b[0] - a[0])
            return (edge, a[1] + (b[1] - a[1]) * t)
        return cross

    def cut_y(edge):
        def cross(a, b):
            t = (edge - a[1]) / (b[1] - a[1])
            return (a[0] + (b[0] - a[0]) * t, edge)
        return cross

    poly = list(points)
    poly = clip(poly, lambda p: p[0] >= x0, cut_x(x0))
    poly = clip(poly, lambda p: p[0] <= x1, cut_x(x1))
    poly = clip(poly, lambda p: p[1] >= y0, cut_y(y0))
    poly = clip(poly, lambda p: p[1] <= y1, cut_y(y1))
    return poly


def n_shapes(stroke: float = N_STROKE) -> list[list[tuple[float, float]]]:
    """N 을 이루는 세 덩어리 — 세로획 둘과 대각획 하나.

    획을 따로 두고 합집합으로 그리면 꺾인 곳의 마이터가 삐져나오지 않습니다.
    대각획이 위·아래 변 밖으로 나가는 부분은 N 상자에 맞춰 잘라, 글자 실루엣을 반듯하게 둡니다.
    """
    half = stroke / 2.0
    top = (N_LEFT, N_TOP)
    bottom = (N_RIGHT, N_BOTTOM)
    box = (N_LEFT - half, N_TOP, N_RIGHT + half, N_BOTTOM)

    left_stem = [(N_LEFT - half, N_TOP), (N_LEFT + half, N_TOP),
                 (N_LEFT + half, N_BOTTOM), (N_LEFT - half, N_BOTTOM)]
    right_stem = [(N_RIGHT - half, N_TOP), (N_RIGHT + half, N_TOP),
                  (N_RIGHT + half, N_BOTTOM), (N_RIGHT - half, N_BOTTOM)]

    dx, dy = bottom[0] - top[0], bottom[1] - top[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * half, dx / length * half
    diagonal = [(top[0] - nx, top[1] - ny), (top[0] + nx, top[1] + ny),
                (bottom[0] + nx, bottom[1] + ny), (bottom[0] - nx, bottom[1] - ny)]

    shapes = []
    for shape in (left_stem, right_stem, diagonal):
        clipped = _clip_polygon(shape, box)
        if len(clipped) >= 3:
            shapes.append(clipped)
    return shapes


# ---- SVG ------------------------------------------------------------------ #
def svg_text(*, title: str = "NEXA") -> str:
    glyphs = "\n".join(
        f'  <polygon points="{" ".join(f"{_n(x)},{_n(y)}" for x, y in shape)}" fill="url(#nx-mark)"/>'
        for shape in n_shapes()
    )
    stops = "\n".join(
        f'      <stop offset="{t:g}" stop-color="{("#%02x%02x%02x" % color)}"/>' for t, color in STOPS
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_n(VIEW)} {_n(VIEW)}" role="img" aria-label="{title}">
  <title>{title}</title>
  <defs>
    <linearGradient id="nx-mark" x1="{_n(GRAD_FROM[0])}" y1="{_n(GRAD_FROM[1])}" x2="{_n(GRAD_TO[0])}" y2="{_n(GRAD_TO[1])}" gradientUnits="userSpaceOnUse">
{stops}
    </linearGradient>
    <linearGradient id="nx-plate" x1="0" y1="0" x2="0" y2="{_n(VIEW)}" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#171a26"/>
      <stop offset="1" stop-color="#08090f"/>
    </linearGradient>
  </defs>
  <path d="{plate_path()}" fill="url(#nx-plate)" stroke="url(#nx-mark)" stroke-opacity=".72" stroke-width="1.6"/>
{glyphs}
</svg>
"""


# ---- Pillow (OG 이미지용) -------------------------------------------------- #
def draw_mark(base, box, *, scale: int = 4, inset: float = PLATE_INSET, radius: float = PLATE_R,
              chamfer: float = PLATE_CHAMFER, ring: bool = True):
    """base(PIL Image) 의 box=(x, y, size) 자리에 마크를 그립니다.

    box 의 size 는 64(viewBox) 기준이 아니라 결과 픽셀 크기입니다.
    inset·radius·chamfer 를 바꾸면 꽉 채운 타일(iOS 홈 아이콘)도 같은 좌표로 그립니다.
    """
    from PIL import Image, ImageDraw  # Pillow 는 OG·아이콘을 만들 때만 필요합니다.

    x, y, size = box
    px = size * scale
    k = px / VIEW

    def scaled(points):
        return [(p[0] * k, p[1] * k) for p in points]

    plate = scaled(plate_outline(inset=inset, radius=radius, chamfer=chamfer))
    glyphs = [scaled(shape) for shape in n_shapes()]
    ring_width = max(1, int(round(1.6 * k)))

    # 판·심볼을 각각 그라데이션으로 채우기 위한 마스크
    plate_mask = Image.new("L", (px, px), 0)
    ImageDraw.Draw(plate_mask).polygon([(round(a), round(b)) for a, b in plate], fill=255)
    glyph_mask = Image.new("L", (px, px), 0)
    glyph_draw = ImageDraw.Draw(glyph_mask)
    for shape in glyphs:
        glyph_draw.polygon([(round(a), round(b)) for a, b in shape], fill=255)

    # 판 색 — 위에서 아래로 살짝 밝아지는 어두운 남색
    top, bottom = (0x17, 0x1a, 0x26), (0x08, 0x09, 0x0f)
    plate_fill = Image.new("RGB", (px, px))
    draw = ImageDraw.Draw(plate_fill)
    for row in range(px):
        t = row / max(1, px - 1)
        draw.line([(0, row), (px, row)],
                  fill=tuple(int(round(_lerp(top[i], bottom[i], t))) for i in range(3)))

    # 심볼 색 — STOPS 방향 그라데이션
    glyph_fill = Image.new("RGB", (px, px))
    draw = ImageDraw.Draw(glyph_fill)
    for row in range(px):
        for col in range(0, px, 1):
            t = gradient_t((col / k, row / k))
            draw.point((col, row), fill=sample_stops(t))

    layer = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    layer.paste(plate_fill, (0, 0), plate_mask)
    layer.paste(glyph_fill, (0, 0), glyph_mask)

    # 테두리 — 판 외곽선을 따라 그라데이션 색으로
    if ring:
        ring_layer = Image.new("RGBA", (px, px), (0, 0, 0, 0))
        ring_draw = ImageDraw.Draw(ring_layer)
        for index in range(len(plate)):
            a = plate[index]
            b = plate[(index + 1) % len(plate)]
            mid = ((a[0] + b[0]) / 2 / k, (a[1] + b[1]) / 2 / k)
            color = sample_stops(gradient_t(mid))
            ring_draw.line([(round(a[0]), round(a[1])), (round(b[0]), round(b[1]))],
                           fill=color + (184,), width=ring_width)
        layer = Image.alpha_composite(ring_layer, layer)

    last = layer.resize((size, size), Image.LANCZOS)
    base.alpha_composite(last, (x, y)) if base.mode == "RGBA" else base.paste(last, (x, y), last)
    return base


def write_assets() -> list[Path]:
    IMG.mkdir(parents=True, exist_ok=True)
    text = svg_text()
    written = []
    for name in ("nexa-mark.svg", "favicon.svg"):
        path = IMG / name
        path.write_text(text, encoding="utf-8")
        written.append(path)
    written.append(write_touch_icon())
    return written


def write_touch_icon() -> Path:
    """iOS 홈 화면 아이콘 — 테두리 없이 꽉 채운 판(iOS 가 모서리를 직접 둥글립니다)."""
    from PIL import Image

    size = 180
    icon = Image.new("RGBA", (size, size), (0x08, 0x09, 0x0F, 255))
    draw_mark(icon, (0, 0, size), scale=4, inset=0.0, radius=0.0, chamfer=22.0, ring=False)
    path = IMG / "apple-touch-icon.png"
    icon.convert("RGB").save(path, "PNG", optimize=True)
    return path


def preview(out_dir: Path) -> list[Path]:
    from PIL import Image

    out_dir.mkdir(parents=True, exist_ok=True)
    made = []
    for size in (256, 128, 32, 16):
        canvas = Image.new("RGBA", (size + 16, size + 16), (0x08, 0x09, 0x0f, 255))
        draw_mark(canvas, (8, 8, size))
        path = out_dir / f"nexa-mark-{size}.png"
        canvas.save(path)
        made.append(path)
    # 16px 는 실제 크기로 보기 어려우니 확대본도 남깁니다
    small = Image.open(made[-1])
    small.resize((small.width * 8, small.height * 8), Image.NEAREST).save(out_dir / "nexa-mark-16-zoom.png")
    made.append(out_dir / "nexa-mark-16-zoom.png")
    return made


def main() -> int:
    parser = argparse.ArgumentParser(description="NEXA 심볼 SVG 생성")
    parser.add_argument("--preview", action="store_true", help="확인용 PNG 를 reports/ 에 남깁니다")
    args = parser.parse_args()
    for path in write_assets():
        print(f"[mark] wrote {path.relative_to(ROOT)}")
    if args.preview:
        for path in preview(ROOT / "reports" / "mark-preview"):
            print(f"[mark] preview {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
