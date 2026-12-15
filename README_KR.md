# NEXA — 멀티게임 정보 플랫폼 (애드센스 대응판)

op.gg처럼 **게임을 하나씩 끼워 넣는** 정적 정보 사이트입니다.
지금은 **아난타(full DB)** 와 **GTA 6**(출시 정보·가이드) 가 열려 있고, **팰월드 모바일 · PUBG: DED.NET** 은 출시 전 정보 페이지만 서 있습니다.
게임을 추가해도 URL·검색·SEO 구조가 깨지지 않도록 처음부터 게임 단위로 나눠 지었습니다.

- 언어: `ko` / `en` / `zh-Hant` (3개)
- 페이지: **75개** = 콘텐츠 24(게임 4 × 언어 3) + 가이드·정책 51(가이드 12편 + 정책 5종, 언어 3)
- 추가 산출물: 언어 바로가기 4 · 루트 · 404 → HTML 83개, sitemap URL 76개
- 배포: **GitHub Pages**(`https://goldmir-95.github.io/Partner/`) — GitHub Actions 의 `deploy-pages` 아티팩트 배포
- 상태: **빌드 · 자체 검사 · JS 테스트 통과** (`오류 0 / 경고 0`)
- 수익화 준비: 애드센스 필수 페이지 4종(소개·문의·개인정보처리방침·이용약관) + 가이드 6편 + `ads.txt` 자동 생성

---

## 1. 배포 — GitHub Pages (main push → 자동)

### ① 로컬에서 빌드·검사

```bash
cd gmeta-hub
python3 scripts/build.py --clean     # dist/ 생성 (config.json 의 site_origin/base_path 사용)
python3 scripts/check_build.py       # 오류 0 / 경고 0 확인
python3 tests/run_js_tests.py        # 선택: quickjs 필요
```

Python 3.10 이상만 있으면 됩니다. `npm install` 은 필요 없습니다.

### ② GitHub에 올리기

```bash
git init && git add . && git commit -m "feat: NEXA multi-game hub"
git branch -M main
git remote add origin https://github.com/GoldMir-95/Partner.git
git push -u origin main
```

### ③ Pages 설정 (한 번만)

저장소 → **Settings → Pages → Build and deployment → Source: GitHub Actions**.
브랜치(deploy from a branch) 방식은 쓰지 않습니다. 예전 `wild-last-stand` 저장소에서 브랜치 배포가 멈춰 있던 문제를 피하려고, 이 저장소는 **`actions/upload-pages-artifact` + `actions/deploy-pages`** 로만 배포합니다.

### ④ 자동 배포 흐름

```
main push ──▶ .github/workflows/deploy-pages.yml
              ├─ 저장소 이름으로 origin/base_path 계산
              │    GoldMir-95/Partner → https://goldmir-95.github.io + /Partner
              ├─ python scripts/build.py --clean --origin … --base-path …
              ├─ python scripts/check_build.py   (오류/경고 0 이 아니면 배포 중단)
              ├─ python tests/run_js_tests.py
              ├─ dist/.nojekyll · index.html · ads.txt · sitemap.xml 확인
              └─ upload-pages-artifact → deploy-pages
```

- 매일 06:00 KST 자동 수집(`auto-update.yml`)이 커밋하면, 그 워크플로 종료를 받아(`workflow_run`) 다시 배포합니다.
  (`GITHUB_TOKEN` 이 만든 커밋은 push 이벤트를 발생시키지 않기 때문에 이 연결이 필요합니다.)
- 주소를 바꾸려면 저장소 **Settings → Secrets and variables → Actions → Variables** 에
  `SITE_ORIGIN`, `SITE_BASE_PATH` 를 넣으면 워크플로가 그 값을 씁니다. (예: 커스텀 도메인이면 origin=도메인, base_path 비움)

### ⑤ 배포 직후 확인

