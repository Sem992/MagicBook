from database import props as dbprops, training as dbtraining, tricks as dbtricks
from database.connection import load_snapshot
from services import catalog
from tests.fake_supabase import FakeClient
from utils.helpers import new_id


def setup_db():
    FakeClient.reset()
    db = FakeClient.shared()
    db.auth.sign_up({"email": "training@example.test", "password": "test-password"})
    assert db.rpc("claim_owner", {}).execute().data
    return db


def category(db, name):
    return next(row["id"] for row in db.data["categories"] if row["name"] == name)


def test_practice_and_multiple_gimmicks_survive_snapshot_reload():
    db = setup_db()
    deck_id, trick_id = new_id(), new_id()
    dbprops.save_prop(db, deck_id, {"name": "Bicycle Standard", "category_id": category(db, "Колода карт"), "quantity": 1})
    dbt_payload = {"id": trick_id, "name": "Амбициозная карта", "category_id": category(db, "Карточные"),
                   "status": "new"}
    dbtricks.save_trick(db, dbt_payload)
    dbtraining.add_gimmicks(db, deck_id, ["double_face", "duplicate"], "Red Queen")
    dbtraining.set_requirements(db, trick_id, [{"kind": "duplicate"}])
    dbtraining.set_repetitions(db, trick_id, 10)
    dbtraining.mark_deck_practice(db, trick_id, deck_id, "Bicycle Standard", True)
    dbtraining.mark_deck_practice(db, trick_id, deck_id, "Bicycle Standard", True)

    view = catalog.build(load_snapshot(db))
    trick = view["tricks"][trick_id]
    assert trick["training"]["repetitions"] == 10
    assert trick["training_state"]["learned"] is True
    assert trick["special_card_requirements"][0]["kind"] == "duplicate"
    assert {x["kind"] for x in view["props"][deck_id]["special_cards"]} == {"double_face", "duplicate", "custom"}\n    assert next(x for x in view["props"][deck_id]["special_cards"] if x["kind"] == "custom")["custom_name"] == "Red Queen"
    assert len(trick["training_decks"]) == 1


def test_deleting_a_deck_keeps_practice_history_snapshot():
    db = setup_db()
    deck_id, trick_id = new_id(), new_id()
    dbprops.save_prop(db, deck_id, {"name": "Tally-Ho", "category_id": category(db, "Колода карт"), "quantity": 1})
    dbtricks.save_trick(db, {"id": trick_id, "name": "Фокус", "category_id": category(db, "Карточные"), "status": "new"})
    dbtraining.set_repetitions(db, trick_id, 10)
    dbtraining.mark_deck_practice(db, trick_id, deck_id, "Tally-Ho", True)
    dbprops.delete_prop(db, deck_id)
    row = db.data["trick_training_decks"][0]
    assert row["deck_prop_id"] is None and row["deck_name_snapshot"] == "Tally-Ho"
