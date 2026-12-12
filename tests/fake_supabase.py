"""In-memory stand-in for the supabase-py client, used only by automated tests (MAGICBOOK_BACKEND=memory).
It reproduces the behaviour the app relies on: cascades, the 'prop used in a show cannot be deleted' rule,
and the same save/reorder/restore functions the SQL migration defines."""
import copy
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

FMT = "%Y-%m-%dT%H:%M:%S.%f+00:00"
KEYS = {"trick_formats": ("trick_id", "format"), "trick_props": ("trick_id", "prop_id"),
        "performance_props": ("performance_id", "prop_id"), "trick_ratings": ("trick_id",)}
TABLES = ["categories", "tricks", "props", "trick_formats", "trick_props", "performances", "performance_props",
          "trick_ratings", "videos", "routines", "routine_tricks"]
DEFAULT_CATS = [("trick", "Карточные"), ("trick", "МКР"), ("trick", "Прочий реквизит"), ("prop", "Карты"), ("prop", "Монеты"),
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
                for child in ("trick_formats", "trick_props", "trick_ratings", "videos", "routine_tricks"):
                    self.data[child] = [x for x in self.data[child] if x["trick_id"] != r["id"]]
                for p in [p for p in self.data["performances"] if p["trick_id"] == r["id"]]:
                    self.delete_rows("performances", [p])
            elif table == "props":
                self.data["trick_props"] = [x for x in self.data["trick_props"] if x["prop_id"] != r["id"]]
            elif table == "performances":
                self.data["performance_props"] = [x for x in self.data["performance_props"] if x["performance_id"] != r["id"]]
            elif table == "routines":
                self.data["routine_tricks"] = [x for x in self.data["routine_tricks"] if x["routine_id"] != r["id"]]

    def fill(self, table, row):
        row = dict(row)
        row.setdefault("owner_id", self.user)
        if table in ("categories", "tricks", "props", "performances", "videos", "routines", "routine_tricks"):
            row.setdefault("id", str(uuid.uuid4()))
        if table in ("categories", "tricks", "props", "performances", "videos", "routines"):
            row.setdefault("created_at", now())
        if table in ("categories", "tricks", "props", "performances", "routines", "trick_ratings"):
            row["updated_at"] = now()
        defaults = {"tricks": dict(status="new", needs_prep=False, needs_special_props=False, audiences=[],
                                   favorite=False, needs_assistant=False, description=None, difficulty=None,
                                   duration_sec=None, repeatable=None, tutorial_url=None, notes=None,
                                   extra_props_text=None, cover_path=None),
                    "props": dict(quantity=1, availability="in_stock", description=None, condition=None, photo_path=None,
                                  storage_place=None, notes=None, acquired_on=None, cost=None, shop_url=None),
                    "trick_props": dict(role="main"), "videos": dict(kind="performance", url=None, storage_path=None),
                    "trick_ratings": dict(effect=None, ease=None, reliability=None, improv=None, appeal=None),
                    "routines": dict(description=None, show_type=None, cover_path=None),
                    "routine_tricks": dict(comment=None, duration_sec=None),
                    "performances": dict(place=None, audience_name=None, spectators=None, comment=None)}
        for k, v in defaults.get(table, {}).items():
            row.setdefault(k, v)
        return row

    def check(self, table, row):
        if table in ("tricks", "props", "routines") and not (row.get("name") or "").strip():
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
                db.data[t].append(r)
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
                r.update(self.payload)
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
                import os
                if os.environ.get("MAGICBOOK_SEED"):
                    from tests.seed import seed
                    seed(db)
            return _Resp(data=True)
        if db.user is None or db.owner != db.user:
            raise APIError("permission denied")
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
        row.update(needs_prep=bool(p.get("needs_prep")), needs_special_props=bool(p.get("needs_special_props")),
                   needs_assistant=bool(p.get("needs_assistant")), favorite=bool(p.get("favorite")),
                   audiences=list(p.get("audiences") or []))
        hit = next((r for r in db.data["tricks"] if r["id"] == tid), None)
        if hit:
            hit.update(row)
            hit["updated_at"] = now()
            db.check("tricks", hit)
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
        db.data["performance_props"] = [x for x in db.data["performance_props"] if x["performance_id"] != pid]
        for prop in p.get("prop_ids") or []:
            db.data["performance_props"].append(db.fill("performance_props", dict(performance_id=pid, prop_id=prop)))
        return pid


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
