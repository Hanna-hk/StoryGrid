"""Steps 5 and 7: posting schedule, calendar file (.ics) with reminders, and the CSV/ZIP posting kit.

Default posting times follow widely published engagement benchmarks (Sprout Social / Hootsuite
"best times to post" studies): weekdays, mid-week strongest, LinkedIn in the morning, Instagram
late morning, X in the morning, TikTok in the evening. They are starting points; the client can
move every post.
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

BEST_TIME = {
    "linkedin": time(8, 30),
    "x": time(9, 30),
    "instagram": time(11, 0),
    "tiktok": time(18, 30),
}
# Which weekdays to use (Mon=0) for N idea-days per week. Mid-week first.
WEEKDAY_PATTERN = {
    1: [2],
    2: [1, 3],
    3: [1, 2, 3],
    4: [0, 1, 2, 3],
    5: [0, 1, 2, 3, 4],
    6: [0, 1, 2, 3, 4, 5],
    7: [0, 1, 2, 3, 4, 5, 6],
}
REMIND_MINUTES = (60, 10)


def slot_days(start: date, count: int, per_week: int) -> list[date]:
    pattern = WEEKDAY_PATTERN[max(1, min(7, per_week))]
    days: list[date] = []
    current = start
    while len(days) < count:
        if current.weekday() in pattern:
            days.append(current)
        current += timedelta(days=1)
    return days


def plan(idea_ids: list[int], channels_by_idea: dict[int, list[str]], start: date, per_week: int) -> dict[tuple[int, str], datetime]:
    """One idea per posting day; each platform at its own best hour that day."""
    out: dict[tuple[int, str], datetime] = {}
    for idea_id, day in zip(idea_ids, slot_days(start, len(idea_ids), per_week)):
        for channel in channels_by_idea.get(idea_id, []):
            out[(idea_id, channel)] = datetime.combine(day, BEST_TIME.get(channel, time(10, 0)))
    return out


def default_start(tz: str) -> date:
    today = datetime.now(ZoneInfo(tz)).date()
    return today + timedelta(days=1)


def to_utc(local: datetime, tz: str) -> datetime:
    return local.replace(tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)


def _ics_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def _fold(line: str) -> str:
    raw = line.encode("utf-8")
    if len(raw) <= 74:
        return line
    parts, current = [], b""
    for char in line:
        encoded = char.encode("utf-8")
        if len(current) + len(encoded) > 73:
            parts.append(current.decode("utf-8"))
            current = b""
        current += encoded
    parts.append(current.decode("utf-8"))
    return "\r\n ".join(parts)


def ics_calendar(events: list[dict], name: str) -> str:
    """events: {uid, start_utc, title, description, url}. Each gets two reminders (60 and 10 minutes before)."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Content Hub//Social schedule//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_ics_escape(name)}",
    ]
    for event in events:
        start = event["start_utc"].strftime("%Y%m%dT%H%M%SZ")
        end = (event["start_utc"] + timedelta(minutes=15)).strftime("%Y%m%dT%H%M%SZ")
        lines += [
            "BEGIN:VEVENT",
            f"UID:{event['uid']}",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{start}",
            f"DTEND:{end}",
            f"SUMMARY:{_ics_escape(event['title'])}",
            f"DESCRIPTION:{_ics_escape(event['description'])}",
        ]
        if event.get("url"):
            lines.append(f"URL:{event['url']}")
        for minutes in REMIND_MINUTES:
            lines += [
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:{_ics_escape(event['title'])}",
                f"TRIGGER:-PT{minutes}M",
                "END:VALARM",
            ]
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def schedule_csv(rows: list[dict]) -> str:
    """Generic bulk-upload sheet (date, time, platform, text, media file) for schedulers such as Buffer or Hootsuite."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["date", "time", "timezone", "platform", "post_text", "media_file", "idea"])
    for row in rows:
        writer.writerow([row["date"], row["time"], row["tz"], row["platform"], row["text"], row["media"], row["idea"]])
    return buffer.getvalue()
