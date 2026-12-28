"""In-memory stand-in for the supabase-py client, used only by automated tests (MAGICBOOK_BACKEND=memory).
It reproduces the behaviour the app relies on: cascades, the 'prop used in a show cannot be deleted' rule,
and the same save/reorder/restore functions the SQL migration defines."""
import copy
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

FMT = "%Y-%m-%dT%H:%M:%S.%f+00:00"
KEYS = {"trick_formats": ("trick_id", "format"), "trick_props": ("trick_id", "prop_id"),
        "performance_props": ("performance_id", "prop_id"), "trick_ratings": ("trick_id",),
        "trick_training": ("trick_id",)}
TABLES = ["categories", "tricks", "props", "trick_formats", "trick_props", "performances", "performance_props",
          "trick_ratings", "videos", "routines", "routine_tricks", "combos", "combo_tricks", "show_events", "seasons",
          "season_events", "prop_special_cards", "trick_special_card_requirements", "trick_training", "trick_training_decks"]
NEW_RATINGS = ("effect", "ease", "reliability", "improv", "appeal", "surprise", "beauty", "impossible", "memorable", "wow",
               "interactive", "tech_difficulty", "prep_speed", "versatility", "compact")
POINTS = {"learned": 1, "performance": 3, "show": 5}
DEFAULT_CATS = [("trick", "Карточные"), ("trick", "МКР"), ("trick", "Прочий реквизит"), ("prop", "Колода карт"), ("prop", "Монеты"),
                ("prop", "Кольца"), ("prop", "Резинки"), ("prop", "Верёвки"), ("prop", "Платки"), ("prop", "Губки"),
                ("prop", "Специальный реквизит"), ("prop", "Бытовые предметы"), ("prop", "Другое")]


class APIError(Exception):
    pass


def now():
    return datetime.now(timezone.utc).strftime(FMT)


