from utils.constants import FORMATS
from services.statistics import difficulty_level


def _match(t: dict, f: dict) -> bool:
    if f.get("categories") and t["category_name"] not in f["categories"]:
        return False
    if f.get("formats") and not set(f["formats"]) & set(t["formats"]):
        return False
    if f.get("prep") == "none" and t["needs_prep"]:
        return False
    if f.get("prep") == "with" and not t["needs_prep"]:
        return False
    if f.get("special") == "without" and t["needs_special_props"]:
        return False
    if f.get("special") == "with" and not t["needs_special_props"]:
        return False
    if f.get("levels") and difficulty_level(t["difficulty"]) not in f["levels"]:
        return False
    if f.get("audiences") and not set(f["audiences"]) & set(t["audiences"]):
        return False
    if f.get("repeat") == "yes" and t["repeatable"] is not True:
        return False
    if f.get("repeat") == "no" and t["repeatable"] is not False:
        return False
    if f.get("statuses") and t["status"] not in f["statuses"]:
        return False
    if f.get("favorite") and not t["favorite"]:
        return False
    if f.get("has_video") and not t["has_video"]:
        return False
    if f.get("has_tutorial") and not t["has_tutorial"]:
        return False
    if f.get("prop_id") and f["prop_id"] not in t["prop_ids"]:
        return False
    return True


def _haystack(t: dict) -> str:
    parts = [t["name"], t["description"], t["category_name"], *(FORMATS[x] for x in t["formats"]),
             *(p["name"] for p in t["main_props"] + t["extra_props"])]
    return " ".join(p for p in parts if p).lower()


def filter_tricks(tricks: list, f: dict, query: str = "") -> list:
    words = (query or "").lower().split()
    return [t for t in tricks if _match(t, f) and all(w in _haystack(t) for w in words)]


def sort_tricks(tricks: list, key: str, desc: bool = False) -> list:
    """Missing values (no rating, no difficulty) go last in both directions."""
    def value(t):
        v = t["name"].lower() if key == "name" else t.get(key)
        return v
    have = [t for t in tricks if value(t) is not None]
    lack = [t for t in tricks if value(t) is None]
    return sorted(have, key=value, reverse=desc) + lack
