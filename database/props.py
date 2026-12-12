FIELDS = ["name", "category_id", "description", "quantity", "condition", "availability", "photo_path",
          "storage_place", "notes", "acquired_on", "cost", "shop_url"]


def save_prop(db, prop_id: str, data: dict):
    row = {k: data.get(k) for k in FIELDS}
    row["quantity"] = data.get("quantity") if data.get("quantity") is not None else 1  # NOT NULL columns
    row["availability"] = data.get("availability") or "in_stock"
    db.table("props").upsert({"id": prop_id, **row}, on_conflict="id").execute()


def set_quantity(db, prop_id: str, qty: int):
    db.table("props").update({"quantity": max(0, qty)}).eq("id", prop_id).execute()


def delete_prop(db, prop_id: str):
    """Fails (by design) if the prop appears in the performance journal — history must stay readable."""
    db.table("props").delete().eq("id", prop_id).execute()