class FakeClient:
    _shared = None

    @classmethod
    def shared(cls):
        if cls._shared is None:
            cls._shared = cls()
        return cls._shared

    @classmethod
    def reset(cls):
        cls._shared = None

    def __init__(self):
        self.data = {t: [] for t in TABLES}
        self.files = {}
        self.owner = None
        self.users = {}
        self.user = None
        self.auth = _Auth(self)
        self.storage = _Storage(self)

    def table(self, name):
        return _Query(self, name)

    def rpc(self, name, params):
        return _Rpc(self, name, params)

    # --- cascades and constraints --------------------------------------------------
    def delete_rows(self, table, rows):
        ids = {id(r) for r in rows}
        if table == "props":
            for r in rows:
                if any(pp["prop_id"] == r["id"] for pp in self.data["performance_props"]):
                    raise APIError("violates foreign key constraint: prop is used in the performance journal")
        if table == "categories":
            for r in rows:
                if any(x["category_id"] == r["id"] for x in self.data["tricks"] + self.data["props"]):
                    raise APIError("violates foreign key constraint: category is in use")
        self.data[table] = [r for r in self.data[table] if id(r) not in ids]
        for r in rows:
            if table == "tricks":
                self.drop_events("trick_id", r["id"])
                for child in ("trick_formats", "trick_props", "trick_ratings", "videos", "routine_tricks", "combo_tricks",
                              "trick_special_card_requirements", "trick_training", "trick_training_decks"):
                    self.data[child] = [x for x in self.data[child] if x["trick_id"] != r["id"]]
                for p in [p for p in self.data["performances"] if p["trick_id"] == r["id"]]:
                    self.delete_rows("performances", [p])
            elif table == "props":
                self.data["trick_props"] = [x for x in self.data["trick_props"] if x["prop_id"] != r["id"]]
                self.data["prop_special_cards"] = [x for x in self.data["prop_special_cards"] if x["deck_prop_id"] != r["id"]]
                for x in self.data["trick_training_decks"]:
                    if x.get("deck_prop_id") == r["id"]:
                        x["deck_prop_id"] = None
                for x in self.data["props"]:
                    if x.get("parent_prop_id") == r["id"]:
                        x["parent_prop_id"] = None
            elif table == "combos":
                self.data["combo_tricks"] = [x for x in self.data["combo_tricks"] if x["combo_id"] != r["id"]]
            elif table == "show_events":
                self.drop_events("show_event_id", r["id"])
                for p in [p for p in self.data["performances"] if p.get("show_event_id") == r["id"]]:
                    self.delete_rows("performances", [p])
            elif table == "performances":
                self.drop_events("performance_id", r["id"])
                self.data["performance_props"] = [x for x in self.data["performance_props"] if x["performance_id"] != r["id"]]
            elif table == "routines":
                self.data["routine_tricks"] = [x for x in self.data["routine_tricks"] if x["routine_id"] != r["id"]]

    def check_combo_trick(self, row):
        trick = next(t for t in self.data["tricks"] if t["id"] == row["trick_id"])
        if not trick.get("routine_ok"):
            raise APIError("combo_trick_not_allowed")
        others = [x for x in self.data["combo_tricks"] if x["trick_id"] == row["trick_id"]]
        if any(x["combo_id"] == row["combo_id"] for x in others) or (others and not trick.get("routine_multi")):
            raise APIError("combo_trick_in_use")

    def drop_events(self, col, value):
        self.data["season_events"] = [e for e in self.data["season_events"] if e.get(col) != value]

    def award(self, kind, **ref):
        """Same rules as the season_award() trigger: active season only, one award per source, never twice."""
        season = next((x for x in self.data["seasons"] if x["status"] == "active"), None)
        col = {"learned": "trick_id", "performance": "performance_id", "show": "show_event_id"}[kind]
        if not season or any(e["season_id"] == season["id"] and e["kind"] == kind and e.get(col) == ref[col]
                             for e in self.data["season_events"]):
            return
        self.data["season_events"].append(self.fill("season_events", dict(season_id=season["id"], kind=kind,
                                                                         points=POINTS[kind], **ref)))

    def new_season(self, number, name_ru, name_en):
        today = datetime.now(timezone.utc).date()
        start = today.replace(month=12, day=1) if today.month >= 12 else today.replace(year=today.year - 1, month=12, day=1)
        end = start.replace(year=start.year + 1, month=2, day=28)
        self.data["seasons"].append(self.fill("seasons", dict(number=number, name_ru=name_ru, name_en=name_en, status="active",
            started_at=now(), ended_at=None, final_points=None, final_level=None,
            period_start=start.isoformat(), period_end=end.isoformat())))

    def fill(self, table, row):
        row = dict(row)
        row.setdefault("owner_id", self.user)
        if table in ("categories", "tricks", "props", "performances", "videos", "routines", "routine_tricks", "combos", "combo_tricks",
                     "show_events", "seasons", "season_events", "prop_special_cards", "trick_special_card_requirements", "trick_training_decks"):
            row.setdefault("id", str(uuid.uuid4()))
        if table in ("categories", "tricks", "props", "performances", "videos", "routines", "combos", "show_events", "seasons",
                     "season_events", "prop_special_cards", "trick_special_card_requirements", "trick_training_decks"):
            row.setdefault("created_at", now())
        if table in ("categories", "tricks", "props", "performances", "routines", "combos", "trick_ratings"):
            row["updated_at"] = now()
        defaults = {"tricks": dict(status="new", needs_prep=False, needs_special_props=False, audiences=[],
                                   favorite=False, needs_assistant=False, description=None, difficulty=None,
                                   duration_sec=None, repeatable=None, tutorial_url=None, notes=None,
                                   extra_props_text=None, cover_path=None, prep_level=None, routine_ok=False, routine_multi=False),
                    "props": dict(quantity=1, availability="in_stock", description=None, condition=None, photo_path=None,
                                  storage_place=None, notes=None, acquired_on=None, cost=None, shop_url=None, parent_prop_id=None),
                    "trick_props": dict(role="main"), "videos": dict(kind="performance", url=None, storage_path=None),
                    "trick_ratings": {k: None for k in NEW_RATINGS},
                    "combos": dict(description=None, show_type=None, cover_path=None),
                    "combo_tricks": dict(comment=None, duration_sec=None),
                    "show_events": dict(program_id=None, combo_id=None, place=None, audience_name=None, spectators=None, comment=None),
                    "routines": dict(description=None, show_type=None, cover_path=None),
                    "routine_tricks": dict(comment=None, duration_sec=None),
                    "performances": dict(place=None, audience_name=None, spectators=None, comment=None, show_event_id=None),
                    "prop_special_cards": dict(custom_name=None, notes=None),
                    "trick_special_card_requirements": dict(custom_name=None),
                    "trick_training": dict(repetitions=0),
                    "trick_training_decks": dict(deck_prop_id=None, completed_at=None)}
        for k, v in defaults.get(table, {}).items():
            row.setdefault(k, v)
        return row

    def check(self, table, row):
        if table in ("tricks", "props", "routines", "combos") and not (row.get("name") or "").strip():
            raise APIError("name is required")
        if table == "videos" and sum(row.get(k) is not None for k in ("url", "storage_path")) != 1:
            raise APIError("a video needs exactly one source")
        if table == "tricks" and row.get("tutorial_url") and not row["tutorial_url"].lower().startswith(("http://", "https://")):
            raise APIError("only http links")