- `/Partner/ko/`, `/Partner/en/`, `/Partner/zh-hant/`
- `/Partner/ko/ananta/characters/` · `/tools/calculator/` · `/map/`
- `/Partner/ko/guides/` · `/Partner/ko/guides/ananta-beginner-guide/`
- `/Partner/ko/about/` · `contact/` · `privacy/` · `terms/`
- `/Partner/robots.txt` · `/sitemap.xml` · `/feed.xml` · `/ads.txt`

---

## 2. 서브패스(`/Partner`)에서 링크가 깨지지 않는 이유

GitHub Pages 프로젝트 페이지는 사이트가 `https://<계정>.github.io/<저장소>/` 아래에 놓입니다.
그래서 모든 내부 주소를 **`config.json` 의 `base_path`** 하나로 만들어 냅니다.

| 항목 | 처리 |
|---|---|
| 내부 링크·자산 | `/Partner/ko/…`, `/Partner/assets/…` 처럼 접두사가 붙습니다 |
| canonical·hreflang·OG | `https://goldmir-95.github.io` + `/Partner/…` (절대 주소) |
| sitemap·robots·feed | 같은 규칙. `robots.txt` 의 `Sitemap:` 도 `/Partner/sitemap.xml` |
| `dist/` 파일 배치 | 접두사를 **떼고** 저장합니다. 아티팩트 루트가 곧 `/Partner/` 이기 때문입니다 |
| 루트 리다이렉트 | `/Partner/` 에서만 언어 페이지로 이동 (`/` 로 오인해 튕기지 않음) |
| `check_build.py` | 내부 링크를 `dist/` 경로로 바꿀 때 접두사를 제거해 실제 파일과 대조 |

덮어쓰기 우선순위: `--base-path` 인자 > `SITE_BASE_PATH` 환경변수 > `config.json` 의 `base_path`.

```bash
# 사용자 사이트( https://<계정>.github.io/ )나 커스텀 도메인으로 옮길 때
python3 scripts/build.py --clean --origin https://example.com --base-path ""
```

---

## 3. 새 가이드 글 추가 — 파일 하나, 코드 수정 없음

`data/guides/<slug>.json` 을 하나 넣고 다시 빌드하면 **세 언어 페이지 + 목록 + 검색 + sitemap + feed** 가 함께 갱신됩니다.

```json
{
  "slug": "ananta-field-notes",
  "game": "ananta",                  // 또는 null (플랫폼 공통 글)
  "published_at": "2026-12-20",
  "updated_at": "2026-12-20",
  "tags": ["beginner", "combat"],
  "title":    { "ko": "…", "en": "…", "zh-Hant": "…" },
  "summary":  { "ko": "…", "en": "…", "zh-Hant": "…" },
  "sections": [
    {
      "id": "first-section",
      "title": { "ko": "…", "en": "…", "zh-Hant": "…" },
      "blocks": [
        { "type": "p",    "text": { "ko": "…", "en": "…", "zh-Hant": "…" } },
        { "type": "h3",   "text": { … } },
        { "type": "note", "text": { … } },
        { "type": "list", "ordered": false, "items": [ { … }, { … } ] },
        { "type": "table",
          "head": [ { … }, { … } ],
          "rows": [ [ { … }, { … } ] ] }
      ]
    }
  ],
  "faq": [ { "q": { … }, "a": { … } } ],
  "sources": [ { "label": "anantagame.com", "url": "https://www.anantagame.com/", "verified_at": "2026-12-15" } ]
}
```

- 블록 타입은 `p` · `h3` · `note` · `list`(=`ul`/`ol`) · `table` 다섯 가지입니다. 원시 HTML 은 받지 않습니다.
- 세 언어가 하나라도 비면 **빌드가 멈추고 어느 파일의 어느 키인지 알려 줍니다.**
- `slug` 는 파일명과 같아야 하고 소문자·숫자·하이픈만 씁니다.
- `sources` 가 비면 경고가 나고 `check_build.py` 가 실패로 처리합니다(오류 0/경고 0 게이트).
- 읽기 시간은 본문 글자 수로 자동 계산합니다.

