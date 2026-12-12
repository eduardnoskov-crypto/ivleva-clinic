# -*- coding: utf-8 -*-
"""
Собирает последние публичные посты со страницы ВКонтакте клиники
и сохраняет их в site/assets/data/vk-posts.json.

Запуск: python fetch_vk_posts.py
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "site" / "assets" / "data" / "vk-posts.json"

PROFILE_URL = "https://vk.ru/id463800093"
SOURCE_URL = "https://vk.com/id463800093"
USER_AGENT = "Twitterbot/1.0"
MONTHS = (
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)
EVENT_WORDS = (
    "событие",
    "события",
    "событий",
    "мероприят",
    "конференц",
    "семинар",
    "вебинар",
    "мастер-класс",
    "презентац",
    "обучение",
    "лекци",
    "встреча",
)


def clean_text(value: str) -> str:
    value = re.sub(r"\s+", " ", value or "").strip()
    value = re.sub(r"\s*Показать полностью\s*$", "", value, flags=re.I)
    return value


def parse_date(value: str) -> tuple[str | None, str | None]:
    match = re.search(r"(\d{1,2})-(\d{1,2})-(\d{4})", value or "")
    if not match:
        return None, None
    day, month, year = (int(part) for part in match.groups())
    try:
        date = datetime(year, month, day).date()
    except ValueError:
        return None, None
    return date.isoformat(), f"{day} {MONTHS[month - 1]} {year}"


def image_score(img) -> int:
    try:
        width = int(img.get("width") or 0)
        height = int(img.get("height") or 0)
    except (TypeError, ValueError):
        width = height = 0
    return width * height


def parse_posts() -> list[dict]:
    response = requests.get(
        SOURCE_URL,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "ru-RU,ru;q=0.9"},
        timeout=30,
    )
    response.raise_for_status()
    response.encoding = "utf-8"
    soup = BeautifulSoup(response.text, "html.parser")

    posts: list[dict] = []
    for node in soup.select('[data-testid="post"]'):
        post_id = node.get("data-post-id") or ""
        if not post_id:
            continue

        text_node = node.select_one('[data-testid="post_text"]')
        text = clean_text(text_node.get_text(" ", strip=True) if text_node else "")
        if not text:
            continue

        date_iso = date_label = None
        for link in node.find_all("a", href=True):
            if re.search(r"\d{1,2}-\d{1,2}-\d{4}", link.get_text(" ", strip=True)):
                date_iso, date_label = parse_date(link.get_text(" ", strip=True))
                break

        images: list[str] = []
        seen: set[str] = set()
        for img in node.select("img"):
            src = img.get("src") or ""
            if not src or "emoji" in src or "ava=1" in src:
                continue
            if image_score(img) < 20000:
                continue
            base = src.split("?")[0]
            if base in seen:
                continue
            seen.add(base)
            images.append(src)
            if len(images) >= 4:
                break

        lowered = text.lower()
        posts.append(
            {
                "id": post_id,
                "url": f"https://vk.ru/wall{post_id}",
                "date": date_iso,
                "date_label": date_label,
                "text": text,
                "images": images,
                "is_event": any(word in lowered for word in EVENT_WORDS),
            }
        )

    return posts[:12]


def main() -> None:
    posts = parse_posts()
    now = datetime.now()
    data = {
        "source": PROFILE_URL,
        "source_label": "ВКонтакте",
        "updated": now.isoformat(timespec="minutes"),
        "updated_label": f"{now.day} {MONTHS[now.month - 1]} {now.year}",
        "posts": posts,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"saved {len(posts)} VK posts to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
