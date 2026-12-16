import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

_tz = timezone.utc


def set_tz(name):
    """Browser time zone (set by app.py on every run); falls back to UTC."""
    global _tz
    try:
        _tz = ZoneInfo(name) if name else timezone.utc
    except Exception:
        _tz = timezone.utc


def tz():
    return _tz


def new_id() -> str:
    return str(uuid.uuid4())


def parse_ts(value):
    """ISO string from PostgREST -> aware datetime (None stays None)."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def fmt_duration(sec) -> str:
    if not sec:
        return "—"
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h} ч {m:02d} мин"
    return f"{m} мин {s:02d} с" if s else f"{m} мин"


def fmt_date(value, with_time=False) -> str:
    d = parse_ts(value)
    if not d:
        return "—"
    d = d.astimezone(_tz)
    return d.strftime("%d.%m.%Y %H:%M" if with_time else "%d.%m.%Y")


def fmt_rating(value) -> str:
    return "—" if value is None else f"{value:.1f}".replace(".", ",")


def clean(text):
    """Empty / whitespace-only form input -> None, so optional fields stay NULL."""
    text = (text or "").strip()
    return text or None


def plural(n: int, one: str, few: str, many: str) -> str:
    n10, n100 = n % 10, n % 100
    if n10 == 1 and n100 != 11:
        return f"{n} {one}"
    if 2 <= n10 <= 4 and not 12 <= n100 <= 14:
        return f"{n} {few}"
    return f"{n} {many}"


def move_to(ids: list, item, position: int) -> list:
    """Moves `item` to the 1-based `position` (clamped); everything else shifts, numbering stays 1..n without gaps."""
    rest = [i for i in ids if i != item]
    rest.insert(min(max(position, 1), len(ids)) - 1, item)
    return rest