---

## 4. 정책 페이지 — `data/pages.json`

애드센스 심사에 필요한 네 페이지는 `data/pages.json` 의 `pages` 아래에 있습니다.

| 페이지 | URL | 내용 |
|---|---|---|
| 소개 | `/{lang}/about/` | 사이트 성격, 편집 원칙, 독립성, 언어 정책 |
| 문의 | `/{lang}/contact/` | 문의 주소, 보낼 내용, 도울 수 없는 일, 응답 시간 |
| 개인정보처리방침 | `/{lang}/privacy/` | 수집/비수집 항목, 호스팅 로그, 쿠키·구글 광고 고지와 옵트아웃 링크, 로컬 저장소, 아동, 이용자 권리 |
| 이용약관 | `/{lang}/terms/` | 정보의 성격, 무보증, 지식재산권, 금지 행위, 광고·외부 링크, 책임 한계, 준거법 |

- 본문은 가이드와 같은 블록 형식이라 문단·목록·표를 그대로 씁니다.
- 문장 안의 `{email}` 은 `config.json` 의 `contact_email` 로 치환됩니다. 주소를 바꾸면 네 페이지가 한 번에 바뀝니다.
- 푸터에 다섯 링크(가이드·소개·문의·개인정보·약관)가 **모든 페이지에서 언어별로** 걸립니다.

---

## 5. 애드센스 `ads.txt`

`config.json` 의 `adsense.client` 가 채워지고 `enabled: true` 이면 빌드가 실제 레코드를 만듭니다.

```json
"adsense": { "client": "ca-pub-0000000000000000", "enabled": true }
```

→ `dist/ads.txt`

```
google.com, pub-0000000000000000, DIRECT, f08c47fec0942fa0
```

비어 있으면 안내 주석만 있는 `ads.txt` 가 생성됩니다(승인 전에는 이 상태가 정상).

> **주의**: `ads.txt` 는 **도메인 루트**(`https://goldmir-95.github.io/ads.txt`)에서만 효력이 있습니다.
> 현재 배포지 `/Partner/` 는 하위 경로라 `https://goldmir-95.github.io/Partner/ads.txt` 는 광고 시스템이 읽지 않습니다.
> 애드센스 승인 뒤에는 ① 저장소를 `GoldMir-95.github.io` 로 두어 루트에 배포하거나,
> ② 커스텀 도메인을 붙여 그 루트에 같은 내용을 두는 편이 안전합니다.
> (`config.json` 의 `site_origin`·`base_path` 만 바꾸면 사이트는 그대로 루트 배포로 전환됩니다.)

---

## 6. 새 게임 추가 — 3단계, 코드 수정 없음

### 1단계 · 데이터 폴더 만들기

```bash
mkdir -p data/games/my-game
cp data/games/palworld-mobile/game_meta.json data/games/my-game/game_meta.json
```

`game_meta.json` 에서 `slug`·`titles`(3개 언어)·`status`·`developer`·`card.summary`·`tagline` 을 채웁니다.
**출시 전 게임은 이 파일 하나면 끝**입니다. (팰월드 모바일·DED.NET이 그 예)

### 2단계 · `data/registry.json` 에 한 줄 등록

```json
{
  "slug": "my-game",
  "status": "upcoming",
  "order": 4,
  "modules": ["home"],
  "data_dir": "data/games/my-game",
  "theme": {
    "accent": "#a78bfa",
    "accent_soft": "rgba(167, 139, 250, 0.14)",
    "accent_line": "rgba(167, 139, 250, 0.32)",
    "gradient": "linear-gradient(140deg, #a78bfa, #4c1d95)",
    "mark": "M"
  },
  "search_keywords": ["my game", "마이게임", "개발사명"]
}
```

이 순간 허브 목록·통합 검색·sitemap·hreflang·`/{slug}` 바로가기가 자동으로 생깁니다.

