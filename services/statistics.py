"""All derived numbers. Nothing here is stored: counts and ratings are always computed from the journal and rating rows."""
from collections import Counter, defaultdict
from datetime import timedelta

from utils.constants import RATING_CRITERIA
from utils.helpers import parse_ts, tz


def difficulty_level(d):
    if d is None:
        return None
    return "easy" if d <= 2 else "medium" if d == 3 else "hard"


def overall_rating(r: dict):
    """(mean of the filled quality criteria rounded to 0.1, how many of the 13 are filled).
    Technical difficulty is not a quality criterion and never enters the mean. (None, 0) when nothing is filled."""
    vals = [r[k] for k in RATING_CRITERIA if r.get(k) is not None]
    return (round(sum(vals) / len(vals), 1), len(vals)) if vals else (None, 0)


def rank(tricks: list, key: str = "overall", reverse: bool = True) -> list:
    """Tricks that have a value come first, best first (`reverse=False` flips the direction); equal values ->
    more filled criteria wins, so a half-rated trick never outranks a fully rated one. Tricks without a value go last."""
    def val(t):
        return t["rating"] if key == "overall" else t["ratings"].get(key)
    rated = [t for t in tricks if val(t) is not None]
    rest = [t for t in tricks if val(t) is None]
    sign = -1 if reverse else 1
    rated.sort(key=lambda t: (sign * val(t), -t["rating_filled"], t["name"].lower()))
    return rated + sorted(rest, key=lambda t: t["name"].lower())


def rank_by_plays(tricks: list, most_first: bool = True) -> list:
    """Experience ranking: real shows only. Ties are broken by name so the order is stable."""
    sign = -1 if most_first else 1
    return sorted(tricks, key=lambda t: (sign * t["plays"], t["name"].lower()))


def period_start(period: str, now):
    days = {"week": 7, "month": 30, "year": 365}.get(period)
    return now - timedelta(days=days) if days else None


def in_period(perfs: list, period: str, now) -> list:
    start = period_start(period, now)
    return perfs if start is None else [p for p in perfs if parse_ts(p["performed_at"]) >= start]


def tricks_by_prop_category(tricks: list) -> dict:
    """Number of tricks that use at least one prop of each prop category."""
    c = Counter()
    for t in tricks:
        for cat in {p["category_name"] for p in t["main_props"] + t["extra_props"]}:
            c[cat] += 1
    return dict(c)


def _show_props(perfs, perf_props, props):
    by_id = {p["id"]: p for p in props}
    ids = {p["id"] for p in perfs}
    out = defaultdict(set)
    for pp in perf_props:
        if pp["performance_id"] in ids and pp["prop_id"] in by_id:
            out[pp["performance_id"]].add(pp["prop_id"])
    return out, by_id


def shows_by_prop_category(perfs, perf_props, props) -> dict:
    """Shows per prop category; a show with two props of one category counts once for it."""
    per_show, by_id = _show_props(perfs, perf_props, props)
    c = Counter()
    for prop_ids in per_show.values():
        for cat in {by_id[i]["category_name"] for i in prop_ids}:
            c[cat] += 1
    return dict(c)


def shows_by_prop(perfs, perf_props, props) -> list:
    per_show, by_id = _show_props(perfs, perf_props, props)
    c = Counter(by_id[i]["name"] for ids in per_show.values() for i in ids)
    return sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))


def monthly_activity(perfs: list) -> list:
    if not perfs:
        return []
    c = Counter(parse_ts(p["performed_at"]).astimezone(tz()).strftime("%Y-%m") for p in perfs)
    y, m = map(int, min(c).split("-"))
    ye, me = map(int, max(c).split("-"))
    out = []
    while (y, m) <= (ye, me):
        key = f"{y:04d}-{m:02d}"
        out.append((key, c.get(key, 0)))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def unavailable(p: dict) -> bool:
    return p["quantity"] <= 0 or p["availability"] != "in_stock"


def needed_props(tricks: list, props: dict) -> list:
    """Unique props for these tricks plus, for every gimmick, the specific deck it is tied to.
    A gimmick without a deck link adds nothing. Each prop appears once; `reasons` lists the gimmicks that pulled a deck in."""
    out = {}
    for t in tricks:
        for p in t["main_props"] + t["extra_props"]:
            out.setdefault(p["id"], {**p, "reasons": []})
            deck = props.get(p.get("parent_prop_id"))
            if deck:
                reasons = out.setdefault(deck["id"], {**deck, "reasons": []})["reasons"]
                if p["name"] not in reasons:
                    reasons.append(p["name"])
    return list(out.values())


def playlist_summary(items: list, tricks: dict, props: dict) -> dict:
    """A program or a routine: duration, unique props (with decks), and the warnings shown before a performance."""
    items = sorted(items, key=lambda i: i["position"])
    total, unknown, warnings = 0, 0, []
    for it in items:
        t = tricks[it["trick_id"]]
        dur = it.get("duration_sec") or t["duration_sec"]
        if dur:
            total += dur
        else:
            unknown += 1
        for p in t["main_props"] + t["extra_props"]:
            if unavailable(p):
                warnings.append(dict(kind="missing_prop", trick_id=t["id"],
                                     message=f"«{t['name']}»: нет в наличии — {p['name']}"))
        if t["needs_special_props"] and not t["prop_ids"]:
            warnings.append(dict(kind="missing_prop", trick_id=t["id"],
                                 message=f"«{t['name']}»: нужен специальный реквизит, в инвентаре он не указан"))
        if t["status"] == "new":
            warnings.append(dict(kind="unlearned", trick_id=t["id"], message=f"«{t['name']}»: ещё не изучен"))
        if t["needs_prep"]:
            warnings.append(dict(kind="prep", trick_id=t["id"], message=f"«{t['name']}»: нужна предварительная подготовка"))
    needed = needed_props([tricks[i["trick_id"]] for i in items], props)
    for p in needed:
        if p["reasons"] and unavailable(p):
            warnings.append(dict(kind="missing_deck", trick_id=None,
                                 message=f"Колода «{p['name']}» (нужна для: {', '.join(p['reasons'])}): нет в наличии"))
    return dict(count=len(items), duration_sec=total, unknown_duration=unknown, props=needed,
                unique_props=len(needed), warnings=warnings)
