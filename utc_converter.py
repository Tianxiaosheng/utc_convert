from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import json
import re


DEFAULT_TIMEZONES = [
    {"label": "UTC", "zone": "UTC"},
    {"label": "中国上海", "zone": "Asia/Shanghai"},
    {"label": "美国纽约", "zone": "America/New_York"},
    {"label": "英国伦敦", "zone": "Europe/London"},
    {"label": "日本东京", "zone": "Asia/Tokyo"},
    {"label": "UTC+8", "zone": "+08:00"},
]

EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)
TIMESTAMP_UNITS = {"s": 1_000_000_000, "us": 1_000, "ns": 1}
_OFFSET_RE = re.compile(r"^(?:UTC)?([+-])(\d{1,2})(?::?(\d{2}))?$", re.IGNORECASE)


@dataclass(frozen=True)
class TimestampResult:
    seconds: int
    microseconds: int
    nanoseconds: int
    utc_text: str


@dataclass(frozen=True)
class TimeParts:
    seconds: int
    microseconds: int
    nanosecond_remainder: int


@dataclass(frozen=True)
class DatetimeResult:
    utc_text: str
    local_text: str
    nanosecond_remainder: int
    parts: TimeParts


def parse_timezone(zone_text: str):
    zone = zone_text.strip()
    if not zone:
        raise ValueError("时区不能为空")

    if zone.upper() in {"UTC", "Z"}:
        return timezone.utc

    match = _OFFSET_RE.match(zone)
    if match:
        sign_text, hours_text, minutes_text = match.groups()
        hours = int(hours_text)
        minutes = int(minutes_text or "0")
        if hours > 23 or minutes > 59:
            raise ValueError(f"无效固定时区偏移: {zone_text}")
        sign = 1 if sign_text == "+" else -1
        offset = timedelta(hours=hours, minutes=minutes) * sign
        return timezone(offset, name=f"UTC{sign_text}{hours:02d}:{minutes:02d}")

    try:
        return ZoneInfo(zone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"未知时区: {zone_text}") from exc


def parse_datetime_text(value: str) -> datetime:
    text = value.strip()
    formats = [
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    raise ValueError("时间格式应为 YYYY-MM-DD HH:MM:SS 或 YYYY-MM-DD HH:MM:SS.ffffff")


def datetime_to_timestamps(datetime_text: str, zone_text: str) -> TimestampResult:
    tz = parse_timezone(zone_text)
    naive_dt = parse_datetime_text(datetime_text)
    local_dt = naive_dt.replace(tzinfo=tz)
    utc_dt = local_dt.astimezone(timezone.utc)
    ns = _datetime_to_epoch_nanoseconds(utc_dt)
    return TimestampResult(
        seconds=ns // 1_000_000_000,
        microseconds=ns // 1_000,
        nanoseconds=ns,
        utc_text=_format_datetime(utc_dt, include_zone=True),
    )


def timestamp_to_datetimes(value: int | str | Decimal, unit: str, target_zone_text: str) -> DatetimeResult:
    ns = _timestamp_value_to_nanoseconds(value, unit)
    utc_dt, remainder = _nanoseconds_to_datetime(ns)
    target_dt = utc_dt.astimezone(parse_timezone(target_zone_text))
    seconds, sub_second_ns = divmod(ns, 1_000_000_000)
    return DatetimeResult(
        utc_text=_format_datetime(utc_dt, include_zone=True),
        local_text=_format_datetime(target_dt, include_zone=True),
        nanosecond_remainder=remainder,
        parts=TimeParts(
            seconds=seconds,
            microseconds=sub_second_ns // 1_000,
            nanosecond_remainder=remainder,
        ),
    )


def load_timezones(path: str | Path = "timezones.json") -> list[dict[str, str]]:
    config_path = Path(path)
    if not config_path.exists():
        save_timezones(DEFAULT_TIMEZONES, config_path)
        return list(DEFAULT_TIMEZONES)

    with config_path.open("r", encoding="utf-8") as file:
        data: Any = json.load(file)

    if not isinstance(data, list):
        raise ValueError("timezones.json 应为列表")

    normalized = []
    for item in data:
        if not isinstance(item, dict) or not item.get("label") or not item.get("zone"):
            raise ValueError("每个时区配置必须包含 label 和 zone")
        normalized.append({"label": str(item["label"]), "zone": str(item["zone"])})
    return normalized


def save_timezones(timezones: list[dict[str, str]], path: str | Path = "timezones.json") -> None:
    config_path = Path(path)
    with config_path.open("w", encoding="utf-8") as file:
        json.dump(timezones, file, ensure_ascii=False, indent=2)


def _timestamp_value_to_nanoseconds(value: int | str | Decimal, unit: str) -> int:
    normalized_unit = unit.strip().lower()
    if normalized_unit not in TIMESTAMP_UNITS:
        raise ValueError("单位必须是 s、us 或 ns")

    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, AttributeError) as exc:
        raise ValueError("时间戳必须是数字") from exc

    ns = number * TIMESTAMP_UNITS[normalized_unit]
    if ns != ns.to_integral_value():
        raise ValueError("该时间戳精度超过纳秒，无法精确转换")
    return int(ns)


def _datetime_to_epoch_nanoseconds(value: datetime) -> int:
    utc_value = value.astimezone(timezone.utc)
    delta = utc_value - EPOCH_UTC
    return (
        delta.days * 86_400 * 1_000_000_000
        + delta.seconds * 1_000_000_000
        + delta.microseconds * 1_000
    )


def _nanoseconds_to_datetime(ns: int) -> tuple[datetime, int]:
    seconds, sub_second_ns = divmod(ns, 1_000_000_000)
    microseconds, remainder = divmod(sub_second_ns, 1_000)
    return EPOCH_UTC + timedelta(seconds=seconds, microseconds=microseconds), remainder


def _format_datetime(value: datetime, include_zone: bool = False) -> str:
    base = value.strftime("%Y-%m-%d %H:%M:%S.%f")
    if not include_zone:
        return base
    zone_name = value.tzname() or str(value.tzinfo)
    return f"{base} {zone_name}"
