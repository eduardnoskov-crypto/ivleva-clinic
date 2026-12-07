# -*- coding: utf-8 -*-
"""
Сборка отдельных черновиков страниц оборудования.

Не трогает site/ и не подключает страницы к основной навигации.
Исходники: src/equipment/*.html
Результат: drafts/equipment/*.html
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "equipment"
OUT = ROOT / "drafts" / "equipment"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def meta(content: str, key: str, default: str = "") -> str:
    m = re.search(rf"<!--\s*@{key}:\s*(.*?)\s*-->", content, re.S)
    return m.group(1).strip() if m else default


def strip_meta(content: str) -> str:
    return re.sub(r"<!--\s*@(title|desc|page):.*?-->\s*", "", content, flags=re.S)


def build() -> None:
    layout = read(SRC / "layout.html")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "assets" / "css").mkdir(parents=True, exist_ok=True)
    (OUT / "assets" / "img").mkdir(parents=True, exist_ok=True)

    shutil.copy2(SRC / "draft.css", OUT / "assets" / "css" / "draft.css")
    for img in (SRC / "img").glob("*"):
        if img.is_file():
            shutil.copy2(img, OUT / "assets" / "img" / img.name)

    pages = sorted(p for p in SRC.glob("*.html") if p.name != "layout.html")
    for page in pages:
        raw = read(page)
        title = meta(raw, "title", "Ивлева — клиника косметологии")
        desc = meta(raw, "desc", "")
        content = strip_meta(raw)
        html = (
            layout.replace("{{TITLE}}", title)
            .replace("{{DESC}}", desc)
            .replace("{{CONTENT}}", content)
        )
        out = OUT / page.name
        out.write_text(html, encoding="utf-8")
        print(f"built {out.relative_to(ROOT)}")

    print(f"\nГотово: {len(pages)} страниц в {OUT.relative_to(ROOT)}")
    print("Открывайте drafts/equipment/index.html — сайт и его навигация не изменены.")


if __name__ == "__main__":
    build()
