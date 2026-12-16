"""Programs and routines share one shape: a named list of tricks in order, each with a comment and a duration.
Programs live in `routines`/`routine_tricks` (legacy names), routines in `combos`/`combo_tricks`."""


class Playlist:
    def __init__(self, kind: str, table: str, items: str, fk: str, show_fk: str, reorder_rpc: str, reorder_arg: str):
        self.kind, self.table, self.items, self.fk, self.show_fk = kind, table, items, fk, show_fk
        self.reorder_rpc, self.reorder_arg = reorder_rpc, reorder_arg

    def save(self, db, pid: str, data: dict):
        row = {k: data.get(k) for k in ("name", "description", "show_type", "cover_path")}
        db.table(self.table).upsert({"id": pid, **row}, on_conflict="id").execute()

    def delete(self, db, pid: str):
        db.table(self.table).delete().eq("id", pid).execute()

    def add_trick(self, db, pid: str, trick_id: str, position: int):
        db.table(self.items).insert({self.fk: pid, "trick_id": trick_id, "position": position}).execute()

    def remove_trick(self, db, item_id: str):
        db.table(self.items).delete().eq("id", item_id).execute()

    def update_item(self, db, item_id: str, comment, duration_sec):
        db.table(self.items).update({"comment": comment, "duration_sec": duration_sec}).eq("id", item_id).execute()

    def reorder(self, db, pid: str, item_ids: list):
        db.rpc(self.reorder_rpc, {self.reorder_arg: pid, "p_items": item_ids}).execute()


PROGRAMS = Playlist("program", "routines", "routine_tricks", "routine_id", "program_id", "reorder_routine", "p_routine")
ROUTINES = Playlist("routine", "combos", "combo_tricks", "combo_id", "combo_id", "reorder_combo", "p_combo")
BY_KIND = {pl.kind: pl for pl in (PROGRAMS, ROUTINES)}