### 3단계 · 데이터가 준비되면 모듈 켜기

```json
"modules": ["home", "characters", "calculator", "map"]
```

| 모듈 | 필요한 파일 | 생성되는 페이지 |
|---|---|---|
| `home` (항상) | `game_meta.json` | `/{lang}/{slug}/` — 출시 전이면 자동으로 "COMING SOON" 안내 페이지 |
| `characters` | `characters.json` | `/{lang}/{slug}/characters/` — 상태 필터·검색·카드 |
| `calculator` | `weapons.json` (없으면 `weapons_sample.json`) | `/{lang}/{slug}/tools/calculator/` — DPS·TTK 계산기 |
| `map` | `locations.json` | `/{lang}/{slug}/map/` — 구역·레이어 필터, 진행률 저장 |

문구를 게임에 맞게 바꾸려면 `data/games/<slug>/i18n.json` 을 추가하세요(선택).
`data/i18n.json`(플랫폼 공통)의 같은 키를 덮어씁니다. 예: `home.title`, `meta.game.home.desc`.

### 4단계 · `data/genres.json` 의 장르 묶음에 넣기

상단 **'전체 게임' 드롭다운**과 홈의 **장르 필터 탭**은 `data/genres.json` 하나만 읽습니다.
장르가 정해지지 않은 게임이 있으면 빌드가 멈추므로, 게임을 등록하면 여기에도 반드시 한 줄 넣습니다.

```json
{ "id": "battle", "games": [{ "slug": "lol" }, { "soon": "tft" }] }
```

- `slug` — 페이지가 있는 게임 (registry 또는 `site/extra/` 의 독립 허브).
- `soon` — 아직 허브가 없는 게임. 아래 `soon` 사전에 `name_key`(=`data/i18n.json` 의 이름 키)·`mark`·`accent` 를 둡니다.
  홈에서는 링크 없는 **"순차 오픈 예정"** 카드로 자리만 잡습니다. 404 링크는 만들지 않습니다.
- 장르 이름·부제는 `genre.<id>` · `genre.<id>.sub` 키로 세 언어를 모두 채웁니다.
- 헤더에 남길 핵심 허브 바로가기는 `nav_quick`(slug + `label_key`)입니다.

마지막으로:

```bash
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
```

> **정식 데이터 전환도 코드 수정 없이**: `weapons_sample.json` 을 `weapons.json` 으로 복사해 실제 수치를 채우면
> 빌더가 자동으로 그 파일을 우선 사용합니다. `sample: false` 로 바꾸면 "샘플" 배지도 사라집니다.

---

## 7. URL 구조

```
/                                         브라우저 언어로 자동 이동
/ko/  /en/  /zh-hant/                     멀티게임 메인 허브 (검색·게임 카드·최신 가이드·로드맵)
/{lang}/ananta/                           게임 랜딩 (D-day 카운트다운·특징·도구·가이드·소식·출처)
/{lang}/ananta/characters/                캐릭터·세력 DB (상태 필터 + 검색)
/{lang}/ananta/tools/calculator/          무기 피해·DPS·TTK 계산기
/{lang}/ananta/map/                       노바시티 지도 허브
/{lang}/palworld-mobile/                  출시 전 안내 (확인된 사실·타임라인·출처)
/{lang}/dednet/                           출시 전 안내
/{lang}/guides/                           가이드 목록
/{lang}/guides/{slug}/                    가이드 글 (6편)
/{lang}/about/  contact/  privacy/  terms/    정책 페이지
/silver-palace/                           실버 팰리스 공략 허브 (독립 앱, 한국어)
/lol/                                     리그 오브 레전드 증바람 허브 (독립 앱, 한국어)
/pokemon/                                 포켓몬 챔피언스 허브 (독립 앱, 한국어)
/ananta  /palworld-mobile  /dednet        언어를 고르지 않는 짧은 주소 → 언어 자동 선택
```

