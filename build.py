# -*- coding: utf-8 -*-
"""
Сборка статического сайта клиники Ивлева.

Страницы лежат в src/pages/*.html и содержат метаданные в комментариях:
  <!-- @title: ... -->
  <!-- @desc: ... -->
  <!-- @page: services -->

Запуск:  python build.py
Результат: site/*.html
"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
PAGES = SRC / "pages"
SITE = ROOT / "site"
SITE_URL = os.environ.get("SITE_URL", "https://ivleva-clinic.ru").rstrip("/")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def meta(content: str, key: str, default: str = "") -> str:
    m = re.search(rf"<!--\s*@{key}:\s*(.*?)\s*-->", content, re.S)
    return m.group(1).strip() if m else default


def strip_meta(content: str) -> str:
    return re.sub(r"<!--\s*@(title|desc|page|hidden):.*?-->\s*", "", content, flags=re.S)


def plain_text(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value)).strip()


def build_search_index(pages: list[Path]) -> None:
    import html
    import json
    from urllib.parse import quote_plus

    categories = {
        "index": "Главная",
        "about": "О клинике",
        "services": "Услуги",
        "prices": "Цены",
        "equipment": "Оборудование",
        "events": "События",
        "contacts": "Контакты",
        "journal": "Журнал",
        "privacy": "Документы",
        "documents": "Документы",
        "terms": "Документы",
        "consent": "Документы",
        "cookies": "Документы",
        "bbl-hero": "Оборудование",
        "sylfirm-x": "Оборудование",
        "hydratouch-h2": "Оборудование",
        "revixan": "Оборудование",
        "injections": "Инъекции",
        "care": "Уходы и чистки",
    }

    items = []
    for page in pages:
        raw = read(page)
        page_id = meta(raw, "page", page.stem)
        h1_match = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S)
        h1 = plain_text(h1_match.group(1)) if h1_match else meta(raw, "title")
        description = meta(raw, "desc")
        headings = " ".join(plain_text(m) for m in re.findall(r"<h[1-2][^>]*>(.*?)</h[1-2]>", raw, re.S))
        category = categories.get(page_id)
        if not category:
            category = "Журнал" if page_id.startswith("article-") else "Услуги"
        items.append(
            {
                "title": h1 or meta(raw, "title"),
                "category": category,
                "description": description,
                "url": page.name,
                "keywords": f"{h1} {headings} {description}",
            }
        )

    price_raw = read(PAGES / "prices.html")
    for match in re.finditer(
        r'<span class="price-row__name">(.*?)</span>\s*<strong class="price-row__price">(.*?)</strong>',
        price_raw,
        re.S,
    ):
        name = html.unescape(plain_text(match.group(1))).replace("\xa0", " ").strip()
        price = html.unescape(plain_text(match.group(2))).replace("\xa0", " ").strip()
        if not name:
            continue
        items.append(
            {
                "title": name,
                "category": "Цены",
                "description": price,
                "url": f"prices.html?search={quote_plus(name)}",
                "keywords": name,
            }
        )

    out = SITE / "assets" / "data" / "search-index.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(items, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"built {out.relative_to(ROOT)} ({len(items)} items)")


def build() -> None:
    layout = read(SRC / "layout.html")
    header = read(SRC / "partials" / "header.html")
    footer = read(SRC / "partials" / "footer.html")
    modals = read(SRC / "partials" / "modals.html")
    cookie = read(SRC / "partials" / "cookie.html")
    icons = read(SRC / "partials" / "icons.html")

    SITE.mkdir(parents=True, exist_ok=True)

    pages = sorted(PAGES.glob("*.html"))
    hidden_pages = set()
    for page in pages:
        raw = read(page)
        title = meta(raw, "title", "Ивлева — клиника косметологии")
        desc = meta(raw, "desc", "")
        page_id = meta(raw, "page", page.stem)
        hidden = meta(raw, "hidden").lower() in ("1", "true", "yes")
        if hidden:
            hidden_pages.add(page)
        content = strip_meta(raw)

        html = (
            layout.replace("{{TITLE}}", title)
            .replace("{{DESC}}", desc)
            .replace("{{PAGE}}", page_id)
            .replace("{{ICONS}}", icons)
            .replace("{{HEADER}}", header)
            .replace("{{FOOTER}}", footer)
            .replace("{{MODALS}}", modals)
            .replace("{{COOKIE}}", cookie)
            .replace("{{CONTENT}}", content)
        )
        if hidden:
            html = html.replace(
                "</head>",
                '  <meta name="robots" content="noindex, nofollow">\n</head>',
                1,
            )
        out = SITE / page.name
        out.write_text(html, encoding="utf-8")
        print(f"built {out.relative_to(ROOT)}")

    # Домен можно переопределить: SITE_URL=https://example.com python build.py
    public_pages = [p for p in pages if p not in hidden_pages]
    urls = "\n".join(
        f"  <url><loc>{SITE_URL}/{p.name}</loc></url>" for p in public_pages
    )
    (SITE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n</urlset>\n",
        encoding="utf-8",
    )
    (SITE / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n",
        encoding="utf-8",
    )

    build_search_index(public_pages)


if __name__ == "__main__":
    build()
