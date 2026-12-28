import json

import pytest

from database import backup, performances as dbp, props as dbprops, ratings as dbr, tricks as dbt
from database.playlists import PROGRAMS, ROUTINES
from database import seasons as dbs
from database.connection import load_snapshot
from services import catalog, statistics as st
from tests.fake_supabase import APIError, FakeClient
from utils.helpers import new_id


@pytest.fixture
def db():
    FakeClient.reset()
    c = FakeClient.shared()
    c.auth.sign_up({"email": "me@x.io", "password": "pw"})
    assert c.rpc("claim_owner", {}).execute().data is True
    return c


def cat(db, name):
    return next(c["id"] for c in db.data["categories"] if c["name"] == name)


def view(db):
    return catalog.build(load_snapshot(db))


def make_trick(db, name="Амбициозная карта", **kw):
    tid = new_id()
    dbt.save_trick(db, {"id": tid, "name": name, "category_id": cat(db, "Карточные"), "status": "learning", **kw})
    return tid


def make_prop(db, name="Bicycle", category="Колода карт", **kw):
    pid = new_id()
    dbprops.save_prop(db, pid, {"name": name, "category_id": cat(db, category), "quantity": 1, **kw})
    return pid


def show(db, tid, props, when="2026-12-01T20:00:00+00:00"):
    pid = new_id()
    dbp.save_performance(db, {"id": pid, "trick_id": tid, "performed_at": when, "prop_ids": props})
    return pid


def test_main_scenario(db):
    deck, coin = make_prop(db), make_prop(db, "Монета Моргана", "Монеты")
    tid = make_trick(db, main_props=[deck], extra_props=[coin], formats=["closeup", "micro"], difficulty=3, duration_sec=180)
    v = view(db)["tricks"][tid]
    assert [p["name"] for p in v["main_props"]] == ["Bicycle"] and [p["name"] for p in v["extra_props"]] == ["Монета Моргана"]
    assert v["formats"] == ["closeup", "micro"] and v["plays"] == 0 and v["rating"] is None

    dbr.save_rating(db, tid, dict(effect=5, tech_difficulty=2, reliability=5, improv=3, appeal=5))
    r = view(db)["tricks"][tid]
    assert r["rating"] == 4.5 and r["rating_filled"] == 4 and r["rating_total"] == 5   # difficulty counted as filled, not in mean
    dbr.save_rating(db, tid, dict(effect=1, tech_difficulty=5, reliability=5, improv=3, appeal=5))   # change one criterion
    assert view(db)["tricks"][tid]["rating"] == 3.5

    p1, p2 = show(db, tid, [deck]), show(db, tid, [deck, coin], "2026-12-05T20:00:00+00:00")
    v = view(db)
    t = v["tricks"][tid]
    assert t["plays"] == 2 and t["last_played"].startswith("2026-12-05")
    props = list(v["props"].values())
    assert st.shows_by_prop_category(v["performances"], v["performance_props"], props) == {"Колода карт": 2, "Монеты": 1}

    dbp.save_performance(db, {"id": p2, "trick_id": tid, "performed_at": "2026-12-05T20:00:00+00:00", "prop_ids": [deck]})  # edit
    assert st.shows_by_prop_category(view(db)["performances"], view(db)["performance_props"], props) == {"Колода карт": 2}
    dbp.delete_performance(db, p1)
    assert view(db)["tricks"][tid]["plays"] == 1


def test_saving_twice_does_not_duplicate(db):
    tid = new_id()
    payload = {"id": tid, "name": "X", "category_id": cat(db, "МКР"), "status": "new"}
    dbt.save_trick(db, payload), dbt.save_trick(db, payload)
    pid = new_id()
    perf = {"id": pid, "trick_id": tid, "performed_at": "2026-12-01T20:00:00+00:00"}
    dbp.save_performance(db, perf), dbp.save_performance(db, perf)
    snap = load_snapshot(db)
    assert len(snap["tricks"]) == 1 and len(snap["performances"]) == 1


def test_editing_trick_replaces_props_and_formats(db):
    a, b = make_prop(db, "A"), make_prop(db, "B")
    tid = make_trick(db, main_props=[a], formats=["micro"])
    dbt.save_trick(db, {"id": tid, "name": "Новое имя", "category_id": cat(db, "Карточные"), "status": "learned",
                        "main_props": [b], "formats": ["stage"]})
    t = view(db)["tricks"][tid]
    assert t["name"] == "Новое имя" and t["status"] == "learned"
    assert [p["id"] for p in t["main_props"]] == [b] and t["formats"] == ["stage"]