- 페이지 URL 규칙이 게임마다 같아서, 새 게임도 `/{lang}/{slug}/characters/` 에 그대로 들어갑니다.
- 모든 페이지에 `hreflang`(3개 언어 + `x-default`), canonical, OG, JSON-LD, sitemap 교차 링크가 붙습니다.
- 가이드 글의 JSON-LD 는 `Article` + `BreadcrumbList`(+`about: VideoGame`)입니다.
- `sitemap.xml` 은 **실제로 생성된 페이지만** 정확히 담습니다(3언어 × 콘텐츠 페이지 + 독립 허브 3개).

### 독립 허브 앱 (`site/extra/`)

게임 하나만을 위한 특수 화면(예: 실버 팰리스 임무 검색)은 NEXA 공통 템플릿 대신 완성된 단일 HTML 파일을 `site/extra/<slug>/index.html` 로 넣습니다.

- `python3 scripts/build.py` 가 `site/extra/` 아래 파일을 `dist/` 루트로 복사하며 `{{ORIGIN}}`(사이트 주소), `{{BASE}}`(서브패스), `{{SITE_NAME}}`, `{{BUILD_DATE}}`, `{{BUILD_ID}}` 를 실제 값으로 치환합니다.
- 새 독립 허브를 추가하면 `scripts/build.py` 의 `EXTRA_APPS` 에 `"slug": {"lang": "ko", "sitemap": True}` 한 줄을 넣습니다. 그러면 sitemap·허브 카드·검사·상단 내비게이션에 자동으로 연결됩니다.
- 각 페이지는 자체 테마를 씁니다: 실버 팰리스(빅토리안 누아르 + 앤티크 골드), `/lol/`(룬테라 딥 네이비 `#091428` + 골드 `#C8AA6E`, Riot Data Dragon 이미지), `/pokemon/`(바이브런트 아레나 + 18타입 컬러, PokeAPI 공식 아트워크). 허브별로 페이지 테마(색)만 바꾸고, **상단 헤더·게임 스위처·서브탭 바·2컬럼 골격은 공통 크롬 `site/static/css/nexa-chrome.css` 하나로 공유**합니다(각 허브와 `base.html` 페이지가 같은 파일을 `<link>` 합니다). `<head>` 에는 애드센스 스크립트와 canonical·OG·JSON-LD 가 들어 있습니다.
- `/lol/`·`/pokemon/` 데이터는 각 `index.html` 안의 `<script type="application/json">` 블록 하나에 모여 있습니다. 수치를 고칠 때는 이 블록만 바꾸면 됩니다(챔피언 12명·증강 7종·탑 TOP 10·LCK 순위 / 랭킹·팀·선물 마감).
- 애드센스 정책상 푸터에서 `/ko/about/`·`/ko/contact/`·`/ko/privacy/`·`/ko/terms/` 로 나가는 링크를 반드시 유지하세요.
- `scripts/check_build.py` 는 독립 허브에 대해 canonical·og:url·h1 1개·JSON-LD 파싱·애드센스 스크립트·허브 링크·내부 링크를 따로 검사합니다(`check_extra_apps`).

### 캐릭터 초상화·아이콘 (실버 팰리스 허브)

캐릭터 도감 카드·4인 파티 슬롯·히어로·라인업 스트립이 쓰는 이미지와 아이콘은 다음과 같이 관리합니다.

- 초상화: `site/static/img/silver-palace/characters/<slug>.webp` (115×115, 공식 캐릭터 소개 페이지의 `char_avatar_N` 이미지를 webp 로 변환)
- 전신 일러스트: `site/static/img/silver-palace/art/<slug>.webp` (폭 380, 공식 `char_2d_img_N`, 캐릭터 상세 모달에서만 불러옴)
- 출처·원본 파일명·대응 관계: `data/silver-palace/character-assets.json` (공식 페이지는 `https://silverpalace.elementagames.com/ko-kr/roles`)
- 7속성·4역할 메달리온 아이콘은 외부 이미지가 아니라 `site/extra/silver-palace/index.html` 안의 인라인 SVG 심볼(`#el-*`, `#role-*`)입니다. 색은 `--attr-color` 로 카드·칩·표가 함께 씁니다.
- 이미지는 `site/static/` 이 그대로 `dist/assets/` 로 복사되므로 페이지에서는 `{{BASE}}/assets/img/silver-palace/...` 로 부릅니다. 새 캐릭터를 넣을 때는 `ROSTER` 항목에 `id`(파일명 slug)를 반드시 채우세요.

