import json
from datetime import datetime, timezone

from database.connection import load_snapshot


def export_json(db) -> str:
    """All rows of all tables. Files in Storage are not included (the backup keeps their paths)."""
    snap = load_snapshot(db)
    snap["_meta"] = {"app": "MagicBook", "exported_at": datetime.now(timezone.utc).isoformat(), "version": 1}
    return json.dumps(snap, ensure_ascii=False, indent=1, default=str)


def restore_json(db, text: str):
    data = json.loads(text)
    if data.get("_meta", {}).get("app") != "MagicBook":
        raise ValueError("Это не файл резервной копии MagicBook")
    db.rpc("restore_backup", {"p": data}).execute()
