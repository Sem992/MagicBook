"""Joins the raw table rows into the objects the pages work with. Pure: no database, no Streamlit."""
from collections import defaultdict

from services.statistics import overall_rating
from utils.constants import RATING_CRITERIA
from utils.helpers import parse_ts


def build(snap: dict) -> dict:
    cats = {c["id"]: c for c in snap["categories"]}
    by_trick = lambda rows: _group(rows, "trick_id")
    formats, links = by_trick(snap["trick_formats"]), by_trick(snap["trick_props"])
    videos, perfs = by_trick(snap["videos"]), by_trick(snap["performances"])
    ratings = {r["trick_id"]: r for r in snap["trick_ratings"]}

    props = {}
    for p in snap["props"]:
        props[p["id"]] = {**p, "category_name": cats[p["category_id"]]["name"], "trick_ids": []}

    tricks = {}
    for t in snap["tricks"]:
        r = ratings.get(t["id"], {})
        rating, filled = overall_rating(r)
        mine = sorted(perfs.get(t["id"], []), key=lambda x: x["performed_at"], reverse=True)
        main = [props[l["prop_id"]] for l in links.get(t["id"], []) if l["role"] == "main" and l["prop_id"] in props]
        extra = [props[l["prop_id"]] for l in links.get(t["id"], []) if l["role"] == "extra" and l["prop_id"] in props]
        for p in main + extra:
            p["trick_ids"].append(t["id"])
        tricks[t["id"]] = {
            **t, "category_name": cats[t["category_id"]]["name"],
            "formats": sorted(f["format"] for f in formats.get(t["id"], [])),
            "main_props": main, "extra_props": extra, "prop_ids": [p["id"] for p in main + extra],
            "videos": sorted(videos.get(t["id"], []), key=lambda v: v["created_at"], reverse=True),
            "plays": len(mine), "last_played": mine[0]["performed_at"] if mine else None,
            "ratings": {k: r.get(k) for k in RATING_CRITERIA}, "rating": rating, "rating_filled": filled,
            "has_video": bool(videos.get(t["id"])), "has_tutorial": bool(t.get("tutorial_url")),
        }
    perf_props = defaultdict(list)
    for pp in snap["performance_props"]:
        perf_props[pp["performance_id"]].append(pp["prop_id"])
    performances = [{**p, "trick_name": tricks[p["trick_id"]]["name"], "prop_ids": perf_props.get(p["id"], [])}
                    for p in sorted(snap["performances"], key=lambda x: parse_ts(x["performed_at"]), reverse=True)]
    return {"categories": cats, "tricks": tricks, "props": props, "performances": performances,
            "performance_props": snap["performance_props"], "routines": snap["routines"],
            "routine_tricks": snap["routine_tricks"]}


def _group(rows, key):
    out = defaultdict(list)
    for r in rows:
        out[r[key]].append(r)
    return out