def test_prop_in_journal_cannot_be_deleted_but_unused_can(db):
    used, free = make_prop(db, "used"), make_prop(db, "free")
    tid = make_trick(db, main_props=[used, free])
    show(db, tid, [used])
    with pytest.raises(APIError):
        dbprops.delete_prop(db, used)
    dbprops.delete_prop(db, free)
    assert [p["id"] for p in view(db)["tricks"][tid]["main_props"]] == [used]


def test_deleting_trick_removes_its_history_and_playlist_slots(db):
    tid = make_trick(db)
    show(db, tid, [])
    rid = new_id()
    PROGRAMS.save(db, rid, {"name": "Друзья"})
    PROGRAMS.add_trick(db, rid, tid, 1)
    dbt.add_video(db, tid, "v", url="https://youtu.be/x")
    dbt.delete_trick(db, tid)
    snap = load_snapshot(db)
    assert not snap["tricks"] and not snap["performances"] and not snap["routine_tricks"] and not snap["videos"]
    assert len(snap["routines"]) == 1 and not snap["season_events"]


def test_program_order_and_summary(db):
    deck = make_prop(db)
    a = make_trick(db, "A", main_props=[deck], duration_sec=120, status="learned")
    b = make_trick(db, "B", main_props=[deck], duration_sec=60, status="new", needs_prep=True)
    rid = new_id()
    PROGRAMS.save(db, rid, {"name": "Программа"})
    PROGRAMS.add_trick(db, rid, a, 1), PROGRAMS.add_trick(db, rid, b, 2)
    items = list(db.data["routine_tricks"])
    PROGRAMS.reorder(db, rid, [items[1]["id"], items[0]["id"]])
    v = view(db)
    ordered = sorted(v["routine_tricks"], key=lambda r: r["position"])
    assert [r["trick_id"] for r in ordered] == [b, a]
    s = st.playlist_summary(ordered, v["tricks"], v["props"])
    assert s["duration_sec"] == 180 and s["unique_props"] == 1 and {w["kind"] for w in s["warnings"]} == {"unlearned", "prep"}
    PROGRAMS.update_item(db, ordered[0]["id"], "открыть", 300)
    s = st.playlist_summary(view(db)["routine_tricks"], view(db)["tricks"], view(db)["props"])
    assert s["duration_sec"] == 420


def points(db):
    s = view(db)["season"]
    return s["points"], s["level"]


def test_season_points_are_events_and_idempotent(db):
    assert view(db)["season"]["number"] == 1 and points(db) == (0, 0)
    tid = make_trick(db, status="new")
    dbt.set_status(db, tid, "learned")
    dbt.set_status(db, tid, "learning"), dbt.set_status(db, tid, "learned")      # back and forth: still +1 once
    assert points(db) == (1, 0)
    pid = show(db, tid, [])
    dbp.save_performance(db, {"id": pid, "trick_id": tid, "performed_at": "2026-12-02T20:00:00+00:00", "prop_ids": []})  # edit
    assert points(db) == (4, 1)
    dbp.delete_performance(db, pid)
    assert points(db) == (1, 0)
    assert [e["label"] for e in view(db)["season"]["events"]] == ["Выучил фокус"]


def test_show_of_a_program_awards_5_plus_3_per_performed_trick(db):
    a, b, c = make_trick(db, "A"), make_trick(db, "B"), make_trick(db, "C")
    sid = new_id()
    payload = dict(id=sid, kind="program", program_id=None, combo_id=None, title="Вечер", performed_at="2026-12-03T19:00:00+00:00",
                   items=[dict(trick_id=a, prop_ids=[]), dict(trick_id=b, prop_ids=[])])      # c skipped
    dbp.save_show(db, payload), dbp.save_show(db, payload)                                  # double click
    v = view(db)
    assert points(db) == (11, 4) and v["tricks"][a]["plays"] == 1 and v["tricks"][c]["plays"] == 0
    with pytest.raises(APIError):
        dbp.save_show(db, {**payload, "id": new_id(), "items": []})
    dbp.delete_show(db, sid)
    assert points(db) == (0, 0) and not view(db)["performances"]


