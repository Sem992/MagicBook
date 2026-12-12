def save_trick(db, payload: dict) -> str:
    return db.rpc("save_trick", {"p": payload}).execute().data


def delete_trick(db, trick_id: str):
    db.table("tricks").delete().eq("id", trick_id).execute()


def set_favorite(db, trick_id: str, value: bool):
    db.table("tricks").update({"favorite": value}).eq("id", trick_id).execute()


def set_status(db, trick_id: str, status: str):
    db.table("tricks").update({"status": status}).eq("id", trick_id).execute()


def add_video(db, trick_id: str, title: str, url=None, storage_path=None, kind="performance"):
    db.table("videos").insert({"trick_id": trick_id, "title": title, "url": url,
                               "storage_path": storage_path, "kind": kind}).execute()


def delete_video(db, video_id: str):
    db.table("videos").delete().eq("id", video_id).execute()


def add_category(db, kind: str, name: str):
    db.table("categories").insert({"kind": kind, "name": name, "sort": 100}).execute()


def delete_category(db, category_id: str):
    db.table("categories").delete().eq("id", category_id).execute()
