"""Sample data for visual checks of the in-memory backend. Never used with a real database."""
from datetime import datetime, timedelta, timezone

from database import performances as dbp, props as dbprops, ratings as dbr, tricks as dbt
from database.playlists import PROGRAMS
from utils.helpers import new_id


def seed(db):
    cat = {c["name"]: c["id"] for c in db.data["categories"]}
    P = lambda n, c, **k: (lambda i: (dbprops.save_prop(db, i, dict(name=n, category_id=cat[c], quantity=k.pop("q", 1), **k)), i)[1])(new_id())
    bike, coin, ring, band, rope = P("Bicycle Rider Back", "Колода карт", q=3), P("Монета Моргана", "Монеты"), \
        P("Кольцо серебряное", "Кольца", q=0), P("Резинки чёрные", "Резинки", q=20), P("Верёвка 1 м", "Верёвки")
    T = lambda n, c, **k: (lambda i: (dbt.save_trick(db, dict(id=i, name=n, category_id=cat[c], **k)), i)[1])(new_id())
    ids = [
        T("Амбициозная карта", "Карточные", status="learned", difficulty=3, duration_sec=180, formats=["closeup", "micro"],
          main_props=[bike], audiences=["one", "small"], repeatable=True, description="Карта снова и снова выскакивает наверх колоды.",
          tutorial_url="https://example.com/ambitious", favorite=True),
        T("Исчезновение монеты", "МКР", status="learned", difficulty=2, duration_sec=90, formats=["micro"], main_props=[coin],
          audiences=["one"], repeatable=False),
        T("Кольцо на верёвке", "МКР", status="learning", difficulty=4, duration_sec=240, formats=["closeup"], main_props=[ring],
          extra_props=[rope], needs_special_props=True, needs_prep=True),
        T("Резинки-телепорт", "МКР", status="new", difficulty=1, formats=["micro"], main_props=[band], audiences=["small", "large"]),
        T("Предсказание", "Прочий реквизит", status="learned", difficulty=5, duration_sec=420, formats=["mental", "stage"],
          audiences=["large"], needs_assistant=True, extra_props_text="Конверт, ручка"),
    ]
    for tid, r in zip(ids, [dict(effect=5, tech_difficulty=2, reliability=5, improv=3, appeal=5, wow=5), dict(effect=4, tech_difficulty=1, reliability=4),
                            dict(effect=3, tech_difficulty=4), None, dict(effect=5, tech_difficulty=5, reliability=3, improv=2, appeal=4)]):
        if r:
            dbr.save_rating(db, tid, r)
    now = datetime.now(timezone.utc)
    for days, tid, props, place in [(2, ids[0], [bike], "Кафе"), (9, ids[0], [bike], "Дом"), (20, ids[1], [coin], "Офис"),
                                    (41, ids[0], [bike], "Вечеринка"), (75, ids[4], [], "Сцена"), (80, ids[1], [coin, bike], "Двор")]:
        dbp.save_performance(db, dict(id=new_id(), trick_id=tid, performed_at=(now - timedelta(days=days)).isoformat(),
                                      place=place, prop_ids=props, spectators=4))
    rid = new_id()
    PROGRAMS.save(db, rid, dict(name="Магия для друзей", show_type="Для друзей", description="Короткий набор на вечер"))
    for n, tid in enumerate([ids[0], ids[2], ids[1]], 1):
        PROGRAMS.add_trick(db, rid, tid, n)
