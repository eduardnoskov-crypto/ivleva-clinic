# -*- coding: utf-8 -*-
"""
Собирает последние публичные посты и клипы со страницы ВКонтакте клиники
и сохраняет их в site/assets/data/vk-posts.json.

Запуск: python fetch_vk_posts.py

Скрипт объединяет новые публикации с уже сохранёнными: посты не пропадают,
когда уходят с первой страницы ВКонтакте.
"""
from __future__ import annotations

import html
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "site" / "assets" / "data" / "vk-posts.json"

PROFILE_URL = "https://vk.ru/id463800093"
SOURCE_URL = "https://vk.com/id463800093"
LITE_URL = "https://vk.com/id463800093"
FULL_URL = "https://vk.com/id463800093"
USER_AGENT = "Twitterbot/1.0"
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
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


def clean_text(value: str, multiline: bool = False) -> str:
    value = html.unescape(value or "")
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = re.sub(r"[ \t]+", " ", value)
    if multiline:
        value = re.sub(r" *\n *", "\n", value)
        value = re.sub(r"\n{3,}", "\n\n", value)
    else:
        value = re.sub(r"\s+", " ", value)
    value = re.sub(r"\s*Показать полностью\s*$", "", value, flags=re.I)
    return value.strip()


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


def date_from_timestamp(value: int) -> tuple[str | None, str | None]:
    try:
        date = datetime.fromtimestamp(int(value), tz=timezone(timedelta(hours=5))).date()
    except (TypeError, ValueError, OSError):
        return None, None
    return date.isoformat(), f"{date.day} {MONTHS[date.month - 1]} {date.year}"


def image_score(img) -> int:
    try:
        width = int(img.get("width") or 0)
        height = int(img.get("height") or 0)
    except (TypeError, ValueError):
        width = height = 0
    return width * height


def parse_wall_posts() -> list[dict]:
    response = requests.get(
        LITE_URL,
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

        date_iso = date_label = None
        for link in node.find_all("a", href=True):
            if re.search(r"\d{1,2}-\d{1,2}-\d{4}", link.get_text(" ", strip=True)):
                date_iso, date_label = parse_date(link.get_text(" ", strip=True))
                break

        if not date_iso:
            continue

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
                "is_video": False,
                "video_embed": None,
            }
        )

    return posts


def parse_clips() -> list[dict]:
    response = requests.get(
        FULL_URL,
        headers={"User-Agent": BROWSER_USER_AGENT, "Accept-Language": "ru-RU,ru;q=0.9"},
        timeout=30,
    )
    response.raise_for_status()

    content_type = response.headers.get("content-type", "").lower()
    if "1251" in content_type:
        raw = response.content.decode("cp1251", errors="replace")
    else:
        try:
            raw = response.content.decode("utf-8")
        except UnicodeDecodeError:
            raw = response.content.decode("cp1251", errors="replace")

    posts: list[dict] = []
    position = 0
    decoder = json.JSONDecoder()
    while True:
        start = raw.find('{"files":', position)
        if start < 0:
            break
        try:
            item, end = decoder.raw_decode(raw, start)
        except json.JSONDecodeError:
            position = start + 9
            continue
        position = end

        if item.get("type") != "short_video":
            continue
        wall_post_id = item.get("wall_post_id")
        if not wall_post_id:
            continue

        date_iso, date_label = date_from_timestamp(item.get("date"))
        if not date_iso:
            continue

        text = clean_text(item.get("description") or "", multiline=True)
        if not text:
            text = "Видео из ВКонтакте"

        previews = item.get("first_frame") or item.get("image") or []
        best = None
        best_score = -1
        for preview in previews:
            score = int(preview.get("width") or 0) * int(preview.get("height") or 0)
            if score > best_score:
                best = preview
                best_score = score

        images = [best.get("url")] if best and best.get("url") else []
        lowered = text.lower()
        post_id = f"463800093_{wall_post_id}"
        posts.append(
            {
                "id": post_id,
                "url": f"https://vk.ru/wall{post_id}",
                "date": date_iso,
                "date_label": date_label,
                "text": text,
                "images": images,
                "is_event": any(word in lowered for word in EVENT_WORDS),
                "is_video": True,
                "video_embed": item.get("player"),
            }
        )

    return posts


def load_existing_data() -> dict:
    if not OUT.exists():
        return {}
    try:
        data = json.loads(OUT.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def merge_post(existing: dict | None, incoming: dict) -> dict:
    if not existing:
        return incoming
    # Keep already published media stable: VK preview URLs can contain
    # short-lived signatures and would otherwise create a diff on every run.
    if existing.get("images"):
        incoming["images"] = existing["images"]
    if existing.get("video_embed"):
        incoming["video_embed"] = existing["video_embed"]
    return incoming


def post_number(post: dict) -> int:
    match = re.search(r"_(\d+)$", str(post.get("id") or ""))
    return int(match.group(1)) if match else 0


def main() -> None:
    old_data = load_existing_data()
    old_posts = old_data.get("posts") if isinstance(old_data.get("posts"), list) else []

    wall_posts = parse_wall_posts()
    try:
        clips = parse_clips()
    except Exception as error:  # Keep the existing feed if clips are unavailable.
        print(f"clips unavailable: {error}")
        clips = []

    merged: dict[str, dict] = {
        post.get("id"): post
        for post in old_posts
        if isinstance(post, dict) and post.get("id")
    }
    for post in wall_posts + clips:
        post_id = post.get("id")
        if not post_id:
            continue
        merged[post_id] = merge_post(merged.get(post_id), post)

    posts = sorted(
        merged.values(),
        key=lambda post: (post.get("date") or "", post_number(post)),
        reverse=True,
    )

    changed = posts != old_posts
    if old_data.get("updated") and not changed:
        updated = old_data["updated"]
        updated_label = old_data.get("updated_label") or f"{datetime.now().day} {MONTHS[datetime.now().month - 1]} {datetime.now().year}"
    else:
        now = datetime.now()
        updated = now.isoformat(timespec="minutes")
        updated_label = f"{now.day} {MONTHS[now.month - 1]} {now.year}"

    data = {
        "source": PROFILE_URL,
        "source_label": "ВКонтакте",
        "updated": updated,
        "updated_label": updated_label,
        "posts": posts,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"saved {len(posts)} VK posts to {OUT.relative_to(ROOT)} "
        f"(wall: {len(wall_posts)}, clips: {len(clips)}, changed: {changed})"
    )


if __name__ == "__main__":
    main()
