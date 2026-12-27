"""Persistence helpers for deck special cards and practice progress."""
def add_special_card(db, deck_prop_id: str, kind: str, custom_name: str | None = None, notes: str | None = None):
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