class _Resp(SimpleNamespace):
    pass


class _Query:
    def __init__(self, db, table):
        self.db, self.t, self.op, self.payload = db, table, "select", None
        self.filters, self.order_by, self.rng, self.conflict = [], None, None, None

    def select(self, *_):
        return self

    def insert(self, rows):
        self.op, self.payload = "insert", rows
        return self

    def upsert(self, rows, on_conflict=None):
        self.op, self.payload, self.conflict = "upsert", rows, on_conflict
        return self

    def update(self, values):
        self.op, self.payload = "update", values
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, col, val):
        self.filters.append(lambda r: r.get(col) == val)
        return self

    def in_(self, col, vals):
        self.filters.append(lambda r: r.get(col) in vals)
        return self

    def order(self, col, desc=False):
        self.order_by = (col, desc)
        return self

    def range(self, a, b):
        self.rng = (a, b)
        return self

    def execute(self):
        db, t = self.db, self.t
        if db.user is None or db.owner != db.user:
            return _Resp(data=[])
        rows = [r for r in db.data[t] if all(f(r) for f in self.filters)]
        if self.op == "insert":
            new = [db.fill(t, r) for r in (self.payload if isinstance(self.payload, list) else [self.payload])]
            for r in new:
                db.check(t, r)
                if t == "combo_tricks":
                    db.check_combo_trick(r)
                db.data[t].append(r)
                if t == "performances":
                    db.award("performance", performance_id=r["id"])
            return _Resp(data=copy.deepcopy(new))
        if self.op == "upsert":
            out = []
            for src in (self.payload if isinstance(self.payload, list) else [self.payload]):
                keys = KEYS.get(t, ("id",))
                hit = next((r for r in db.data[t] if all(r.get(k) == src.get(k) for k in keys)), None)
                if hit:
                    hit.update(src)
                    hit["updated_at"] = now() if "updated_at" in hit else None
                    db.check(t, hit)
                    out.append(hit)
                else:
                    r = db.fill(t, src)
                    db.check(t, r)
                    db.data[t].append(r)
                    out.append(r)
            return _Resp(data=copy.deepcopy(out))
        if self.op == "update":
            for r in rows:
                was = r.get("status")
                r.update(self.payload)
                if t == "tricks" and was != "learned" and r.get("status") == "learned":
                    db.award("learned", trick_id=r["id"])
                if "updated_at" in r:
                    r["updated_at"] = now()
                db.check(t, r)
            return _Resp(data=copy.deepcopy(rows))
        if self.op == "delete":
            db.delete_rows(t, rows)
            return _Resp(data=[])
        if self.order_by:
            col, desc = self.order_by
            rows.sort(key=lambda r: str(r.get(col)), reverse=desc)
        if self.rng:
            rows = rows[self.rng[0]:self.rng[1] + 1]
        return _Resp(data=copy.deepcopy(rows))