---

## 8. 폴더 구조

```
gmeta-hub/
├─ config.json                 사이트 주소·base_path·문의 메일·분석/광고/소유확인 ID
├─ data/
│  ├─ registry.json            ★ 등록된 게임 목록 (상태·모듈·테마·검색 키워드)
│  ├─ i18n.json                플랫폼 공통 UI 문구 × 3언어
│  ├─ pages.json               소개·문의·개인정보처리방침·이용약관 본문
│  ├─ guides/*.json            ★ 가이드 글 (파일 하나 = 한 편)
│  ├─ source-labels.json       가이드 출처 라벨의 en·zh-Hant 대조표 (ko 는 원문 그대로)
│  └─ games/
│     ├─ ananta/               game_meta · home · characters · weapons_sample · locations · updates · i18n
│     ├─ gta-6/                game_meta · home · i18n
│     ├─ palworld-mobile/      game_meta (출시 전)
│     └─ dednet/               game_meta (출시 전)
├─ site/
│  ├─ templates/base.html      페이지 껍데기(헤더·게임 탭·검색 오버레이·푸터·SEO 자리표시자)
│  ├─ static/                  css / js / img(nexa-mark.svg · favicon.svg · og-default.png)
│  └─ extra/silver-palace/     ★ 독립 허브 앱 — 공통 크롬(nexa-chrome.css)만 공유하고 dist/ 루트로 복사
├─ scripts/
│  ├─ build.py                 정적 생성기 — registry·pages·guides 를 읽어 페이지 생성
│  ├─ check_build.py           결과물 검사 (링크·앵커·hreflang·sitemap·검색 인덱스·데이터)
│  ├─ fetch_updates.py         게임별 소식 수집 + diff 파이프라인 (adapter 구조)
│  ├─ make_og.py               공유 미리보기 이미지(og-default.png) 재생성 (Pillow, 선택)
│  ├─ nexa_mark.py             NEXA 심볼 좌표 — nexa-mark.svg · favicon.svg · apple-touch-icon.png 생성 (Pillow)
├─ tests/run_js_tests.py       계산기·필터·지도·검색 스크립트 실행 검증
├─ .github/workflows/
│  ├─ deploy-pages.yml         main push → 빌드·검사 → GitHub Pages 배포
│  └─ auto-update.yml          매일 06:00 KST 수집 → 빌드 → 커밋 → (연결된) 배포
├─ dist/                       배포 결과물 (아티팩트로 올라갑니다)
└─ reports/                    수집 실행 기록·게임별 diff
```

### 화면 구성

