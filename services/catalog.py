"""Joins the raw table rows into the objects the pages work with. Pure: no database, no Streamlit.
Naming: d["routines"] are the user's «Программы» (legacy table names); d["combos"] are the new «Рутины»."""
from collections import defaultdict

from services.progress import mastery, season_progress
from services.statistics import overall_rating
from utils.constants import ALL_CRITERIA, SEASON_EVENT_LABELS
from utils.helpers import parse_ts


def build(snap: dict) -> dict:
    cats = {c["id"]: c for c in snap["categories"]}
    by_trick = lambda rows: _group(rows, "trick_id")
    formats, links = by_trick(snap["trick_formats"]), by_trick(snap["trick_props"])
    videos, perfs = by_trick(snap["videos"]), by_trick(snap["performances"])
    ratings = {r["trick_id"]: r for r in snap["trick_ratings"]}
    combo_count = defaultdict(int)
    for ct in snap["combo_tricks"]:
        combo_count[ct["trick_id"]] += 1

    props = {}
    for p in snap["props"]:
        props[p["id"]] = {**p, "category_name": cats[p["category_id"]]["name"], "trick_ids": [], "gimmick_ids": []}
    for p in props.values():
        if p["parent_prop_id"] in props:
            props[p["parent_prop_id"]]["gimmick_ids"].append(p["id"])
        else:
            p["parent_prop_id"] = None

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
            "mastery": mastery(len(mine)),
            "ratings": {k: r.get(k) for k in ALL_CRITERIA}, "rating": rating, "rating_filled": filled,
            "rating_total": sum(r.get(k) is not None for k in ALL_CRITERIA),
            "routine_ok": bool(t.get("routine_ok")), "routine_multi": bool(t.get("routine_multi")),
            "combo_count": combo_count[t["id"]],
            "has_video": bool(videos.get(t["id"])), "has_tutorial": bool(t.get("tutorial_url")),
        }

    shows = {s["id"]: s for s in snap["show_events"]}
    perf_props = defaultdict(list)
    for pp in snap["performance_props"]:
        perf_props[pp["performance_id"]].append(pp["prop_id"])
    performances = [{**p, "trick_name": tricks[p["trick_id"]]["name"], "prop_ids": perf_props.get(p["id"], []),
                     "show_title": shows[p["show_event_id"]]["title"] if p.get("show_event_id") in shows else None}
                    for p in sorted(snap["performances"], key=lambda x: parse_ts(x["performed_at"]), reverse=True)]
    perf_by_id = {p["id"]: p for p in performances}
    return {"categories": cats, "tricks": tricks, "props": props, "performances": performances,
            "performance_props": snap["performance_props"], "routines": snap["routines"],
            "routine_tricks": snap["routine_tricks"], "combos": snap["combos"], "combo_tricks": snap["combo_tricks"],
            "show_events": shows, **_seasons(snap, tricks, perf_by_id, shows)}


def _seasons(snap, tricks, perf_by_id, shows) -> dict:
    """`season` is the active one (or None) with its points, level and history; `past_seasons` are archived, newest first."""
    def detail(e):
        if e["kind"] == "learned":
            return tricks[e["trick_id"]]["name"] if e["trick_id"] in tricks else ""
        if e["kind"] == "performance":
            return perf_by_id[e["performance_id"]]["trick_name"] if e["performance_id"] in perf_by_id else ""
        return shows[e["show_event_id"]]["title"] if e["show_event_id"] in shows else ""

    by_season = defaultdict(list)
    for e in snap["season_events"]:
        by_season[e["season_id"]].append({**e, "label": SEASON_EVENT_LABELS[e["kind"]], "detail": detail(e)})
    out, past = None, []
    for s in sorted(snap["seasons"], key=lambda s: s["number"], reverse=True):
        events = sorted(by_season[s["id"]], key=lambda e: e["created_at"], reverse=True)
        points = sum(e["points"] for e in events)
        if s["status"] == "active":
            out = {**s, "events": events, **season_progress(points)}
        else:
            past.append({**s, "points": s["final_points"] if s["final_points"] is not None else points})
    return {"season": out, "past_seasons": past}


def _group(rows, key):
    out = defaultdict(list)
    for r in rows:
        out[r[key]].append(r)
    return out
