"""Supabase access. The client is per browser session and carries the signed-in user's token, so Row Level Security applies.
Only the publishable (anon) key is used here — never the service role key."""
import os

TABLES = ["categories", "tricks", "props", "trick_formats", "trick_props", "performances", "performance_props",
          "trick_ratings", "videos", "routines", "routine_tricks", "combos", "combo_tricks", "show_events", "seasons",
          "season_events", "prop_special_cards", "trick_special_card_requirements", "trick_training", "trick_training_decks"]
PAGE = 1000  # PostgREST returns at most 1000 rows per request


def make_client(url: str, key: str):
    if os.environ.get("MAGICBOOK_BACKEND") == "memory":  # automated tests only
        from tests.fake_supabase import FakeClient
        return FakeClient.shared()
    from supabase import create_client
    return create_client(url, key)


def fetch_all(db, table: str) -> list:
    rows, start = [], 0
    while True:
        chunk = db.table(table).select("*").order("created_at" if table in _HAS_CREATED else _PK[table]).range(start, start + PAGE - 1).execute().data
        rows += chunk
        if len(chunk) < PAGE:
            return rows
        start += PAGE


_HAS_CREATED = {"categories", "tricks", "props", "performances", "videos", "routines", "combos", "show_events", "seasons",
                "season_events", "prop_special_cards", "trick_special_card_requirements", "trick_training_decks"}
_PK = {"trick_formats": "trick_id", "trick_props": "trick_id", "performance_props": "performance_id",
       "trick_ratings": "trick_id", "routine_tricks": "id", "combo_tricks": "id", "trick_training": "trick_id"}


def load_snapshot(db) -> dict:
    return {t: fetch_all(db, t) for t in TABLES}