class _Rpc:
    def __init__(self, db, name, params):
        self.db, self.name, self.params = db, name, params

    def execute(self):
        db, p = self.db, self.params
        if self.name == "has_owner":
            return _Resp(data=db.owner is not None)
        if self.name == "claim_owner":
            if db.user is None:
                return _Resp(data=False)
            if db.owner is None:
                db.owner = db.user
            if db.owner != db.user:
                return _Resp(data=False)
            if not db.data["categories"]:
                for i, (kind, name) in enumerate(DEFAULT_CATS):
                    db.data["categories"].append(db.fill("categories", dict(kind=kind, name=name, sort=i)))
                db.new_season(1, "Зимняя иллюзия", "Winter Illusion")
                import os
                if os.environ.get("MAGICBOOK_SEED"):
                    from tests.seed import seed
                    seed(db)
            return _Resp(data=True)
        if db.user is None or db.owner != db.user:
            raise APIError("permission denied")
        if self.name == "ensure_current_season":
            today = datetime.now(timezone.utc).date()
            start = today.replace(month=12, day=1) if today.month >= 12 else today.replace(year=today.year - 1, month=12, day=1)
            end = start.replace(year=start.year + 1, month=2, day=28)
            active = next((x for x in db.data["seasons"] if x["status"] == "active"), None)
            if not (start <= today <= end):
                if active:
                    points = sum(e["points"] for e in db.data["season_events"] if e["season_id"] == active["id"])
                    active.update(status="archived", ended_at=now(), final_points=points)
                return _Resp(data=None)
            if active and active.get("period_start") == start.isoformat():
                return _Resp(data=active["id"])
            if active:
                points = sum(e["points"] for e in db.data["season_events"] if e["season_id"] == active["id"])
                active.update(status="archived", ended_at=now(), final_points=points)
            number = max((x["number"] for x in db.data["seasons"]), default=0) + 1
            db.new_season(number, f"Зимний сезон {start.year}–{start.year + 1}", f"Winter Season {start.year}–{start.year + 1}")
            return _Resp(data=db.data["seasons"][-1]["id"])
        if self.name == "set_trick_special_requirements":
            tid = p["p_trick"]
            db.data["trick_special_card_requirements"] = [x for x in db.data["trick_special_card_requirements"] if x["trick_id"] != tid]
            seen = set()
            for item in p["p_items"]:
                key = (item["kind"], item.get("custom_name"))
                if key not in seen:
                    seen.add(key)
                    db.data["trick_special_card_requirements"].append(db.fill("trick_special_card_requirements",
                        dict(trick_id=tid, kind=item["kind"], custom_name=item.get("custom_name"))))
            return _Resp(data=None)
        if self.name == "set_deck_practice":
            tid, did = p["p_trick"], p["p_deck"]
            hit = next((x for x in db.data["trick_training_decks"] if x["trick_id"] == tid and x["deck_prop_id"] == did), None)
            if hit:
                hit.update(deck_name_snapshot=p["p_name"], completed_at=now() if p["p_completed"] else None)
            elif p["p_completed"]:
                db.data["trick_training_decks"].append(db.fill("trick_training_decks", dict(
                    trick_id=tid, deck_prop_id=did, deck_name_snapshot=p["p_name"], completed_at=now())))
            return _Resp(data=None)
        if self.name == "save_trick":
            return _Resp(data=self._save_trick(p["p"]))
        if self.name == "save_performance":
            return _Resp(data=self._save_performance(p["p"]))
        if self.name == "reorder_routine":
            for n, item in enumerate(p["p_items"], 1):
                for r in db.data["routine_tricks"]:
                    if r["id"] == item and r["routine_id"] == p["p_routine"]:
                        r["position"] = n
            return _Resp(data=None)
        if self.name == "reorder_combo":
            for n, item in enumerate(p["p_items"], 1):
                for r in db.data["combo_tricks"]:
                    if r["id"] == item and r["combo_id"] == p["p_combo"]:
                        r["position"] = n
            return _Resp(data=None)
        if self.name == "save_show":
            return _Resp(data=self._save_show(p["p"]))
        if self.name == "start_next_season":
            cur = next(x for x in db.data["seasons"] if x["status"] == "active")
            pts = sum(e["points"] for e in db.data["season_events"] if e["season_id"] == cur["id"])
            cur.update(status="archived", ended_at=now(), final_points=pts, final_level=p["p_level"])
            db.new_season(cur["number"] + 1, p["p_name_ru"], p["p_name_en"])
            return _Resp(data=None)
        if self.name == "restore_backup":
            for t in TABLES:
                for row in p["p"].get(t, []):
                    row = {**row, "owner_id": db.user}
                    keys = KEYS.get(t, ("id",))
                    hit = next((r for r in db.data[t] if all(r.get(k) == row.get(k) for k in keys)), None)
                    hit.update(row) if hit else db.data[t].append(row)
            return _Resp(data=None)
        raise APIError(f"unknown rpc {self.name}")

    def _save_trick(self, p):
        db, tid = self.db, p["id"]
        row = {k: p.get(k) for k in ("name", "description", "category_id", "status", "difficulty", "duration_sec",
                                     "repeatable", "tutorial_url", "notes", "cover_path", "extra_props_text")}
        for k in ("prep_level", "routine_ok", "routine_multi"):
            if k in p:
                row[k] = p[k]
        row.update(needs_prep=bool(p.get("needs_prep")), needs_special_props=bool(p.get("needs_special_props")),
                   needs_assistant=bool(p.get("needs_assistant")), favorite=bool(p.get("favorite")),
                   audiences=list(p.get("audiences") or []))
        hit = next((r for r in db.data["tricks"] if r["id"] == tid), None)
        if hit:
            was = hit["status"]
            hit.update(row)
            hit["updated_at"] = now()
            db.check("tricks", hit)
            if was != "learned" and hit["status"] == "learned":
                db.award("learned", trick_id=tid)
        else:
            r = db.fill("tricks", {"id": tid, **row})
            db.check("tricks", r)
            db.data["tricks"].append(r)
        db.data["trick_formats"] = [x for x in db.data["trick_formats"] if x["trick_id"] != tid]
        db.data["trick_props"] = [x for x in db.data["trick_props"] if x["trick_id"] != tid]
        for f in p.get("formats") or []:
            db.data["trick_formats"].append(db.fill("trick_formats", dict(trick_id=tid, format=f)))
        seen = set()
        for role, key in (("main", "main_props"), ("extra", "extra_props")):
            for pid in p.get(key) or []:
                if pid not in seen:
                    seen.add(pid)
                    db.data["trick_props"].append(db.fill("trick_props", dict(trick_id=tid, prop_id=pid, role=role)))
        return tid

    def _save_performance(self, p):
        db, pid = self.db, p["id"]
        row = dict(trick_id=p["trick_id"], performed_at=p["performed_at"], place=p.get("place"),
                   audience_name=p.get("audience_name"), spectators=p.get("spectators"), comment=p.get("comment"))
        hit = next((r for r in db.data["performances"] if r["id"] == pid), None)
        if hit:
            hit.update(row)
        else:
            db.data["performances"].append(db.fill("performances", {"id": pid, **row}))
            db.award("performance", performance_id=pid)
        db.data["performance_props"] = [x for x in db.data["performance_props"] if x["performance_id"] != pid]
        for prop in p.get("prop_ids") or []:
            db.data["performance_props"].append(db.fill("performance_props", dict(performance_id=pid, prop_id=prop)))
        return pid


    def _save_show(self, p):
        db, sid = self.db, p["id"]
        if any(x["id"] == sid for x in db.data["show_events"]):
            return sid
        if not p.get("items"):
            raise APIError("a show needs at least one performed trick")
        db.data["show_events"].append(db.fill("show_events", {
            "id": sid, **{k: p.get(k) for k in ("kind", "program_id", "combo_id", "title", "performed_at", "place",
                                                  "audience_name", "spectators", "comment")}}))
        db.award("show", show_event_id=sid)
        for item in p["items"]:
            pid = str(uuid.uuid4())
            db.data["performances"].append(db.fill("performances", dict(
                id=pid, trick_id=item["trick_id"], performed_at=p["performed_at"], place=p.get("place"),
                audience_name=p.get("audience_name"), spectators=p.get("spectators"), show_event_id=sid)))
            db.award("performance", performance_id=pid)
            for prop in item.get("prop_ids") or []:
                db.data["performance_props"].append(db.fill("performance_props", dict(performance_id=pid, prop_id=prop)))
        return sid


