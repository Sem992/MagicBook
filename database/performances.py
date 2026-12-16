def save_performance(db, payload: dict) -> str:
    return db.rpc("save_performance", {"p": payload}).execute().data


def save_show(db, payload: dict) -> str:
    """A whole program / routine performed: one show event plus one journal row per trick that was really shown."""
    return db.rpc("save_show", {"p": payload}).execute().data


def delete_performance(db, performance_id: str):
    db.table("performances").delete().eq("id", performance_id).execute()


def delete_show(db, show_id: str):
    """Removes the show and, by cascade, its journal rows and season points."""
    db.table("show_events").delete().eq("id", show_id).execute()