- **허브**: 게임 카드 그리드(Active / Coming Soon), 통합 검색바, 게임별 전용 허브 카드(`/silver-palace/`), 플랫폼 소개, 최신 가이드 3편, 새 게임 로드맵
- **게임 페이지**: 컴팩트 배너(제목·KPI·플랫폼 칩) + 좌우 2컬럼(`nx-layout`) — 왼쪽은 게임별 패널 탭(한눈에/진행 보드/지도·지역/출시 정보/가이드 등), 오른쪽은 고정 패널(`nx-rail`: 상태·핵심 정보·바로가기·공식 링크·정보 기준). 패널 구성은 `data/games/<slug>/home.json` 에서 정하고, 체크리스트 상태와 탭 전환은 `assets/js/hub-tools.js` 가 브라우저에만 저장합니다.
- **가이드**: 목차(TOC)·본문·FAQ·출처·이어 읽을 가이드
- **검색**: 헤더의 `검색` 버튼 또는 `/` 키 → 오버레이 검색. 게임·페이지·캐릭터·가이드를 즉시 필터링.
- **로컬 행동 집계** (`assets/js/chrome.js`): 페이지 조회·검색어(결과 0건 포함)·게임 카드/도구 클릭·즐겨찾기 토글을 `localStorage['nexa:analytics:v1']` 에만 쌓습니다. 서버로 보내는 코드는 없습니다. GA4/Plausible 을 붙일 때는 `window.NEXA_ANALYTICS.sink = function (name, params) { gtag('event', name, params); }` 한 줄만 추가하면 그동안 쌓인 이름·값 그대로 전송됩니다. 직접 기록은 `window.NEXA_TRACK('event', {key: 'value'})`, 확인·삭제는 `window.NEXA_ANALYTICS.summary()` · `.clear()`, 끄기는 `.setEnabled(false)`. Do Not Track·Global Privacy Control 이 켜져 있으면 자동 수집을 하지 않습니다.

---

## 9. 검증

```bash
python3 scripts/build.py --clean     # dist/ 생성
python3 scripts/check_build.py       # 오류 0 / 경고 0 이어야 정상
pip install -r tests/requirements-dev.txt
python3 tests/run_js_tests.py        # 계산기 수치·필터·지도 저장·검색 매칭·방문 기록·행동 집계를 실제 JS 엔진에서 실행
```

`check_build.py` 가 보는 것:

1. registry·정책 페이지·가이드가 선언한 페이지가 전부 있는지 / 예상 밖 HTML이 있는지
2. 모든 HTML의 태그 짝, 남은 `{{...}}`, canonical·hreflang·OG·JSON-LD·h1(정확히 1개)
3. 내부 링크·이미지·스크립트 경로와 **#앵커**(캐릭터 카드 `#char-<id>`)까지 실제 연결 — `base_path` 접두사를 제거해 대조
4. 게임별 요구사항 — 캐릭터 카드 수, 계산기 요소·`__CALC__` 페이로드, 지도 핀·저장 키, 샘플 표기
5. sitemap 개수·주소·hreflang·lastmod, feed item, robots, `_headers`
6. 검색 인덱스의 항목·언어·URL·앵커 유효성
7. JSON 유효성과 registry 교차 일관성

---

## 10. 자동 갱신 파이프라인

```
[수집]  게임별 data/games/<slug>/updates.json 의 sources
   ↓    adapter: steam_news · official_site  (게임마다 다른 소스 조합 가능)
[병합]  새 항목·바뀐 항목만 반영. 손으로 쓴 항목(editorial)과 번역은 보존
   ↓    변경 없으면 파일을 건드리지 않음 · reports/diffs/<slug>-<시각>.json
[빌드]  python3 scripts/build.py
   ↓
[검사]  python3 scripts/check_build.py
   ↓
[배포]  git push → Deploy to GitHub Pages (workflow_run 으로 연결)
```

- 스케줄: `.github/workflows/auto-update.yml` 의 `cron: "0 21 * * *"` = **매일 06:00 KST**
- 한 게임만: `python3 scripts/fetch_updates.py --game ananta --dry-run --verbose`
- 소스 하나가 실패해도 다른 소스·다른 게임은 계속합니다.

---

## 11. 배포 후 체크리스트 (애드센스까지)

| 대상 | 할 일 |
|---|---|
| GitHub Pages | Settings → Pages → Source: **GitHub Actions** → Actions 탭에서 배포 성공 확인 |
| Google Search Console | `https://goldmir-95.github.io/` 속성 추가 → 소유확인(HTML 파일 방식이면 `config.json` 의 `verification.google_html_file` 에 토큰 입력 → 빌드가 `/google<토큰>.html` 생성, HTML 태그 방식이면 `verification.google`) → `sitemap.xml` 제출 |
| 네이버 서치어드바이저 | 사이트 등록 → `verification.naver` → `robots.txt`·`sitemap.xml` 제출 |
| Bing Webmaster | `verification.bing` → 사이트맵 제출 |
| 분석 | `analytics.ga4_id` 입력(선택) |
| 애드센스 | 사이트 추가 → 소유 확인 → `adsense.client`·`enabled: true` → `ads.txt` 를 도메인 루트에 두기(5절 주의) |

