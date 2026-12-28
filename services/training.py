"""Pure training rules. Training repetitions are deliberately independent of show/performance counts."""
from __future__ import annotations

ORDINARY_CHECKPOINTS = (1, 3, 5, 7, 10, 15, 20)
CARD_BASE_REPETITIONS = 10

GIMMICK_TYPES = {
    "double_face": "Двойное лицо",
    "rainbow_double_back": "Разноцветная с двойной рубашкой",
    "blank": "Пустая",
    "double_back": "Двойная рубашка",
    "duplicate": "Дубликат",
    "custom": "Свой гиммик",
}
# Backward-compatible alias: existing storage and training code still use this identifier.
SPECIAL_CARD_TYPES = GIMMICK_TYPES


def is_card_trick(trick: dict) -> bool:
    return trick.get("category_name") == "Карточные"


def checkpoint_state(repetitions: int) -> dict:
    value = max(0, min(20, int(repetitions or 0)))
    return {
        "repetitions": value,
        "completed": [n for n in ORDINARY_CHECKPOINTS if value >= n],
        "next": next((n for n in ORDINARY_CHECKPOINTS if n > value), None),
        "remaining": max(0, 20 - value),
        "learned": value >= 20,
    }


def card_training_state(repetitions: int, decks: list[dict], completed_deck_ids: set[str]) -> dict:
    base = max(0, min(CARD_BASE_REPETITIONS, int(repetitions or 0)))
    active = [d for d in decks if d.get("availability", "in_stock") == "in_stock" and int(d.get("quantity") or 0) > 0]
    done = [d for d in active if d["id"] in completed_deck_ids]
    pending = [d for d in active if d["id"] not in completed_deck_ids]
    return {
        "base_repetitions": base,
        "base_complete": base >= CARD_BASE_REPETITIONS,
        "base_remaining": max(0, CARD_BASE_REPETITIONS - base),
        "decks": active,
        "completed_decks": done,
        "pending_decks": pending,
        "learned": base >= CARD_BASE_REPETITIONS and not pending,
        "needs_practice": base >= CARD_BASE_REPETITIONS and bool(pending),
    }


def matches_required_cards(deck_cards: list[dict], requirements: list[dict]) -> bool:
    """A deck qualifies only when every required type/name exists in that exact deck."""
    labels = {(c.get("kind"), (c.get("custom_name") or "").strip().casefold()) for c in deck_cards}
    return all((r.get("kind"), (r.get("custom_name") or "").strip().casefold()) in labels for r in requirements)
