def save_rating(db, trick_id: str, ratings: dict):
    db.table("trick_ratings").upsert({"trick_id": trick_id, **ratings}, on_conflict="trick_id").execute()