> 심사 전 확인: 정책 4페이지가 푸터에서 3개 언어로 열리는지, 가이드 6편이 읽을 만한 분량인지,
> 광고 코드를 넣기 전에는 `ads.txt` 가 주석 상태인지.

---

### 게임 홈 패널 정의 (`data/games/<slug>/home.json`)

```jsonc
{
  "kpis":   [{ "label": {"ko":"플랫폼","en":"Platforms","zh-Hant":"平台"}, "value": "2" }],
  "panels": [ { "id": "progress", "label": {...}, "type": "checklist", "storage": "gta6-leonida-v1",
                "groups": [ { "title": {...}, "items": [ { "id": "vice-city", "label": {...}, "detail": {...} } ] } ] } ],
  "rail":   { "note": {...}, "links": [ { "label": {...}, "url": "https://..." } ] }
}
```

`panels[].type` 은 `overview` · `checklist` · `regions` · `facts` · `guides` · `roster` · `cities` 중 하나이고, 텍스트는 모두 `{ko, en, zh-Hant}` 사전입니다. 파일이 없으면 `facts`·`guides` 패널로 자동 대체됩니다.

## 12. 데이터 정책 — 이 사이트의 규칙

1. **모든 사실에 `source_url` + `verified_at`** — 화면 출처표에 그대로 나옵니다.
2. **모르는 값은 비워 둡니다.** 출시 시각·사양·설치 용량·팰월드 모바일 정확한 날짜는 `unconfirmed`.
3. **샘플은 샘플이라고 씁니다.** 계산기·지도에는 `샘플/테스트 데이터` 배지.
4. **출시 전 게임은 확인된 것만.** 보도/공식 자료를 배지로 구분하고, 확인되지 않은 값은 "아직 모르는 것"에 남깁니다.
5. **가이드도 같은 규칙.** 모든 가이드 끝에 출처 목록이 붙고, 보도 기준 정보는 본문에서 그렇게 밝힙니다.

---

## 13. 알려진 한계

- **캐릭터 번체 이름**: 넷이즈가 중문 캐릭터 명을 공개하지 않아 영어 표기로 나옵니다(의도된 처리). 한국어 표기는 임시 음차입니다.
- **지도**: 배경과 마커는 자리표시자입니다. 실제 지형·좌표는 출시 후 공급됩니다.
- **자동 수집 뉴스**: 원문 언어 그대로 들어옵니다. `display_title` 에 번역을 넣으면 그 언어 페이지에서 번역문이 보입니다.
- **이미지**: 공식 스크린샷은 아직 넣지 않았습니다. 공용 OG 이미지 한 장(`assets/img/og-default.png`, 1200×630)과 NEXA 심볼(`assets/img/nexa-mark.svg` · `favicon.svg` · `apple-touch-icon.png`)만 있습니다. OG 이미지는 `python3 scripts/make_og.py`, 심볼은 `python3 scripts/nexa_mark.py` 로 다시 그립니다.
- **검색**: 클라이언트 즉시 검색이라 페이지 수가 수천 개로 늘면 별도 검색 인덱스가 필요합니다. 지금 규모(54페이지)에서는 정적 JSON으로 충분합니다.
- **법적 고지**: 비공식 팬 사이트이며 각 게임 개발사·퍼블리셔와 무관하다는 문구가 모든 페이지 하단에 있습니다.
- **문의 메일**: `config.json` 의 `contact_email`(현재 `goldmir100@gmail.com`)이 사이트에 공개됩니다. 전용 주소를 쓰려면 이 값만 바꾸면 됩니다.
