import json

import pytest

from database import backup, performances as dbp, props as dbprops, ratings as dbr, routines as dbro, tricks as dbt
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


def make_prop(db, name="Bicycle", category="Карты", **kw):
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

    dbr.save_rating(db, tid, dict(effect=5, ease=4, reliability=5, improv=3, appeal=5))
    assert view(db)["tricks"][tid]["rating"] == 4.4
    dbr.save_rating(db, tid, dict(effect=1, ease=4, reliability=5, improv=3, appeal=5))   # change one criterion
    assert view(db)["tricks"][tid]["rating"] == 3.6

    p1, p2 = show(db, tid, [deck]), show(db, tid, [deck, coin], "2026-12-05T20:00:00+00:00")
    v = view(db)
    t = v["tricks"][tid]
    assert t["plays"] == 2 and t["last_played"].startswith("2026-12-05")
    props = list(v["props"].values())
    assert st.shows_by_prop_category(v["performances"], v["performance_props"], props) == {"Карты": 2, "Монеты": 1}

    dbp.save_performance(db, {"id": p2, "trick_id": tid, "performed_at": "2026-12-05T20:00:00+00:00", "prop_ids": [deck]})  # edit
    assert st.shows_by_prop_category(view(db)["performances"], view(db)["performance_props"], props) == {"Карты": 2}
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


def test_deleting_trick_removes_its_history_and_routine_slots(db):
    tid = make_trick(db)
    show(db, tid, [])
    rid = new_id()
    dbro.save_routine(db, rid, {"name": "Друзья"})
    dbro.add_trick(db, rid, tid, 1)
    dbt.add_video(db, tid, "v", url="https://youtu.be/x")
    dbt.delete_trick(db, tid)
    snap = load_snapshot(db)
    assert not snap["tricks"] and not snap["performances"] and not snap["routine_tricks"] and not snap["videos"]
    assert len(snap["routines"]) == 1


def test_routine_order_and_summary(db):
    deck = make_prop(db)
    a = make_trick(db, "A", main_props=[deck], duration_sec=120, status="learned")
    b = make_trick(db, "B", main_props=[deck], duration_sec=60, status="new", needs_prep=True)
    rid = new_id()
    dbro.save_routine(db, rid, {"name": "Программа"})
    dbro.add_trick(db, rid, a, 1), dbro.add_trick(db, rid, b, 2)
    items = [r for r in db.data["routine_tricks"]]
    dbro.reorder(db, rid, [items[1]["id"], items[0]["id"]])
    v = view(db)
    ordered = sorted(v["routine_tricks"], key=lambda r: r["position"])
    assert [r["trick_id"] for r in ordered] == [b, a]
    s = st.routine_summary(ordered, v["tricks"])
    assert s["duration_sec"] == 180 and s["unique_props"] == 1 and {w["kind"] for w in s["warnings"]} == {"unlearned", "prep"}
    dbro.update_item(db, ordered[0]["id"], "открыть", 300)
    s = st.routine_summary(view(db)["routine_tricks"], view(db)["tricks"])
    assert s["duration_sec"] == 420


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
