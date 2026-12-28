"""Persistence helpers for deck gimmicks and practice progress."""

from services.training import GIMMICK_TYPES


def add_gimmicks(db, deck_prop_id: str, kinds: list[str], custom_name: str | None = None, notes: str | None = None):
    """Attach several built-in gimmicks and optionally one user-defined gimmick to a deck."""
    rows = []
    for kind in dict.fromkeys(kinds or []):
        if kind not in GIMMICK_TYPES or kind == "custom":
            raise ValueError("Выберите корректный тип гиммика")
        rows.append({"deck_prop_id": deck_prop_id, "kind": kind, "custom_name": None,
                     "notes": (notes or "").strip() or None})
    custom = (custom_name or "").strip()
    if custom:
        if len(custom) > 120:
            raise ValueError("Название гиммика должно быть не длиннее 120 символов")
        rows.append({"deck_prop_id": deck_prop_id, "kind": "custom", "custom_name": custom,
                     "notes": (notes or "").strip() or None})
    if not rows:
        raise ValueError("Выберите хотя бы один гиммик или укажите свой")
    db.table("prop_special_cards").insert(rows).execute()


def add_special_card(db, deck_prop_id: str, kind: str, custom_name: str | None = None, notes: str | None = None):
    """Backward-compatible single-gimmick insert."""
    name = (custom_name or "").strip() or None if kind == "custom" else None
    if kind == "custom" and not name:
        raise ValueError("Для собственного типа укажите название")
    db.table("prop_special_cards").insert({"deck_prop_id": deck_prop_id, "kind": kind,
                                            "custom_name": name, "notes": (notes or "").strip() or None}).execute()


def update_special_card(db, card_id: str, kind: str, custom_name: str | None = None, notes: str | None = None):
    name = (custom_name or "").strip() or None if kind == "custom" else None
    if kind == "custom" and not name:
        raise ValueError("Для собственного типа укажите название")
    db.table("prop_special_cards").update({"kind": kind, "custom_name": name,
                                            "notes": (notes or "").strip() or None}).eq("id", card_id).execute()


def delete_special_card(db, card_id: str):
    db.table("prop_special_cards").delete().eq("id", card_id).execute()


def set_requirements(db, trick_id: str, requirements: list[dict]):
    rows, seen = [], set()
    for item in requirements:
        kind = item["kind"]
        name = ((item.get("custom_name") or "").strip() or None) if kind == "custom" else None
        if kind == "custom" and not name:
            raise ValueError("Для собственного типа укажите название")
        key = (kind, (name or "").casefold())
        if key not in seen:
            seen.add(key)
            rows.append({"kind": kind, "custom_name": name})
    db.rpc("set_trick_special_requirements", {"p_trick": trick_id, "p_items": rows}).execute()


def set_repetitions(db, trick_id: str, repetitions: int):
    value = max(0, min(20, int(repetitions)))
    db.table("trick_training").upsert({"trick_id": trick_id, "repetitions": value}, on_conflict="trick_id").execute()


def mark_deck_practice(db, trick_id: str, deck_prop_id: str, deck_name: str, completed: bool):
    db.rpc("set_deck_practice", {"p_trick": trick_id, "p_deck": deck_prop_id,
                                 "p_name": deck_name, "p_completed": bool(completed)}).execute()
