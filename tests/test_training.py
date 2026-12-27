from services.training import (
    ORDINARY_CHECKPOINTS, card_training_state, checkpoint_state, matches_required_cards
)


def test_ordinary_checkpoints_and_completion():
    assert ORDINARY_CHECKPOINTS == (1, 3, 5, 7, 10, 15, 20)
    assert checkpoint_state(0)["next"] == 1
    assert checkpoint_state(4)["completed"] == [1, 3]
    assert checkpoint_state(19)["remaining"] == 1
    assert checkpoint_state(20)["learned"] is True
    assert checkpoint_state(999)["repetitions"] == 20


def test_card_training_waits_for_base_and_every_available_deck():
    decks = [{"id": "a", "quantity": 1}, {"id": "b", "quantity": 1}, {"id": "out", "quantity": 0}]
    state = card_training_state(10, decks, {"a"})
    assert state["base_complete"] is True
    assert [d["id"] for d in state["pending_decks"]] == ["b"]
    assert state["learned"] is False
    assert card_training_state(10, decks, {"a", "b"})["learned"] is True
    assert card_training_state(9, decks, {"a", "b"})["learned"] is False


def test_no_decks_is_not_a_stuck_state():
    state = card_training_state(10, [], set())
    assert state["learned"] is True and state["pending_decks"] == []


def test_special_card_matching_requires_every_type():
    cards = [{"kind": "duplicate"}, {"kind": "custom", "custom_name": "Red Queen"}]
    assert matches_required_cards(cards, [{"kind": "duplicate"}])
    assert matches_required_cards(cards, [{"kind": "duplicate"}, {"kind": "custom", "custom_name": "red queen"}])
    assert not matches_required_cards(cards, [{"kind": "blank"}])
