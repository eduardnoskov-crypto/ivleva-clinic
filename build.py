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

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
PAGES = SRC / "pages"
SITE = ROOT / "site"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def meta(content: str, key: str, default: str = "") -> str:
    m = re.search(rf"<!--\s*@{key}:\s*(.*?)\s*-->", content, re.S)
    return m.group(1).strip() if m else default


def strip_meta(content: str) -> str:
    return re.sub(r"<!--\s*@(title|desc|page):.*?-->\s*", "", content, flags=re.S)


def build() -> None:
    layout = read(SRC / "layout.html")
    header = read(SRC / "partials" / "header.html")
    footer = read(SRC / "partials" / "footer.html")
    modals = read(SRC / "partials" / "modals.html")
    cookie = read(SRC / "partials" / "cookie.html")

    SITE.mkdir(parents=True, exist_ok=True)

    pages = sorted(PAGES.glob("*.html"))
    for page in pages:
        raw = read(page)
        title = meta(raw, "title", "Ивлева — клиника косметологии")
        desc = meta(raw, "desc", "")
        page_id = meta(raw, "page", page.stem)
        content = strip_meta(raw)

        html = (
            layout.replace("{{TITLE}}", title)
            .replace("{{DESC}}", desc)
            .replace("{{PAGE}}", page_id)
            .replace("{{HEADER}}", header)
            .replace("{{FOOTER}}", footer)
            .replace("{{MODALS}}", modals)
            .replace("{{COOKIE}}", cookie)
            .replace("{{CONTENT}}", content)
        )
        out = SITE / page.name
        out.write_text(html, encoding="utf-8")
        print(f"built {out.relative_to(ROOT)}")

    # Простая карта сайта (без домена — замените при публикации)
    urls = "\n".join(
        f"  <url><loc>https://ivleva-clinic.ru/{p.name}</loc></url>" for p in pages
    )
    (SITE / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n</urlset>\n",
        encoding="utf-8",
    )
    (SITE / "robots.txt").write_text(
        "User-agent: *\nAllow: /\nSitemap: https://ivleva-clinic.ru/sitemap.xml\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    build()