def test_routine_rules_and_deck_in_summary(db):
    deck = make_prop(db, "Колода")
    gimmick = make_prop(db, "Икар")
    dbprops.set_parent(db, gimmick, deck)
    ok = make_trick(db, "Годный", routine_ok=True, main_props=[gimmick])
    multi = make_trick(db, "Многократный", routine_ok=True, routine_multi=True)
    no = make_trick(db, "Не для рутин")
    r1, r2 = new_id(), new_id()
    ROUTINES.save(db, r1, {"name": "Р1"}), ROUTINES.save(db, r2, {"name": "Р2"})
    with pytest.raises(APIError, match="combo_trick_not_allowed"):
        ROUTINES.add_trick(db, r1, no, 1)
    ROUTINES.add_trick(db, r1, ok, 1), ROUTINES.add_trick(db, r1, multi, 2)
    with pytest.raises(APIError, match="combo_trick_in_use"):
        ROUTINES.add_trick(db, r2, ok, 1)                  # one-routine trick is taken
    with pytest.raises(APIError, match="combo_trick_in_use"):
        ROUTINES.add_trick(db, r1, multi, 3)               # never twice in one routine
    ROUTINES.add_trick(db, r2, multi, 1)
    v = view(db)
    assert v["tricks"][ok]["combo_count"] == 1 and v["tricks"][multi]["combo_count"] == 2
    items = [i for i in v["combo_tricks"] if i["combo_id"] == r1]
    s = st.playlist_summary(items, v["tricks"], v["props"])
    assert {p["name"] for p in s["props"]} == {"Икар", "Колода"}
    assert next(p for p in s["props"] if p["name"] == "Колода")["reasons"] == ["Икар"]
    dbprops.set_parent(db, gimmick, None)
    assert {p["name"] for p in st.playlist_summary(items, view(db)["tricks"], view(db)["props"])["props"]} == {"Икар"}


def test_deleting_deck_keeps_gimmick(db):
    deck, g = make_prop(db, "Колода"), make_prop(db, "Икар")
    dbprops.set_parent(db, g, deck)
    assert view(db)["props"][deck]["gimmick_ids"] == [g]
    dbprops.delete_prop(db, deck)
    assert view(db)["props"][g]["parent_prop_id"] is None


def test_next_season_archives_and_starts_from_zero(db):
    tid = make_trick(db)
    show(db, tid, [])
    mastery_before = view(db)["tricks"][tid]["mastery"]["level"]
    dbs.start_next(db, "Весна", "Spring", 1)
    v = view(db)
    assert v["season"]["number"] == 2 and v["season"]["points"] == 0 and v["season"]["name_en"] == "Spring"
    assert v["past_seasons"][0]["points"] == 3 and v["tricks"][tid]["mastery"]["level"] == mastery_before == 1


def test_video_needs_exactly_one_source(db):
    tid = make_trick(db)
    with pytest.raises(APIError):
        dbt.add_video(db, tid, "empty")
    dbt.add_video(db, tid, "mine", storage_path=f"{db.user}/videos/a.mp4")
    assert view(db)["tricks"][tid]["has_video"]


def test_backup_roundtrip(db):
    deck = make_prop(db)
    tid = make_trick(db, main_props=[deck])
    show(db, tid, [deck])
    dbr.save_rating(db, tid, dict(effect=4))
    dump = backup.export_json(db)
    assert json.loads(dump)["_meta"]["app"] == "MagicBook"
    for t in ("performance_props", "performances", "trick_props", "trick_ratings", "tricks", "props"):
        db.data[t] = []
    backup.restore_json(db, dump)
    t = view(db)["tricks"][tid]
    assert t["plays"] == 1 and t["rating"] == 4.0 and t["main_props"][0]["id"] == deck
    with pytest.raises(ValueError):
        backup.restore_json(db, "{}")


def test_second_account_is_locked_out(db):
    make_trick(db)
    db.auth.sign_out()
    db.auth.sign_up({"email": "eve@x.io", "password": "pw"})
    assert db.rpc("claim_owner", {}).execute().data is False
    assert load_snapshot(db)["tricks"] == []
    assert db.rpc("has_owner", {}).execute().data is True


def test_upload_goes_to_own_folder_only(db):
    db.storage.from_("magicbook").upload(f"{db.user}/videos/x.mp4", b"1")
    with pytest.raises(APIError):
        db.storage.from_("magicbook").upload("other/videos/x.mp4", b"1")
