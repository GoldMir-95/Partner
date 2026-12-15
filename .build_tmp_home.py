    # ---------------- 페이지: 액티브 게임 홈 ---------------- #
    def _release_state(self, game: Game) -> tuple[bool, int]:
        """(출시일이 지났는지, 남은/지난 일수). 날짜만 확정된 게임은 00:00 UTC 기준."""
        try:
            target = datetime.fromisoformat(game.release_iso().replace("Z", "+00:00"))
        except ValueError:
            return False, 0
        if target.tzinfo is None:
            target = target.replace(tzinfo=timezone.utc)
        days = (target - datetime.now(timezone.utc)).days
        return days <= 0, abs(days)

    def _rail_href(self, lang: str, game: Game, url: str) -> tuple[str, bool]:
        """home.json 의 rail 링크 — '/characters/' 는 같은 게임 페이지, 나머지는 바깥 링크."""
        if url.startswith("/"):
            path = url.strip("/")
            if path in MODULES:
                return self.url(lang, game, path), False
            if path in STATIC_PAGES:
                return self.static_url(lang, path), False
            return self.url(lang, game, "home"), False
        return url, True

    def _kpi_cells(self, home: dict, lang: str) -> str:
        cells = []
        for kpi in home.get("kpis", []):
            raw = kpi.get("value")
            value = tr(raw, lang) if isinstance(raw, dict) else str(raw or "")
            label = tr(kpi.get("label"), lang)
            if not value or not label:
                continue
            cells.append(f'<div><b>{esc(value)}</b><span>{esc(label)}</span></div>')
        return f'<div class="nx-kpis">{"".join(cells)}</div>' if cells else ""

    def _strip_chips(self, game: Game, lang: str, released: bool, days: int) -> str:
        chips = []
        for platform in game.meta.get("platforms", [])[:4]:
            label = platform.get("label", "")
            code = {"PlayStation 5": "PS5", "Xbox Series X|S": "XBOX", "PC": "PC",
                    "Steam": "STEAM", "iOS": "iOS", "Android": "ANDROID",
                    "PC (Steam)": "STEAM"}.get(label, label)
            chips.append(f'<li><b>{esc(code)}</b>{esc(label)}</li>')
        price = game.meta.get("price_badge") or ""
        if price:
            chips.append(f'<li><b>{esc(price)}</b>{esc(self.t("home.meta.price", lang, game))}</li>')
        if game.release_iso():
            if released:
                value, note = f"D+{days}", self.P.get("home.countdown.since", lang)
            else:
                value, note = f"D-{days}", self.t("home.countdown.label", lang, game)
            chips.insert(0, f'<li><b>{esc(value)}</b>{esc(note)}</li>')
        return f'<ul class="nx-strip-art">{"".join(chips)}</ul>' if chips else ""

    def _kv_rows(self, rows: list[tuple[str, str]]) -> str:
        body = "".join(f"<div><dt>{esc(k)}</dt><dd>{v}</dd></div>" for k, v in rows if v)
        return f'<dl class="nx-kv">{body}</dl>' if body else ""

    def _card(self, title: str, body_html: str, *, sub: str = "") -> str:
        head = f"<h2>{title}</h2>"
        if sub:
            head += f'<span class="nx-sp">{sub}</span>'
        return f'<section class="nx-card"><div class="nx-ch">{head}</div><div class="nx-cb">{body_html}</div></section>'

    def _inner_card(self, title: str, body_html: str) -> str:
        return (f'<section class="nx-card"><div class="nx-ch"><h3>{title}</h3></div>'
                f'<div class="nx-cb">{body_html}</div></section>')

    # ---- 패널 렌더러 (각각 카드 묶음을 돌려주고, 바깥에서 nx-panel 로 감쌉니다) ---- #
    def _panel_overview(self, game: Game, lang: str, panel: dict) -> str:
        out = []
        cards = ""
        for card in panel.get("cards", []):
            extra_cls = " nx-tile--accent" if card.get("tag_kind") == "accent" else ""
            tag = ""
            if card.get("tag"):
                tag = (f'<div class="nx-tag-row"><span class="nx-tag nx-tag--{esc(card.get("tag_kind", "mute"))}">'
                       f'{esc(tr(card.get("tag"), lang))}</span></div>')
            cards += (f'<article class="nx-tile{extra_cls}">'
                      f'<h3>{esc(tr(card.get("title"), lang))}</h3>'
                      f'<p>{esc(tr(card.get("text"), lang))}</p>{tag}</article>')
        if cards:
            out.append(f'<div class="nx-grid nx-grid--2">{cards}</div>')

        for section in panel.get("sections", []):
            title = esc(tr(section.get("title"), lang))
            if section.get("kind") == "editions":
                items = ""
                for item in section.get("items", []):
                    rows = "".join(f"<li>{esc(tr(entry, lang))}</li>" for entry in item.get("items", []))
                    items += ('<div class="nx-tile"><div class="nx-tag-row">'
                              f'<span class="nx-tag nx-tag--accent">{esc(item.get("name", ""))}</span>'
                              f'<span class="nx-tag">{esc(item.get("price", ""))}</span></div>'
                              f'<ul class="nx-dotlist">{rows}</ul></div>')
                note = tr(section.get("note"), lang)
                note_html = ""
                if note:
                    link = ""
                    if section.get("source_url"):
                        link = (f' · <a href="{esc(section["source_url"])}" rel="noopener nofollow" '
                                f'target="_blank">{esc(section.get("source_label", "source"))}</a>')
                    note_html = f'<p class="nx-note" style="margin-top:10px">{esc(note)}{link}</p>'
                out.append(self._inner_card(title,
                                            f'<div class="nx-grid nx-grid--2">{items}</div>{note_html}'))
            elif section.get("kind") == "status":
                rows = ""
                for row in section.get("rows", []):
                    rows += (f'<tr><td>{esc(tr(row.get("item"), lang))}</td>'
                             f'<td>{esc(tr(row.get("value"), lang))}</td>'
                             f'<td class="nx-nowrap"><span class="nx-tag nx-tag--{esc(row.get("kind", "mute"))}">'
                             f'{esc(tr(row.get("status"), lang))}</span></td></tr>')
                head = (f'<thead><tr><th>{esc(self.P.get("home.facts.col", lang))}</th>'
                        f'<th>{esc(self.P.get("label.value", lang))}</th>'
                        f'<th>{esc(self.P.get("label.status", lang))}</th></tr></thead>')
                out.append(self._inner_card(title,
                                            f'<div class="nx-table-wrap"><table class="nx-table">{head}'
                                            f'<tbody>{rows}</tbody></table></div>'))
        return "".join(out)

    def _panel_checklist(self, game: Game, lang: str, panel: dict) -> str:
        storage = panel.get("storage", f"{game.slug}-board-v1")
        groups = ""
        total = 0
        for group in panel.get("groups", []):
            items = ""
            for item in group.get("items", []):
                total += 1
                items += ('<label class="nx-check">'
                          f'<input type="checkbox" data-check-id="{esc(item.get("id", ""))}">'
                          '<span class="nx-check-body">'
                          f'<strong>{esc(tr(item.get("label"), lang))}</strong>'
                          f'<span>{esc(tr(item.get("detail"), lang))}</span></span></label>')
            groups += ('<h3 class="nx-check-head">'
                       f'{esc(tr(group.get("title"), lang))}</h3>'
                       f'<div class="nx-checklist" data-nx-check="{esc(storage)}">{items}</div>')
        meter = ('<div class="nx-meter" data-nx-meter="' + esc(storage) + '">'
                 '<div class="nx-meter-bar"><span></span></div>'
                 f'<b>0/{total}</b>'
                 f'<button type="button" class="nx-reset" data-nx-reset="{esc(storage)}">'
                 f'{esc(self.P.get("home.board.reset", lang))}</button></div>')
        note = f'<p class="nx-note" style="margin-top:10px">{esc(self.P.get("home.board.saved", lang))}</p>'
        return self._card(esc(tr(panel.get("title"), lang)), meter + groups + note,
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_regions(self, game: Game, lang: str, panel: dict) -> str:
        cards = ""
        for item in panel.get("items", []):
            cards += ('<article class="nx-tile"><div class="nx-tag-row">'
                      f'<span class="nx-tag nx-tag--accent">{esc(tr(item.get("grid"), lang))}</span></div>'
                      f'<h3 style="margin-top:6px">{esc(tr(item.get("name"), lang))}</h3>'
                      f'<p>{esc(tr(item.get("desc"), lang))}</p></article>')
        body = [f'<div class="nx-grid nx-grid--3">{cards}</div>'] if cards else []
        for table in panel.get("tables", []):
            head = "".join(f"<th>{esc(tr(cell, lang))}</th>" for cell in table.get("head", []))
            rows = "".join("<tr>" + "".join(f"<td>{esc(tr(cell, lang))}</td>" for cell in row) + "</tr>"
                           for row in table.get("rows", []))
            note = tr(table.get("note"), lang)
            note_html = f'<p class="nx-note" style="margin-top:10px">{esc(note)}</p>' if note else ""
            body.append(self._inner_card(esc(tr(table.get("title"), lang)),
                                         f'<div class="nx-table-wrap"><table class="nx-table">{head and "<thead><tr>" + head + "</tr></thead>"}'
                                         f'<tbody>{rows}</tbody></table></div>{note_html}'))
        if panel.get("source_url"):
            body.append(f'<p class="nx-note">{esc(self.P.get("label.source", lang))} · '
                        f'<a href="{esc(panel["source_url"])}" rel="noopener nofollow" target="_blank">'
                        f'{esc(panel.get("source_label", "source"))}</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)), "".join(body),
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_facts(self, game: Game, lang: str, panel: dict) -> str:
        rows = ""
        for fact in game.meta.get("facts", []):
            rows += (f'<tr><td>{esc(tr(fact.get("label"), lang))}</td>'
                     f'<td><a href="{esc(fact.get("source_url"))}" rel="noopener nofollow" target="_blank">'
                     f'{esc(fact.get("source_label", "source"))}</a></td>'
                     f'<td class="nx-nowrap mono">{esc(fact.get("verified_at", ""))}</td></tr>')
        table = ('<div class="nx-table-wrap"><table class="nx-table"><thead><tr>'
                 f'<th>{esc(self.t("home.facts.col", lang, game))}</th>'
                 f'<th>{esc(self.t("label.source", lang, game))}</th>'
                 f'<th>{esc(self.t("label.verified_at", lang, game))}</th></tr></thead>'
                 f'<tbody>{rows}</tbody></table></div>')
        faq_html = ""
        if panel.get("faq"):
            items = "".join(
                f"<details><summary>{esc(tr(item.get('q'), lang))}</summary>"
                f"<p>{esc(tr(item.get('a'), lang))}</p></details>"
                for item in panel["faq"]
            )
            faq_html = f'<div class="nx-faq" style="margin-top:12px">{items}</div>'
        return self._card(esc(tr(panel.get("title"), lang)), table + faq_html,
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_guides(self, game: Game, lang: str, panel: dict) -> str:
        guides = self.guides_for(game.slug)
        if not guides:
            return self._card(esc(tr(panel.get("title"), lang)),
                              f'<p class="nx-note">{esc(self.P.get("home.news.empty", lang))}</p>')
        cards = "".join(self.guide_card(guide, lang) for guide in guides)
        more = (f'<p style="margin:12px 0 0"><a class="btn btn--ghost" href="{self.static_url(lang, "guides")}">'
                f'{esc(self.P.get("guides.more", lang))}</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)),
                          f'<div class="guide-grid">{cards}</div>{more}',
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_roster(self, game: Game, lang: str, panel: dict) -> str:
        legend = game.characters.get("status_legend", {})
        kinds = {"official_playable": "ok", "reported": "wait", "npc": "mute"}
        tiles = ""
        for person in game.characters.get("characters", []):
            tiles += (f'<a class="nx-tile" href="{self.url(lang, game, "characters")}#char-{esc(person.get("id", ""))}">'
                      '<div class="nx-tag-row">'
                      f'<span class="nx-tag nx-tag--{kinds.get(person.get("status"), "mute")}">'
                      f'{esc(tr(legend.get(person.get("status"), {}), lang))}</span></div>'
                      f'<h3 style="margin-top:6px">{esc(tr(person.get("name"), lang))}</h3>'
                      f'<p>{esc(tr(person.get("role"), lang))}</p></a>')
        if not tiles:
            return self._card(esc(tr(panel.get("title"), lang)),
                              f'<p class="nx-note">{esc(self.P.get("home.news.empty", lang))}</p>')
        more = (f'<p style="margin:12px 0 0"><a class="btn btn--ghost" href="{self.url(lang, game, "characters")}">'
                f'{esc(self.t("nav.characters", lang, game))} →</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)),
                          f'<div class="nx-grid nx-grid--3">{tiles}</div>{more}',
                          sub=esc(tr(panel.get("sub"), lang)))

    def _panel_cities(self, game: Game, lang: str, panel: dict) -> str:
        tiles = ""
        for city in game.locations.get("cities", []):
            districts = "".join(
                f'<span class="nx-tag{" nx-tag--accent" if district.get("status") == "confirmed" else ""}">'
                f'{esc(tr(district.get("name"), lang))}</span>'
                for district in city.get("districts", [])
            )
            tiles += (f'<article class="nx-tile"><h3>{esc(tr(city.get("name"), lang))}</h3>'
                      f'<div class="nx-tag-row">{districts}</div></article>')
        if not tiles:
            empty_title = esc(tr(panel.get("title"), lang))
            return self._card(empty_title, f'<p class="nx-note">{esc(self.P.get("home.news.empty", lang))}</p>')
        note = self.t("map.placeholder_notice", lang, game) if game.S.has("map.placeholder_notice") else ""
        note_html = f'<p class="nx-note" style="margin-top:10px">{esc(note)}</p>' if note else ""
        more = ""
        if "map" in game.modules:
            more = (f'<p style="margin:12px 0 0"><a class="btn btn--ghost" href="{self.url(lang, game, "map")}">'
                    f'{esc(self.t("nav.map", lang, game))} →</a></p>')
        return self._card(esc(tr(panel.get("title"), lang)),
                          f'<div class="nx-grid nx-grid--2">{tiles}</div>{note_html}{more}',
                          sub=esc(tr(panel.get("sub"), lang)))

    def _rail(self, game: Game, lang: str, home: dict, released: bool, days: int) -> str:
        meta = game.meta
        cards = []

        if game.release_iso():
            label = self.P.get("home.countdown.since" if released else "home.countdown.label", lang)
            big = f'<div class="nx-big"><b>{"D+" + str(days) if released else "D-" + str(days)}</b>' \
                  f'<span>{esc(label)}</span></div>'
            note = self.t("home.countdown.note", lang, game) if game.S.has("home.countdown.note") else ""
            cards.append(self._card(esc(self.P.get("home.rail.status", lang)),
                                    f'{big}<p class="nx-note" style="margin-top:9px">{esc(game.release_display(lang))}'
                                    f'{(" · " + esc(note)) if note else ""}</p>'))

        rows = [
            (self.t("home.meta.release", lang, game), esc(game.release_display(lang))),
            (self.t("home.meta.price", lang, game),
             esc(self.t_opt("home.meta.price_value", lang, game) or (meta.get("price_badge") or ""))),
            (self.t("home.meta.regions", lang, game), esc(self.t_opt("home.meta.regions_value", lang, game) or "")),
            (self.t("home.meta.developer", lang, game),
             esc(f'{meta.get("developer", "")} / {meta.get("publisher", "")}')),
            (self.P.get("home.meta.platforms", lang),
             esc(" · ".join(p.get("label", "") for p in meta.get("platforms", [])))),
        ]
        cards.append(self._card(esc(self.P.get("home.rail.facts", lang)), self._kv_rows(rows)))

        links = []
        tool_tag = self.P.get("home.rail.tool", lang)
        for module, nav_key in (("characters", "nav.characters"), ("calculator", "nav.calculator"), ("map", "nav.map")):
            if module in game.modules:
                links.append((self.t(nav_key, lang, game), self.url(lang, game, module), tool_tag))
        for guide in self.guides_for(game.slug)[:3]:
            links.append((guide.title(lang), self.guide_url(lang, guide), guide.published_at))
        if links:
            items = "".join(
                f'<li><a href="{href}"><span>{esc(label)}</span><span class="nx-sp">{esc(tag)}</span></a></li>'
                for label, href, tag in links
            )
            cards.append(self._card(esc(self.P.get("home.rail.jump", lang)),
                                    f'<ul class="nx-linklist">{items}</ul>'))

        rail_links = (home.get("rail") or {}).get("links", [])
        if rail_links:
            items = ""
            for link in rail_links:
                href, external = self._rail_href(lang, game, link.get("url", ""))
                target = ' rel="noopener nofollow" target="_blank"' if external else ""
                items += (f'<li><a href="{href}"{target}><span>{esc(tr(link.get("label"), lang))}</span>'
                          f'<span class="nx-sp">↗</span></a></li>')
            cards.append(self._card(esc(self.P.get("home.rail.official", lang)),
                                    f'<ul class="nx-linklist">{items}</ul>'))

        note = tr((home.get("rail") or {}).get("note"), lang)
        if note:
            cards.append(f'<section class="nx-card"><div class="nx-cb"><p class="nx-note">{esc(note)}</p></div></section>')

        label = esc(self.P.get("home.rail.label", lang))
        return f'<aside class="nx-rail" aria-label="{label}">{"".join(cards)}</aside>'

    def game_home_body(self, game: Game, lang: str) -> str:
        meta = game.meta
        home = game.home or {}
        name = game.title(lang)
        release_display = game.release_display(lang)
        released, days = self._release_state(game)

        kicker = self.t_opt("home.kicker", lang, game) or (
            f"{release_display} · " + " · ".join(p["label"] for p in meta.get("platforms", []))).strip(" ·")
        title_name = self.t_opt("home.title_name", lang, game) or name
        title_line = self.t_opt("home.title", lang, game) or tr(meta.get("tagline"), lang)
        hero_sub = self.t_opt("home.sub", lang, game) or tr(meta.get("card", {}).get("summary"), lang)

        crumb = (f'<nav class="nx-crumb" aria-label="Breadcrumb">'
                 f'<a href="{self.url(lang, None, "hub")}">{esc(self.t("game.breadcrumb.hub", lang, game))}</a>'
                 f'<span aria-hidden="true">/</span><span aria-current="page">{esc(name)}</span></nav>')

        strip = f"""
<section class="nx-strip">
  <div class="nx-shell nx-strip-inner">
    <div>
      {crumb}
      <p class="nx-eyebrow">{esc(kicker)}</p>
      <h1><em>{esc(title_name)}</em> {esc(title_line)}</h1>
      <p class="nx-lede">{esc(hero_sub)}</p>
      {self._kpi_cells(home, lang)}
    </div>
    {self._strip_chips(game, lang, released, days)}
  </div>
</section>
"""

        renderers = {
            "overview": self._panel_overview,
            "checklist": self._panel_checklist,
            "regions": self._panel_regions,
            "facts": self._panel_facts,
            "guides": self._panel_guides,
            "roster": self._panel_roster,
            "cities": self._panel_cities,
        }
        panels = [panel for panel in home.get("panels", []) if panel.get("type") in renderers]
        if not panels:
            panels = [
                {"id": "facts", "label": {"ko": "출시 정보", "en": "Facts", "zh-Hant": "上市資訊"},
                 "type": "facts", "title": {"ko": "확인된 사실", "en": "Verified facts", "zh-Hant": "確認事實"}, "sub": ""},
                {"id": "guides", "label": {"ko": "가이드", "en": "Guides", "zh-Hant": "攻略"},
                 "type": "guides", "title": {"ko": "가이드", "en": "Guides", "zh-Hant": "攻略"}, "sub": ""},
            ]

        tabs = "".join(
            f'<button type="button" role="tab" data-nx-tab="{esc(panel.get("id", ""))}" '
            f'aria-selected="{"true" if index == 0 else "false"}">{esc(tr(panel.get("label"), lang))}</button>'
            for index, panel in enumerate(panels)
        )
        bodies = []
        for index, panel in enumerate(panels):
            hidden = " hidden" if index else ""
            bodies.append(f'<div class="nx-panel" data-nx-panel="{esc(panel.get("id", ""))}"{hidden}>'
                          + renderers[panel["type"]](game, lang, panel) + "</div>")

        layout = f"""
<div class="nx-shell nx-layout">
  <div class="nx-main">
    <div class="nx-seg" data-nx-tabs role="tablist" aria-label="{esc(name)}">{tabs}</div>
    {''.join(bodies)}
  </div>
  {self._rail(game, lang, home, released, days)}
</div>
"""
        return strip + layout

