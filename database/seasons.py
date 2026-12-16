def start_next(db, name_ru: str, name_en: str, level: int):
    """Archives the active season with its frozen totals and opens the next one from zero."""
    db.rpc("start_next_season", {"p_name_ru": name_ru, "p_name_en": name_en, "p_level": level}).execute()
