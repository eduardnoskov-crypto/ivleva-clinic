# -*- coding: utf-8 -*-
"""Ежедневный отчёт по звонкам клиники «Ивлева» (сервис «Простые Звонки»).

Скрипт входит в личный кабинет cloud3.prostiezvonki.ru, забирает журнал
звонков за выбранный день (по умолчанию — вчера, часовой пояс Челябинска)
и сохраняет отчёт в Markdown, HTML и Excel.

Учётные данные не хранятся в репозитории. Скрипт берёт их из переменных
окружения PZ_LOGIN / PZ_PASSWORD либо из локального файла
%LOCALAPPDATA%\\ivleva-call-report\\credentials.json.

Для отправки краткого отчёта в MAX через Bot API используется флаг --send-max.
Нужны переменные окружения MAX_BOT_TOKEN и MAX_RECIPIENTS_JSON — JSON-список
получателей вида [{"phone":"+79068657777","user_id":123}, ...] или объект
{"+79068657777": {"user_id": 123}}. У каждого получателя должен быть user_id
или chat_id. В GitHub Actions эти значения хранятся в секретах репозитория.

Для отправки письма используется флаг --send-email. По умолчанию письмо
отправляется с eduardnoskov@gmail.com на ivlevaestetika@gmail.com через
smtp.gmail.com:465 (SSL), нужен SMTP_PASSWORD (пароль приложения).
Адрес получателя задаётся в REPORT_EMAIL_TO (можно несколько через запятую).
Параметры SMTP можно переопределить через SMTP_HOST, SMTP_PORT,
SMTP_SECURITY (ssl/starttls), SMTP_USER, SMTP_FROM.

Примеры:
    python call_report.py
    python call_report.py --date 2026-12-17
    python call_report.py --today --print
    python call_report.py --send-max --out-dir ./reports
    python call_report.py --send-email --out-dir ./reports
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import smtplib
import sys
import time as time_module
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

import requests

BASE_URL = "https://cloud3.prostiezvonki.ru"
TZ = timezone(timedelta(hours=5), "UTC+05:00")
DEFAULT_SUCCESS_SECONDS = 15  # резервное значение; фактическое берём из настроек сервиса
DEFAULT_OUT_DIR = Path.home() / "OneDrive" / "Documents" / "Ивлева" / "Отчеты по звонкам"
DEFAULT_CREDENTIALS = (
    Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
    / "ivleva-call-report"
    / "credentials.json"
)
NETWORK_TIMEOUT = 30
NETWORK_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 5

MONTHS = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]
WEEKDAYS = [
    "понедельник", "вторник", "среда", "четверг",
    "пятница", "суббота", "воскресенье",
]
WEEKDAYS_SHORT = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]


def load_credentials() -> tuple[str, str]:
    login = os.environ.get("PZ_LOGIN") or os.environ.get("PROSTIE_ZVONKI_LOGIN")
    password = os.environ.get("PZ_PASSWORD") or os.environ.get("PROSTIE_ZVONKI_PASSWORD")
    if login and password:
        return login, password

    cred_path = Path(os.environ.get("IVLEVA_CALL_REPORT_CREDENTIALS", str(DEFAULT_CREDENTIALS)))
    if cred_path.exists():
        data = json.loads(cred_path.read_text(encoding="utf-8"))
        login = data.get("login")
        password = data.get("password")
        if login and password:
            return str(login), str(password)

    raise SystemExit(
        "Не найдены учётные данные. Задайте PZ_LOGIN/PZ_PASSWORD или создайте файл "
        f"{cred_path} с полями login и password."
    )


def is_retryable_request_error(exc: Exception) -> bool:
    if isinstance(exc, requests.HTTPError):
        response = exc.response
        status = getattr(response, "status_code", 0)
        return status == 429 or 500 <= status < 600
    return isinstance(exc, requests.RequestException)


def is_retryable_smtp_error(exc: Exception) -> bool:
    if isinstance(exc, (smtplib.SMTPAuthenticationError, smtplib.SMTPRecipientsRefused)):
        return False
    return isinstance(exc, (smtplib.SMTPException, OSError))


def call_with_retries(
    description: str,
    func,
    *,
    attempts: int = NETWORK_ATTEMPTS,
    delay: float = RETRY_DELAY_SECONDS,
    retry_if=None,
):
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            return func()
        except Exception as exc:
            last_error = exc
            retryable = retry_if(exc) if retry_if else True
            if not retryable:
                raise RuntimeError(f"{description}: {type(exc).__name__}: {exc}") from exc
            if attempt >= attempts:
                break
            wait = delay * attempt
            print(
                f"{description}: попытка {attempt} из {attempts} не удалась "
                f"({type(exc).__name__}: {exc}); повтор через {wait:g} с.",
                file=sys.stderr,
            )
            time_module.sleep(wait)
    assert last_error is not None
    raise RuntimeError(
        f"{description}: не удалось после {attempts} попыток "
        f"({type(last_error).__name__}: {last_error})"
    ) from last_error


def _login_once(login: str, password: str) -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json",
            "Origin": BASE_URL,
            "Referer": f"{BASE_URL}/login/",
        }
    )
    response = session.post(
        f"{BASE_URL}/login/api/auth",
        json={"login": login, "password": password},
        timeout=NETWORK_TIMEOUT,
    )
    response.raise_for_status()
    if "jwt" not in session.cookies:
        raise RuntimeError("Не удалось войти в сервис «Простые Звонки»: нет cookie jwt.")
    return session


def make_session(login: str, password: str) -> requests.Session:
    return call_with_retries(
        "Вход в сервис «Простые Звонки»",
        lambda: _login_once(login, password),
        retry_if=is_retryable_request_error,
    )


def _fetch_users_once(session: requests.Session) -> list[dict]:
    response = session.get(f"{BASE_URL}/api/list/UsersReportable", timeout=NETWORK_TIMEOUT)
    response.raise_for_status()
    data = response.json()
    users: list[dict] = []
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict) or item.get("id") is None:
            continue
        name = " ".join(
            part for part in [str(item.get("name") or "").strip(), str(item.get("surname") or "").strip()]
            if part
        ).strip()
        users.append(
            {
                "id": int(item["id"]),
                "name": name or f"Пользователь {item['id']}",
                "role": str(item.get("role") or ""),
                "state": str(item.get("state") or ""),
            }
        )
    return users


def fetch_users(session: requests.Session) -> list[dict]:
    return call_with_retries(
        "Получение списка пользователей",
        lambda: _fetch_users_once(session),
        retry_if=is_retryable_request_error,
    )


def fetch_success_seconds(session: requests.Session) -> int:
    try:
        response = session.get(f"{BASE_URL}/api/current/parameters", timeout=NETWORK_TIMEOUT)
        response.raise_for_status()
        data = response.json()
        value = int(float(data.get("reports", {}).get("successSeconds", DEFAULT_SUCCESS_SECONDS)))
        return value if value > 0 else DEFAULT_SUCCESS_SECONDS
    except Exception:
        return DEFAULT_SUCCESS_SECONDS


def _fetch_calls_page(session: requests.Session, params: dict) -> dict:
    response = session.get(f"{BASE_URL}/api/history/calls", params=params, timeout=NETWORK_TIMEOUT)
    response.raise_for_status()
    data = response.json()
    return data if isinstance(data, dict) else {}


def fetch_calls_range(
    session: requests.Session,
    start: datetime,
    end: datetime,
    success_seconds: int = DEFAULT_SUCCESS_SECONDS,
) -> list[dict]:
    base_params = {
        "pageSize": 100,
        "durationAsSuccess": success_seconds,
        "dateFrom": start.isoformat(),
        "dateTo": end.isoformat(),
        "sortColumn": "date",
        "sortDirection": "asc",
    }

    calls: list[dict] = []
    seen: set[str] = set()
    page = 1
    total = None
    while page <= 100:
        params = dict(base_params, pageNumber=page)
        data = call_with_retries(
            f"Получение журнала звонков (страница {page})",
            lambda current_params=params: _fetch_calls_page(session, current_params),
            retry_if=is_retryable_request_error,
        )
        batch = data.get("calls", []) if isinstance(data, dict) else []
        total_raw = data.get("totalCount") if isinstance(data, dict) else None
        total = int(total_raw) if total_raw is not None else None

        for call in batch:
            call_id = str(call.get("id") or "")
            if call_id and call_id in seen:
                continue
            if call_id:
                seen.add(call_id)
            calls.append(call)

        if not batch:
            break
        if total is not None and len(calls) >= total:
            break
        if total is None and len(batch) < 100:
            break
        page += 1

    calls.sort(key=lambda c: str(c.get("startTimestamp") or ""))
    return calls


def parse_timestamp(value: str) -> datetime | None:
    if not value or str(value).startswith("0001-"):
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TZ)


def fmt_duration(seconds: float | int | None, empty: str = "0:00") -> str:
    if seconds is None:
        return empty
    total_seconds = int(round(float(seconds or 0)))
    sign = "-" if total_seconds < 0 else ""
    total_seconds = abs(total_seconds)
    hours, rem = divmod(total_seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{sign}{hours}:{minutes:02d}:{secs:02d}"
    return f"{sign}{minutes}:{secs:02d}"


def fmt_duration_avg(seconds: float | None, has_answered: bool) -> str:
    if not has_answered:
        return "—"
    return fmt_duration(seconds)


def fmt_percent(part: int, total: int) -> str:
    if not total:
        return "—"
    return f"{part / total * 100:.0f}%"


def fmt_phone(value: str | None) -> str:
    raw = str(value or "").strip()
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 11 and digits[0] in ("7", "8"):
        return f"+7 ({digits[1:4]}) {digits[4:7]}-{digits[7:9]}-{digits[9:11]}"
    if len(digits) == 10:
        return f"+7 ({digits[0:3]}) {digits[3:6]}-{digits[6:8]}-{digits[8:10]}"
    return raw or "—"


def normalize_phone(value: str | None) -> str:
    digits = re.sub(r"\D", "", str(value or ""))
    if len(digits) == 10:
        digits = "7" + digits
    return digits


def fmt_date_ru(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def direction_label(call: dict) -> str:
    return "Входящий" if int(call.get("direction") or 0) == 0 else "Исходящий"


def status_label(call: dict) -> str:
    return "Отвечен" if str(call.get("status") or "") == "successful" else "Неотвечен"


def new_stats() -> dict:
    return {
        "calls": 0,
        "incoming": 0,
        "incoming_answered": 0,
        "incoming_missed": 0,
        "outgoing": 0,
        "outgoing_success": 0,
        "answered_count": 0,
        "talk_total": 0,
        "first": None,
        "last": None,
    }


def calculate_stats(calls: list[dict], success_seconds: int = DEFAULT_SUCCESS_SECONDS) -> dict:
    stats = new_stats()
    for call in calls:
        start = parse_timestamp(call.get("startTimestamp") or "")
        duration = int(round(float(call.get("duration") or 0)))
        status = str(call.get("status") or "")
        answered = status == "successful"
        direction = int(call.get("direction") or 0)

        stats["calls"] += 1
        if direction == 0:
            stats["incoming"] += 1
            if answered:
                stats["incoming_answered"] += 1
            else:
                stats["incoming_missed"] += 1
        else:
            stats["outgoing"] += 1
            if answered and duration >= success_seconds:
                stats["outgoing_success"] += 1

        if answered:
            stats["answered_count"] += 1
            stats["talk_total"] += duration

        if start:
            stats["first"] = start if stats["first"] is None else min(stats["first"], start)
            stats["last"] = start if stats["last"] is None else max(stats["last"], start)

    stats["avg_talk"] = (
        stats["talk_total"] / stats["answered_count"] if stats["answered_count"] else None
    )
    return stats


def build_report(
    day: date,
    calls: list[dict],
    users: list[dict],
    success_seconds: int = DEFAULT_SUCCESS_SECONDS,
    callback_calls: list[dict] | None = None,
) -> dict:
    user_names = {int(u["id"]): u["name"] for u in users}
    for call in calls:
        uid = call.get("userId")
        if uid is not None and int(uid) not in user_names:
            name = str(call.get("user") or "").strip()
            user_names[int(uid)] = name or f"Пользователь {uid}"

    by_user_calls: dict[int, list[dict]] = defaultdict(list)
    for call in calls:
        uid = call.get("userId")
        if uid is not None:
            by_user_calls[int(uid)].append(call)

    user_ids = set(user_names.keys()) | set(by_user_calls.keys())
    all_stats = {uid: calculate_stats(by_user_calls.get(uid, []), success_seconds) for uid in user_ids}

    rows = []
    for uid, stats in all_stats.items():
        rows.append({"id": uid, "name": user_names.get(uid, f"Пользователь {uid}"), **stats})
    rows.sort(key=lambda r: (-r["calls"], r["name"].lower()))

    missed_incoming = [
        c for c in calls
        if int(c.get("direction") or 0) == 0 and str(c.get("status") or "") != "successful"
    ]
    missed_incoming.sort(key=lambda c: str(c.get("startTimestamp") or ""))

    missed_outgoing = [
        c for c in calls
        if int(c.get("direction") or 0) == 1 and str(c.get("status") or "") != "successful"
    ]
    missed_outgoing.sort(key=lambda c: str(c.get("startTimestamp") or ""))

    callback_source = callback_calls if callback_calls is not None else calls
    outgoing_by_number: dict[str, list[datetime]] = defaultdict(list)
    for call in callback_source:
        if int(call.get("direction") or 0) != 1:
            continue
        ts = parse_timestamp(call.get("startTimestamp") or "")
        number = normalize_phone(call.get("remoteNumber"))
        if ts and number:
            outgoing_by_number[number].append(ts)

    called_back = 0
    not_answered: list[dict] = []
    for call in missed_incoming:
        ts = parse_timestamp(call.get("startTimestamp") or "")
        number = normalize_phone(call.get("remoteNumber"))
        matched = bool(ts and number) and any(
            out_ts > ts for out_ts in outgoing_by_number.get(number, [])
        )
        if matched:
            called_back += 1
        else:
            not_answered.append(
                {
                    "time": ts.strftime("%H:%M") if ts else "—",
                    "number": fmt_phone(call.get("remoteNumber")),
                    "start": ts,
                }
            )

    totals = calculate_stats(calls, success_seconds)
    return {
        "day": day,
        "calls": calls,
        "rows": rows,
        "totals": totals,
        "missed_incoming": missed_incoming,
        "missed_outgoing": missed_outgoing,
        "called_back": called_back,
        "not_answered": not_answered,
        "user_names": user_names,
        "success_seconds": success_seconds,
    }


def build_short_report(report: dict) -> str:
    day: date = report["day"]
    totals = report["totals"]
    lines = [
        f"Дата: {day.strftime('%d.%m.%Y')}",
        f"Входящих: {totals['incoming']}",
        f"Отвечено сразу: {totals['incoming_answered']}",
        f"Перезвонено: {report['called_back']}",
    ]
    if report["not_answered"]:
        lines.append("Не отвечено:")
        for item in report["not_answered"]:
            lines.append(f"• {item['number']} — {item['time']}")
    else:
        lines.append("Не отвечено: нет")
    return "\n".join(lines)


def html_escape(value: object) -> str:
    return html.escape(str(value if value is not None else ""))


def build_markdown(report: dict, generated_at: datetime) -> str:
    day: date = report["day"]
    totals = report["totals"]
    rows = report["rows"]
    missed_in = report["missed_incoming"]
    missed_out = report["missed_outgoing"]

    lines: list[str] = []
    lines.append("# Отчёт по звонкам клиники «Ивлева»")
    lines.append("")
    lines.append(f"**Дата:** {fmt_date_ru(day)} ({WEEKDAYS[day.weekday()]})")
    lines.append(f"**Часовой пояс:** Челябинск, UTC+5")
    lines.append(f"**Сформирован:** {generated_at.strftime('%d.%m.%Y %H:%M')}")
    lines.append("")
    lines.append("## Итого по клинике")
    lines.append(f"- Всего звонков: **{totals['calls']}**")
    lines.append(
        f"- Входящие: **{totals['incoming']}** — отвечено {totals['incoming_answered']}, "
        f"пропущено {totals['incoming_missed']} ({fmt_percent(totals['incoming_answered'], totals['incoming'])})"
    )
    lines.append(
        f"- Исходящие: **{totals['outgoing']}** — успешных {totals['outgoing_success']} "
        f"({fmt_percent(totals['outgoing_success'], totals['outgoing'])})"
    )
    lines.append(f"- Средняя длительность разговора: **{fmt_duration_avg(totals['avg_talk'], totals['answered_count'] > 0)}**")
    lines.append(f"- Общее время разговоров: **{fmt_duration(totals['talk_total'])}**")
    lines.append("")
    lines.append("## По специалистам")
    lines.append("")
    lines.append("| Специалист | Всего | Входящие | Отвечено | Пропущено | % отв. | Исходящие | Успешных | % усп. | Ср. разговор | Общее время |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    str(row["name"]),
                    str(row["calls"]),
                    str(row["incoming"]),
                    str(row["incoming_answered"]),
                    str(row["incoming_missed"]),
                    fmt_percent(row["incoming_answered"], row["incoming"]),
                    str(row["outgoing"]),
                    str(row["outgoing_success"]),
                    fmt_percent(row["outgoing_success"], row["outgoing"]),
                    fmt_duration_avg(row["avg_talk"], row["answered_count"] > 0),
                    fmt_duration(row["talk_total"]),
                ]
            )
            + " |"
        )
    lines.append("")
    lines.append("## Пропущенные входящие")
    lines.append("")
    if missed_in:
        lines.append("| Время | Специалист | Номер | Линия | Ожидание |")
        lines.append("|---|---|---|---|---:|")
        for call in missed_in:
            start = parse_timestamp(call.get("startTimestamp") or "")
            lines.append(
                f"| {start.strftime('%H:%M') if start else '—'} | "
                f"{report['user_names'].get(int(call.get('userId') or 0), str(call.get('user') or '').strip() or '—')} | "
                f"{fmt_phone(call.get('remoteNumber'))} | {str(call.get('line') or '—')} | "
                f"{fmt_duration(call.get('answerTime') or 0)} |"
            )
    else:
        lines.append("_Пропущенных входящих нет._")
    lines.append("")
    lines.append("## Исходящие без ответа")
    lines.append("")
    if missed_out:
        lines.append("| Время | Специалист | Номер | Ожидание |")
        lines.append("|---|---|---|---:|")
        for call in missed_out:
            start = parse_timestamp(call.get("startTimestamp") or "")
            lines.append(
                f"| {start.strftime('%H:%M') if start else '—'} | "
                f"{report['user_names'].get(int(call.get('userId') or 0), str(call.get('user') or '').strip() or '—')} | "
                f"{fmt_phone(call.get('remoteNumber'))} | {fmt_duration(call.get('answerTime') or 0)} |"
            )
    else:
        lines.append("_Исходящих без ответа нет._")
    lines.append("")
    lines.append(
        "> Средняя длительность разговора считается по состоявшимся разговорам. "
        f"Успешный исходящий — отвеченный звонок длительностью от {report['success_seconds']} сек "
        "(настройка сервиса)."
    )
    lines.append("")
    return "\n".join(lines)


def build_html(report: dict, generated_at: datetime) -> str:
    day: date = report["day"]
    totals = report["totals"]
    rows = report["rows"]
    missed_in = report["missed_incoming"]
    missed_out = report["missed_outgoing"]

    def e(value: object) -> str:
        return html_escape(value)

    out: list[str] = []
    out.append("<!doctype html><html lang=\"ru\"><head><meta charset=\"utf-8\">")
    out.append("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">")
    out.append(f"<title>Звонки клиники «Ивлева» — {e(day.isoformat())}</title>")
    out.append(
        "<style>"
        "body{margin:0;padding:28px;background:#f7f1e9;color:#241a14;"
        "font:14px/1.55 Arial,Helvetica,sans-serif}"
        ".wrap{max-width:1180px;margin:0 auto;background:#fcfaf7;border:1px solid #e7d8c7;"
        "border-radius:18px;padding:28px}"
        "h1{margin:0 0 8px;font-size:26px}h2{margin:28px 0 12px;font-size:18px}"
        ".meta{color:#7b6b5e;font-size:12px;margin-bottom:8px}"
        ".cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:10px;margin:18px 0}"
        ".card{background:#f1e7db;border-radius:12px;padding:12px 14px}"
        ".card span{display:block;color:#7b6b5e;font-size:11px;text-transform:uppercase;letter-spacing:.06em}"
        ".card strong{display:block;font-size:22px;margin-top:3px}"
        "table{width:100%;border-collapse:collapse;font-size:12px;margin-top:8px}"
        "th,td{padding:8px 10px;border-bottom:1px solid #e7d8c7;text-align:left;vertical-align:top}"
        "th{background:#f1e7db;font-weight:700}td.num,th.num{text-align:right;white-space:nowrap}"
        ".note{color:#7b6b5e;font-size:12px;margin-top:18px}"
        ".empty{color:#7b6b5e;font-style:italic}"
        "@media(max-width:700px){body{padding:12px}.wrap{padding:16px;border-radius:12px}"
        "table{font-size:11px}th,td{padding:6px}}"
        "</style></head><body><div class=\"wrap\">"
    )
    out.append(f"<h1>Отчёт по звонкам клиники «Ивлева»</h1>")
    out.append(
        f"<div class=\"meta\">Дата: <strong>{e(fmt_date_ru(day))} ({e(WEEKDAYS[day.weekday()])})</strong> · "
        f"Челябинск, UTC+5 · сформирован {e(generated_at.strftime('%d.%m.%Y %H:%M'))}</div>"
    )
    out.append("<h2>Итого по клинике</h2><div class=\"cards\">")
    out.append(f"<div class=\"card\"><span>Всего звонков</span><strong>{totals['calls']}</strong></div>")
    out.append(
        f"<div class=\"card\"><span>Входящие</span><strong>{totals['incoming']}</strong>"
        f"<small>отвечено {totals['incoming_answered']} · пропущено {totals['incoming_missed']}</small></div>"
    )
    out.append(
        f"<div class=\"card\"><span>Исходящие</span><strong>{totals['outgoing']}</strong>"
        f"<small>успешных {totals['outgoing_success']} ({e(fmt_percent(totals['outgoing_success'], totals['outgoing']))})</small></div>"
    )
    out.append(
        f"<div class=\"card\"><span>Средний разговор</span><strong>{e(fmt_duration_avg(totals['avg_talk'], totals['answered_count'] > 0))}</strong>"
        f"<small>всего {e(fmt_duration(totals['talk_total']))}</small></div>"
    )
    out.append("</div>")

    out.append("<h2>По специалистам</h2><table><thead><tr>")
    headers = [
        "Специалист", "Всего", "Входящие", "Отвечено", "Пропущено", "% отв.",
        "Исходящие", "Успешных", "% усп.", "Ср. разговор", "Общее время",
    ]
    for i, header in enumerate(headers):
        cls = "" if i == 0 else " class=\"num\""
        out.append(f"<th{cls}>{e(header)}</th>")
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append(
            "<tr>"
            f"<td>{e(row['name'])}</td>"
            f"<td class=\"num\">{row['calls']}</td>"
            f"<td class=\"num\">{row['incoming']}</td>"
            f"<td class=\"num\">{row['incoming_answered']}</td>"
            f"<td class=\"num\">{row['incoming_missed']}</td>"
            f"<td class=\"num\">{e(fmt_percent(row['incoming_answered'], row['incoming']))}</td>"
            f"<td class=\"num\">{row['outgoing']}</td>"
            f"<td class=\"num\">{row['outgoing_success']}</td>"
            f"<td class=\"num\">{e(fmt_percent(row['outgoing_success'], row['outgoing']))}</td>"
            f"<td class=\"num\">{e(fmt_duration_avg(row['avg_talk'], row['answered_count'] > 0))}</td>"
            f"<td class=\"num\">{e(fmt_duration(row['talk_total']))}</td>"
            "</tr>"
        )
    out.append("</tbody></table>")

    out.append("<h2>Пропущенные входящие</h2>")
    if missed_in:
        out.append("<table><thead><tr><th>Время</th><th>Специалист</th><th>Номер</th><th>Линия</th><th class=\"num\">Ожидание</th></tr></thead><tbody>")
        for call in missed_in:
            start = parse_timestamp(call.get("startTimestamp") or "")
            out.append(
                f"<tr><td>{e(start.strftime('%H:%M') if start else '—')}</td>"
                f"<td>{e(report['user_names'].get(int(call.get('userId') or 0), str(call.get('user') or '').strip() or '—'))}</td>"
                f"<td>{e(fmt_phone(call.get('remoteNumber')))}</td>"
                f"<td>{e(call.get('line') or '—')}</td>"
                f"<td class=\"num\">{e(fmt_duration(call.get('answerTime') or 0))}</td></tr>"
            )
        out.append("</tbody></table>")
    else:
        out.append("<p class=\"empty\">Пропущенных входящих нет.</p>")

    out.append("<h2>Исходящие без ответа</h2>")
    if missed_out:
        out.append("<table><thead><tr><th>Время</th><th>Специалист</th><th>Номер</th><th class=\"num\">Ожидание</th></tr></thead><tbody>")
        for call in missed_out:
            start = parse_timestamp(call.get("startTimestamp") or "")
            out.append(
                f"<tr><td>{e(start.strftime('%H:%M') if start else '—')}</td>"
                f"<td>{e(report['user_names'].get(int(call.get('userId') or 0), str(call.get('user') or '').strip() or '—'))}</td>"
                f"<td>{e(fmt_phone(call.get('remoteNumber')))}</td>"
                f"<td class=\"num\">{e(fmt_duration(call.get('answerTime') or 0))}</td></tr>"
            )
        out.append("</tbody></table>")
    else:
        out.append("<p class=\"empty\">Исходящих без ответа нет.</p>")

    out.append(
        "<p class=\"note\">Средняя длительность разговора считается по состоявшимся разговорам. "
        f"Успешный исходящий — отвеченный звонок длительностью от {report['success_seconds']} сек (настройка сервиса). "
        "Подробный список всех звонков — в Excel-файле рядом.</p>"
    )
    out.append("</div></body></html>")
    return "".join(out)


def format_call_row(report: dict, call: dict) -> list[object]:
    start = parse_timestamp(call.get("startTimestamp") or "")
    uid = call.get("userId")
    name = report["user_names"].get(int(uid), str(call.get("user") or "").strip()) if uid is not None else ""
    return [
        start.strftime("%d.%m.%Y %H:%M:%S") if start else "—",
        name or "—",
        direction_label(call),
        fmt_phone(call.get("remoteNumber")),
        str(call.get("line") or "—"),
        str(call.get("pbx") or "—"),
        status_label(call),
        fmt_duration(call.get("duration") or 0),
        fmt_duration(call.get("answerTime") or 0),
        str(call.get("type") or ""),
        str(call.get("id") or ""),
        "есть" if call.get("recordLink") else "—",
    ]


def save_excel(report: dict, generated_at: datetime, path: Path) -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise SystemExit("Для Excel-отчёта нужен пакет openpyxl: pip install openpyxl") from exc

    day: date = report["day"]
    totals = report["totals"]
    rows = report["rows"]
    wb = Workbook()

    title_font = Font(bold=True, size=14, color="241A14")
    header_font = Font(bold=True, size=10, color="FCFAF7")
    header_fill = PatternFill("solid", fgColor="8B591E")
    section_font = Font(bold=True, size=11, color="241A14")
    wrap = Alignment(vertical="top", wrap_text=True)
    right = Alignment(horizontal="right", vertical="top")

    def style_header(ws, row_idx: int, col_count: int) -> None:
        for col in range(1, col_count + 1):
            cell = ws.cell(row=row_idx, column=col)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = wrap

    def set_widths(ws, widths: list[int]) -> None:
        for idx, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(idx)].width = width

    ws = wb.active
    ws.title = "Сводка"
    ws["A1"] = "Отчёт по звонкам клиники «Ивлева»"
    ws["A1"].font = title_font
    ws["A2"] = f"Дата: {fmt_date_ru(day)} ({WEEKDAYS[day.weekday()]})"
    ws["A3"] = f"Часовой пояс: Челябинск, UTC+5 · сформирован {generated_at.strftime('%d.%m.%Y %H:%M')}"
    ws["A5"] = "Итого по клинике"
    ws["A5"].font = section_font
    summary = [
        ("Всего звонков", totals["calls"]),
        ("Входящие", totals["incoming"]),
        ("Входящие отвеченные", totals["incoming_answered"]),
        ("Входящие пропущенные", totals["incoming_missed"]),
        ("% отвеченных входящих", fmt_percent(totals["incoming_answered"], totals["incoming"])),
        ("Исходящие", totals["outgoing"]),
        ("Исходящие успешные", totals["outgoing_success"]),
        ("% успешных исходящих", fmt_percent(totals["outgoing_success"], totals["outgoing"])),
        ("Средняя длительность разговора", fmt_duration_avg(totals["avg_talk"], totals["answered_count"] > 0)),
        ("Общее время разговоров", fmt_duration(totals["talk_total"])),
    ]
    r = 6
    for label, value in summary:
        ws.cell(row=r, column=1, value=label)
        ws.cell(row=r, column=2, value=value)
        r += 1

    r += 1
    ws.cell(row=r, column=1, value="По специалистам").font = section_font
    r += 1
    headers = [
        "Специалист", "Всего", "Входящие", "Отвечено", "Пропущено", "% отв.",
        "Исходящие", "Успешных", "% усп.", "Ср. разговор", "Общее время",
    ]
    for idx, header in enumerate(headers, start=1):
        ws.cell(row=r, column=idx, value=header)
    style_header(ws, r, len(headers))
    r += 1
    for row in rows:
        values = [
            row["name"], row["calls"], row["incoming"], row["incoming_answered"],
            row["incoming_missed"], fmt_percent(row["incoming_answered"], row["incoming"]),
            row["outgoing"], row["outgoing_success"],
            fmt_percent(row["outgoing_success"], row["outgoing"]),
            fmt_duration_avg(row["avg_talk"], row["answered_count"] > 0),
            fmt_duration(row["talk_total"]),
        ]
        for idx, value in enumerate(values, start=1):
            cell = ws.cell(row=r, column=idx, value=value)
            cell.alignment = right if idx > 1 else wrap
        r += 1
    r += 1
    ws.cell(
        row=r,
        column=1,
        value=(
            "Средняя длительность разговора считается по состоявшимся разговорам. "
            f"Успешный исходящий — отвеченный звонок длительностью от {report['success_seconds']} сек (настройка сервиса)."
        ),
    )
    set_widths(ws, [24, 10, 11, 11, 11, 9, 11, 11, 9, 13, 13])
    ws.freeze_panes = "A6"

    def add_call_sheet(title: str, calls: list[dict], empty_text: str) -> None:
        sheet = wb.create_sheet(title)
        if not calls:
            sheet["A1"] = empty_text
            return
        cols = [
            "Дата и время", "Специалист", "Направление", "Номер клиента", "Линия",
            "АТС", "Статус", "Разговор", "Ожидание", "Тип", "ID звонка", "Запись",
        ]
        for idx, col in enumerate(cols, start=1):
            sheet.cell(row=1, column=idx, value=col)
        style_header(sheet, 1, len(cols))
        for row_idx, call in enumerate(calls, start=2):
            values = format_call_row(report, call)
            for col_idx, value in enumerate(values, start=1):
                sheet.cell(row=row_idx, column=col_idx, value=value)
        set_widths(sheet, [20, 20, 13, 19, 18, 17, 12, 11, 11, 12, 20, 9])
        sheet.freeze_panes = "A2"

    add_call_sheet("Пропущенные входящие", report["missed_incoming"], "Пропущенных входящих нет.")
    add_call_sheet("Исходящие без ответа", report["missed_outgoing"], "Исходящих без ответа нет.")
    add_call_sheet("Все звонки", report["calls"], "Звонков за день нет.")

    wb.save(path)


def write_report(
    report: dict, generated_at: datetime, out_dir: Path, as_html: bool = True
) -> tuple[Path, Path, Path | None, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"Отчет_по_звонкам_{report['day'].isoformat()}"
    md_path = out_dir / f"{stem}.md"
    xlsx_path = out_dir / f"{stem}.xlsx"
    html_path = out_dir / f"{stem}.html"
    short_path = out_dir / f"Отчет_по_звонкам_КРАТКО_{report['day'].isoformat()}.txt"

    md_path.write_text(build_markdown(report, generated_at), encoding="utf-8")
    short_path.write_text(build_short_report(report), encoding="utf-8")
    save_excel(report, generated_at, xlsx_path)
    if as_html:
        html_path.write_text(build_html(report, generated_at), encoding="utf-8")
        return md_path, xlsx_path, html_path, short_path
    return md_path, xlsx_path, None, short_path


def load_max_delivery_config() -> tuple[str, list[dict]]:
    token = (os.environ.get("MAX_BOT_TOKEN") or os.environ.get("MAX_ACCESS_TOKEN") or "").strip()
    raw = (os.environ.get("MAX_RECIPIENTS_JSON") or os.environ.get("MAX_RECIPIENTS") or "").strip()
    if not token or not raw:
        return token, []

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit("MAX_RECIPIENTS_JSON: некорректный JSON.") from exc

    if isinstance(data, dict):
        items = []
        for phone, value in data.items():
            if isinstance(value, dict):
                item = dict(value)
                item.setdefault("phone", str(phone))
                items.append(item)
            else:
                items.append({"phone": str(phone), "user_id": value})
        data = items

    if not isinstance(data, list):
        raise SystemExit("MAX_RECIPIENTS_JSON должен быть списком получателей или объектом.")

    recipients: list[dict] = []
    for item in data:
        if isinstance(item, dict):
            rec: dict = {}
            if item.get("phone"):
                rec["phone"] = str(item["phone"])
            if item.get("user_id") is not None:
                rec["user_id"] = int(item["user_id"])
            if item.get("chat_id") is not None:
                rec["chat_id"] = int(item["chat_id"])
            if "user_id" in rec or "chat_id" in rec:
                recipients.append(rec)
        elif isinstance(item, (int, str)):
            recipients.append({"user_id": int(item)})

    return token, recipients


def send_max_report(report: dict, token: str, recipients: list[dict]) -> int:
    """Отправляет краткий отчёт получателям через MAX Bot API."""
    text = build_short_report(report)
    base_url = (os.environ.get("MAX_API_BASE_URL") or "https://platform-api2.max.ru").rstrip("/")
    session = requests.Session()
    session.headers.update(
        {
            "Authorization": token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
    )

    sent = 0
    failures: list[str] = []
    for idx, recipient in enumerate(recipients, start=1):
        params: dict[str, int] = {}
        if "user_id" in recipient:
            params["user_id"] = recipient["user_id"]
        elif "chat_id" in recipient:
            params["chat_id"] = recipient["chat_id"]
        else:
            failures.append(f"получатель {idx}: не указан user_id или chat_id")
            continue

        try:
            response = session.post(
                f"{base_url}/messages",
                params=params,
                json={"text": text},
                timeout=30,
            )
            if not response.ok:
                failures.append(f"получатель {idx}: HTTP {response.status_code}")
                continue
        except requests.RequestException as exc:
            failures.append(f"получатель {idx}: {type(exc).__name__}")
            continue

        sent += 1

    if failures:
        raise RuntimeError("Не удалось отправить отчёт в MAX: " + "; ".join(failures))
    return sent


def load_email_config() -> dict:
    user = (os.environ.get("SMTP_USER") or "eduardnoskov@gmail.com").strip()
    password = (os.environ.get("SMTP_PASSWORD") or os.environ.get("EMAIL_PASSWORD") or "").strip()
    sender = (os.environ.get("SMTP_FROM") or user).strip()
    host = (os.environ.get("SMTP_HOST") or "smtp.gmail.com").strip()
    raw_port = (os.environ.get("SMTP_PORT") or "465").strip()
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise SystemExit("SMTP_PORT должен быть числом.") from exc
    raw_security = (os.environ.get("SMTP_SECURITY") or ("ssl" if port == 465 else "starttls")).strip().lower()
    raw_to = (os.environ.get("REPORT_EMAIL_TO") or os.environ.get("EMAIL_TO") or "ivlevaestetika@gmail.com").strip()
    recipients = [item.strip() for item in re.split(r"[,;]+", raw_to) if item.strip()]
    return {
        "user": user,
        "password": password,
        "from": sender,
        "host": host,
        "port": port,
        "security": raw_security,
        "recipients": recipients,
    }


def send_email_report(
    report: dict,
    md_path: Path | None,
    xlsx_path: Path | None,
    short_path: Path | None = None,
    config: dict | None = None,
) -> int:
    """Отправляет краткий отчёт в теле письма и полные файлы XLSX/Markdown во вложениях."""
    cfg = config or load_email_config()
    if not cfg.get("password"):
        raise SystemExit("Для отправки на почту задайте SMTP_PASSWORD.")
    recipients = cfg.get("recipients") or []
    if not recipients:
        raise SystemExit("Не заданы получатели почты (REPORT_EMAIL_TO).")

    day: date = report["day"]
    message = EmailMessage()
    message["Subject"] = f"Отчёт по звонкам клиники «Ивлева» — {fmt_date_ru(day)}"
    message["From"] = cfg["from"]
    message["To"] = ", ".join(recipients)
    message.set_content(
        build_short_report(report)
        + "\n\nВо вложении: полный отчёт по звонкам (Excel и Markdown)."
    )

    attachments = [
        (xlsx_path, "application", "vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
        (md_path, "text", "markdown", "md"),
    ]
    for path, maintype, subtype, ext in attachments:
        if not path:
            continue
        file_path = Path(path)
        if not file_path.exists():
            continue
        message.add_attachment(
            file_path.read_bytes(),
            maintype=maintype,
            subtype=subtype,
            filename=f"call-report-{day.isoformat()}.{ext}",
        )

    def send_once() -> None:
        if cfg.get("security") == "starttls":
            with smtplib.SMTP(cfg["host"], cfg["port"], timeout=NETWORK_TIMEOUT) as smtp:
                smtp.starttls()
                smtp.login(cfg["user"], cfg["password"])
                smtp.send_message(message)
        else:
            with smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=NETWORK_TIMEOUT) as smtp:
                smtp.login(cfg["user"], cfg["password"])
                smtp.send_message(message)

    call_with_retries("Отправка письма", send_once, retry_if=is_retryable_smtp_error)

    return len(recipients)


def wait_until_local(target: str) -> None:
    """Ждёт указанное время ЧЧ:ММ по Челябинску (для расписания GitHub Actions)."""
    try:
        hours, minutes = (int(part) for part in target.split(":"))
    except Exception as exc:
        raise SystemExit("--wait-until ожидает время в формате ЧЧ:ММ.") from exc
    if not (0 <= hours <= 23 and 0 <= minutes <= 59):
        raise SystemExit("--wait-until ожидает время в формате ЧЧ:ММ.")
    now = datetime.now(TZ)
    target_dt = now.replace(hour=hours, minute=minutes, second=0, microsecond=0)
    if target_dt <= now:
        return
    remaining = int((target_dt - now).total_seconds())
    print(f"Ожидание до {hours:02d}:{minutes:02d} (Челябинск), {remaining // 60} мин.")
    while True:
        now = datetime.now(TZ)
        if now >= target_dt:
            break
        time_module.sleep(min(60, max(1, int((target_dt - now).total_seconds()))))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ежедневный отчёт по звонкам клиники «Ивлева».")
    parser.add_argument("--date", help="Дата отчёта в формате YYYY-MM-DD (по умолчанию — вчера).")
    parser.add_argument("--today", action="store_true", help="Сформировать отчёт за сегодня.")
    parser.add_argument("--out-dir", help="Папка для сохранения отчётов.")
    parser.add_argument("--print", dest="print_md", action="store_true", help="Вывести Markdown-отчёт в консоль.")
    parser.add_argument("--print-short", action="store_true", help="Вывести краткий отчёт для MAX в консоль.")
    parser.add_argument("--no-html", action="store_true", help="Не сохранять HTML-версию.")
    parser.add_argument(
        "--send-max",
        action="store_true",
        help="Отправить краткий отчёт получателям в MAX (MAX_BOT_TOKEN, MAX_RECIPIENTS_JSON).",
    )
    parser.add_argument(
        "--send-email",
        action="store_true",
        help="Отправить краткий отчёт письмом с файлами XLSX и Markdown (SMTP_PASSWORD, REPORT_EMAIL_TO).",
    )
    parser.add_argument(
        "--wait-until",
        help="Ожидать время ЧЧ:ММ по Челябинску перед формированием и отправкой отчёта.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.wait_until:
        wait_until_local(args.wait_until)
    today_local = datetime.now(TZ).date()
    if args.date:
        try:
            day = date.fromisoformat(args.date)
        except ValueError as exc:
            raise SystemExit("Неверный формат --date, нужен YYYY-MM-DD.") from exc
    elif args.today:
        day = today_local
    else:
        day = today_local - timedelta(days=1)

    out_dir = Path(args.out_dir).expanduser() if args.out_dir else DEFAULT_OUT_DIR
    generated_at = datetime.now(TZ)
    login, password = load_credentials()
    session = make_session(login, password)
    success_seconds = fetch_success_seconds(session)
    users = fetch_users(session)
    day_start = datetime.combine(day, time(0, 0), tzinfo=TZ)
    day_end = day_start + timedelta(days=1)
    # Захватываем также следующий день: так учитываются перезвоны утром
    # по вчерашним пропущенным заявкам.
    callback_end = day_end + timedelta(days=1)
    all_calls = fetch_calls_range(session, day_start, callback_end, success_seconds)
    calls = []
    for call in all_calls:
        ts = parse_timestamp(call.get("startTimestamp") or "")
        if ts is not None and day_start <= ts < day_end:
            calls.append(call)
    report = build_report(day, calls, users, success_seconds, callback_calls=all_calls)
    md_path, xlsx_path, html_path, short_path = write_report(
        report, generated_at, out_dir, as_html=not args.no_html
    )
    if args.print_md:
        print(build_markdown(report, generated_at))
    if args.print_short:
        print(build_short_report(report))
    if args.send_max:
        token, recipients = load_max_delivery_config()
        if not token or not recipients:
            raise SystemExit(
                "Для отправки в MAX задайте MAX_BOT_TOKEN и MAX_RECIPIENTS_JSON "
                "(список получателей с user_id или chat_id)."
            )
        sent = send_max_report(report, token, recipients)
        print(f"MAX: отправлено получателям {sent} из {len(recipients)}")
    if args.send_email:
        email_config = load_email_config()
        if not email_config.get("password") or not email_config.get("recipients"):
            raise SystemExit(
                "Для отправки на почту задайте SMTP_PASSWORD и REPORT_EMAIL_TO "
                "(по умолчанию адрес берётся из SMTP_USER)."
            )
        email_sent = send_email_report(
            report, md_path, xlsx_path, short_path, config=email_config
        )
        print(f"Email: отправлено получателям {email_sent}")
    print(f"Отчёт за {day.isoformat()}: {len(calls)} звонков")
    print(f"Markdown: {md_path}")
    print(f"Excel: {xlsx_path}")
    if html_path:
        print(f"HTML: {html_path}")
    print(f"Кратко: {short_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