class _Auth:
    def __init__(self, db):
        self.db = db

    def sign_up(self, creds):
        if creds["email"] in self.db.users:
            raise APIError("User already registered")
        uid = str(uuid.uuid4())
        self.db.users[creds["email"]] = (uid, creds["password"])
        self.db.user = uid
        return SimpleNamespace(user=SimpleNamespace(id=uid, email=creds["email"]), session=SimpleNamespace(access_token="t"))

    def sign_in_with_password(self, creds):
        uid, pw = self.db.users.get(creds["email"], (None, None))
        if uid is None or pw != creds["password"]:
            raise APIError("Invalid login credentials")
        self.db.user = uid
        return SimpleNamespace(user=SimpleNamespace(id=uid, email=creds["email"]), session=SimpleNamespace(access_token="t"))

    def sign_out(self):
        self.db.user = None


class _Storage:
    def __init__(self, db):
        self.db = db

    def from_(self, bucket):
        return _Bucket(self.db)


class _Bucket:
    def __init__(self, db):
        self.db = db

    def upload(self, path, data, file_options=None):
        if not path.startswith(f"{self.db.user}/"):
            raise APIError("new row violates row-level security policy")
        self.db.files[path] = data
        return SimpleNamespace(path=path)

    def create_signed_url(self, path, expires_in):
        if path not in self.db.files:
            raise APIError("Object not found")
        return {"signedURL": f"https://fake.local/{path}?token=x"}

    def remove(self, paths):
        for p in paths:
            self.db.files.pop(p, None)
