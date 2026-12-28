"""Joins the raw table rows into the objects the pages work with. Pure: no database, no Streamlit.
Naming: d["routines"] are the user's «Программы» (legacy table names); d["combos"] are the new «Рутины»."""
from collections import defaultdict

from services.progress import mastery, season_progress
from services.training import card_training_state, checkpoint_state, is_card_trick, matches_required_cards
from services.statistics import overall_rating
from utils.constants import ALL_CRITERIA, DECK_CATEGORY, SEASON_EVENT_LABELS
from utils.helpers import parse_ts


def build(snap: dict) -> dict:
    cats = {c["id"]: c for c in snap["categories"]}
    by_trick = lambda rows: _group(rows, "trick_id")
    formats, links = by_trick(snap["trick_formats"]), by_trick(snap["trick_props"])
    videos, perfs = by_trick(snap["videos"]), by_trick(snap["performances"])
    ratings = {r["trick_id"]: r for r in snap["trick_ratings"]}
    special_cards = defaultdict(list)
    for card in snap.get("prop_special_cards", []):
        special_cards[card["deck_prop_id"]].append(card)
    requirements = defaultdict(list)
    for requirement in snap.get("trick_special_card_requirements", []):
        requirements[requirement["trick_id"]].append(requirement)
    training = {row["trick_id"]: row for row in snap.get("trick_training", [])}
    training_decks = defaultdict(list)
    for row in snap.get("trick_training_decks", []):
        training_decks[row["trick_id"]].append(row)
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

    for prop in props.values():
        prop["special_cards"] = special_cards.get(prop["id"], [])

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
            "special_card_requirements": requirements.get(t["id"], []),
            "training": training.get(t["id"]), "training_decks": training_decks.get(t["id"], []),
        }

    available_decks = [p for p in props.values() if p["category_name"] == DECK_CATEGORY
                       and p["availability"] == "in_stock" and int(p.get("quantity") or 0) > 0]
    for trick in tricks.values():
        row = trick["training"] or {}
        repetitions = int(row.get("repetitions") or 0)
        if row:
            if is_card_trick(trick):
                completed = {x["deck_prop_id"] for x in trick["training_decks"] if x.get("deck_prop_id") and x.get("completed_at")}
                reqs = trick["special_card_requirements"]
                eligible = [deck for deck in available_decks if matches_required_cards(deck.get("special_cards", []), reqs)]
                state = card_training_state(repetitions, eligible, completed)
                if reqs and not eligible:
                    state["learned"] = False
                    state["needs_suitable_deck"] = True
            else:
                state = checkpoint_state(repetitions)
            trick["training_state"] = state
            trick["stored_status"] = trick["status"]
            trick["status"] = "learned" if state["learned"] else ("learning" if repetitions or trick["training_decks"] else "new")
        else:
            trick["training_state"] = None
            trick["stored_status"] = trick["status"]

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
            "show_events": shows, "special_cards": [c for rows in special_cards.values() for c in rows], **_seasons(snap, tricks, perf_by_id, shows)}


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
