def save_routine(db, routine_id: str, data: dict):
    row = {k: data.get(k) for k in ("name", "description", "show_type", "cover_path")}
    db.table("routines").upsert({"id": routine_id, **row}, on_conflict="id").execute()


def delete_routine(db, routine_id: str):
    db.table("routines").delete().eq("id", routine_id).execute()


def add_trick(db, routine_id: str, trick_id: str, position: int):
    db.table("routine_tricks").insert({"routine_id": routine_id, "trick_id": trick_id, "position": position}).execute()


def remove_trick(db, item_id: str):
    db.table("routine_tricks").delete().eq("id", item_id).execute()


def update_item(db, item_id: str, comment, duration_sec):
    db.table("routine_tricks").update({"comment": comment, "duration_sec": duration_sec}).eq("id", item_id).execute()


def reorder(db, routine_id: str, item_ids: list):
    db.rpc("reorder_routine", {"p_routine": routine_id, "p_items": item_ids}).execute()
