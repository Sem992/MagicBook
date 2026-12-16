from datetime import datetime, timedelta, timezone

from services import search, statistics as st
from utils.constants import ALL_CRITERIA, MASTERY, RATING_CRITERIA, SEASON_LEVELS
from utils.helpers import move_to
from services.progress import mastery, season_progress
from services.validation import validate_trick, validate_url

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc)


def trick(**kw):
    base = dict(id="t", name="Trick", description="", category_id="c1", category_name="Карточные", status="new",
                needs_prep=False, needs_special_props=False, difficulty=None, audiences=[], repeatable=None,
                formats=[], main_props=[], extra_props=[], prop_ids=[], plays=0, last_played=None,
                ratings={}, rating=None, rating_filled=0, duration_sec=None, favorite=False, has_video=False, has_tutorial=False,
                created_at="2026-01-01T00:00:00+00:00", extra_props_text=None)
    return {**base, **kw}


def prop(id, name="P", cat="Карты", qty=1, avail="in_stock"):
    return dict(id=id, name=name, category_name=cat, quantity=qty, availability=avail)


def test_difficulty_levels():
    assert [st.difficulty_level(d) for d in (None, 1, 2, 3, 4, 5)] == [None, "easy", "easy", "medium", "hard", "hard"]


def test_overall_rating_is_mean_of_13_and_never_includes_difficulty():
    five = dict(effect=5, reliability=5, improv=3, appeal=5, surprise=4)
    assert st.overall_rating(five) == (4.4, 5)
    assert st.overall_rating(dict(five, tech_difficulty=1)) == (4.4, 5)          # difficulty is not in the mean
    assert st.overall_rating(dict(tech_difficulty=5)) == (None, 0)
    assert st.overall_rating({}) == (None, 0)
    assert st.overall_rating(dict(effect=None)) == (None, 0)
    assert st.overall_rating({k: 5 for k in RATING_CRITERIA}) == (5.0, 13)
    assert len(RATING_CRITERIA) == 13 and len(ALL_CRITERIA) == 14


def test_filters_combine():
    ts = [
        trick(id="a", category_name="Карточные", needs_prep=False, audiences=["one"], difficulty=3, status="learned"),
        trick(id="b", category_name="Карточные", needs_prep=True, audiences=["one"], difficulty=3, status="learned"),
        trick(id="c", category_name="Карточные", needs_prep=False, audiences=["one"], difficulty=5, status="learned"),
        trick(id="d", category_name="МКР", needs_prep=False, audiences=["one"], difficulty=2, status="learned"),
        trick(id="e", category_name="Карточные", needs_prep=False, audiences=["one"], difficulty=2, status="new"),
    ]
    f = dict(categories=["Карточные"], prep="none", audiences=["one"], levels=["easy", "medium"], statuses=["learned"])
    assert [t["id"] for t in search.filter_tricks(ts, f)] == ["a"]
    assert len(search.filter_tricks(ts, {})) == 5


def test_filter_flags_and_prop():
    p = prop("p1")
    ts = [trick(id="a", favorite=True, has_video=True, prop_ids=["p1"], needs_special_props=True, repeatable=True),
          trick(id="b", has_tutorial=True, repeatable=False)]
    ids = lambda f: [t["id"] for t in search.filter_tricks(ts, f)]
    assert ids(dict(favorite=True)) == ["a"]
    assert ids(dict(has_video=True)) == ["a"]
    assert ids(dict(has_tutorial=True)) == ["b"]
    assert ids(dict(prop_id="p1")) == ["a"]
    assert ids(dict(special="with")) == ["a"] and ids(dict(special="without")) == ["b"]
    assert ids(dict(repeat="yes")) == ["a"] and ids(dict(repeat="no")) == ["b"]


def test_format_filter_matches_any_selected():
    ts = [trick(id="a", formats=["micro"]), trick(id="b", formats=["stage"]), trick(id="c")]
    assert [t["id"] for t in search.filter_tricks(ts, dict(formats=["micro", "stage"]))] == ["a", "b"]


def test_search_covers_name_description_category_format_prop():
    ts = [trick(id="a", name="Амбициозная карта"),
          trick(id="b", description="Монета исчезает"),
          trick(id="c", category_name="МКР"),
          trick(id="d", formats=["mental"]),
          trick(id="e", main_props=[prop("p", "Колода Bicycle")])]
    q = lambda s: [t["id"] for t in search.filter_tricks(ts, {}, s)]
    assert q("амбиц") == ["a"] and q("исчезает") == ["b"] and q("мкр") == ["c"]
    assert q("ментализм") == ["d"] and q("bicycle") == ["e"]


def test_sorting():
    ts = [trick(id="a", name="Б", plays=1, difficulty=2, rating=3.0), trick(id="b", name="А", plays=5, difficulty=None, rating=None),
          trick(id="c", name="В", plays=3, difficulty=5, rating=4.5)]
    ids = lambda k, desc=False: [t["id"] for t in search.sort_tricks(ts, k, desc)]
    assert ids("name") == ["b", "a", "c"]
    assert ids("plays", True) == ["b", "c", "a"]
    assert ids("rating", True) == ["c", "a", "b"]       # unrated last in either direction
    assert ids("rating", False) == ["a", "c", "b"]
    assert ids("difficulty", True) == ["c", "a", "b"]


def test_ranking_puts_rated_first_and_breaks_ties_by_filled_criteria():
    ts = [trick(id="none"), trick(id="two", rating=4.0, rating_filled=2, ratings=dict(effect=4, reliability=4)),
          trick(id="five", rating=4.0, rating_filled=5, ratings=dict(effect=4, reliability=4, improv=4, appeal=4, wow=4)),
          trick(id="high", rating=4.8, rating_filled=1, ratings=dict(effect=5, reliability=None))]
    assert [t["id"] for t in st.rank(ts, "overall")] == ["high", "five", "two", "none"]
    assert [t["id"] for t in st.rank(ts, "effect")] == ["high", "five", "two", "none"]


def test_period_start():
    assert st.period_start("all", NOW) is None
    assert st.period_start("week", NOW) == NOW - timedelta(days=7)
    assert st.period_start("month", NOW) == NOW - timedelta(days=30)
    assert st.period_start("year", NOW) == NOW - timedelta(days=365)


def test_props_stats_count_tricks_and_shows_separately():
    props = [prop("cards", "Колода", "Карты"), prop("coin", "Монета", "Монеты")]
    tricks = [trick(id="a", main_props=[props[0]], prop_ids=["cards"]),
              trick(id="b", main_props=[props[0]], extra_props=[props[1]], prop_ids=["cards", "coin"]),
              trick(id="c", needs_special_props=False)]
    assert st.tricks_by_prop_category(tricks) == {"Карты": 2, "Монеты": 1}
    perfs = [dict(id="p1", trick_id="a", performed_at="2026-12-01T10:00:00+00:00"),
             dict(id="p2", trick_id="b", performed_at="2026-12-02T10:00:00+00:00")]
    pp = [dict(performance_id="p1", prop_id="cards"), dict(performance_id="p2", prop_id="cards"),
          dict(performance_id="p2", prop_id="coin")]
    assert st.shows_by_prop_category(perfs, pp, props) == {"Карты": 2, "Монеты": 1}
    assert st.shows_by_prop(perfs, pp, props)[0] == ("Колода", 2)


def test_two_props_of_one_category_count_the_show_once_per_category():
    props = [prop("d1", "Колода 1", "Карты"), prop("d2", "Колода 2", "Карты")]
    perfs = [dict(id="p1", trick_id="a", performed_at="2026-12-01T10:00:00+00:00")]
    pp = [dict(performance_id="p1", prop_id="d1"), dict(performance_id="p1", prop_id="d2")]
    assert st.shows_by_prop_category(perfs, pp, props) == {"Карты": 1}
    assert dict(st.shows_by_prop(perfs, pp, props)) == {"Колода 1": 1, "Колода 2": 1}


def test_monthly_activity_fills_gaps():
    perfs = [dict(performed_at="2026-10-05T10:00:00+00:00"), dict(performed_at="2026-12-02T10:00:00+00:00"),
             dict(performed_at="2026-12-09T10:00:00+00:00")]
    assert st.monthly_activity(perfs) == [("2026-10", 1), ("2026-11", 0), ("2026-12", 2)]
    assert st.monthly_activity([]) == []


def test_playlist_summary_dedupes_props_and_adds_durations():
    deck = prop("deck", "Колода")
    ts = {"a": trick(id="a", duration_sec=120, main_props=[deck], prop_ids=["deck"], status="learned"),
          "b": trick(id="b", duration_sec=60, main_props=[deck], prop_ids=["deck"], status="new", needs_prep=True),
          "c": trick(id="c", duration_sec=None, status="learned")}
    items = [dict(trick_id="a", position=1, duration_sec=None), dict(trick_id="b", position=2, duration_sec=300),
             dict(trick_id="c", position=3, duration_sec=None)]
    s = st.playlist_summary(items, ts, {"deck": deck})
    assert s["count"] == 3 and s["duration_sec"] == 120 + 300 and s["unique_props"] == 1
    assert {w["kind"] for w in s["warnings"]} == {"unlearned", "prep"} and s["unknown_duration"] == 1


def test_playlist_warns_about_missing_props():
    gone, lent = prop("x", "Кольцо", qty=0), prop("y", "Платок", avail="lent")
    ts = {"a": trick(id="a", main_props=[gone], prop_ids=["x"], status="learned"),
          "b": trick(id="b", extra_props=[lent], prop_ids=["y"], status="learned"),
          "c": trick(id="c", needs_special_props=True, status="learned")}
    items = [dict(trick_id=k, position=i, duration_sec=None) for i, k in enumerate("abc")]
    w = st.playlist_summary(items, ts, {})["warnings"]
    assert sum(x["kind"] == "missing_prop" for x in w) == 3


def test_gimmick_pulls_in_its_deck_once_with_reason():
    deck = prop("deck", "Колода")
    g1, g2 = {**prop("g1", "Икар"), "parent_prop_id": "deck"}, {**prop("g2", "Гиммик 2"), "parent_prop_id": "deck"}
    orphan = {**prop("g3", "Без колоды"), "parent_prop_id": None}
    ts = {"a": trick(id="a", main_props=[g1], prop_ids=["g1"], status="learned"),
          "b": trick(id="b", main_props=[g2, orphan], extra_props=[deck], prop_ids=["g2", "g3", "deck"], status="learned")}
    props = {"deck": deck, "g1": g1, "g2": g2, "g3": orphan}
    out = {p["id"]: p for p in st.needed_props(list(ts.values()), props)}
    assert sorted(out) == ["deck", "g1", "g2", "g3"] and out["deck"]["reasons"] == ["Икар", "Гиммик 2"]
    assert out["g3"]["reasons"] == []                                  # no link, nothing invented
    gone = {**deck, "quantity": 0}
    items = [dict(trick_id="a", position=1, duration_sec=None)]
    w = st.playlist_summary(items, {"a": ts["a"]}, {"deck": gone, "g1": g1})["warnings"]
    assert [x["kind"] for x in w] == ["missing_deck"]


def test_mastery_thresholds():
    need = [1, 3, 5, 7, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75]
    assert [n for _, n in MASTERY] == need and len(MASTERY) == 15
    assert mastery(0)["level"] == 0 and mastery(0)["name"] == "Не показан"
    for lvl, n in enumerate(need, 1):
        assert mastery(n)["level"] == lvl and mastery(n - 1)["level"] == lvl - 1
    assert mastery(1)["name"] == "Первое чудо" and mastery(75)["name"] == "Абсолютный мастер"
    assert mastery(75)["next_name"] is None and mastery(500)["level"] == 15
    assert mastery(2)["to_go"] == 1 and mastery(2)["next_name"] == "Ученик"


def test_season_has_50_levels_with_exact_thresholds():
    want = [3, 5, 7, 10, 15, 20, 25, 30, 40, 50] + list(range(60, 451, 10))
    assert SEASON_LEVELS == want and len(SEASON_LEVELS) == 50 and SEASON_LEVELS[-1] == 450
    assert season_progress(0)["level"] == 0 and season_progress(2)["level"] == 0 and season_progress(3)["level"] == 1
    assert season_progress(449)["level"] == 49 and season_progress(450)["level"] == 50
    top = season_progress(9999)
    assert top["level"] == 50 and top["next_at"] is None and top["fraction"] == 1.0
    assert season_progress(4)["to_go"] == 1


def test_move_to_renumbers():
    assert move_to(["a", "b", "c", "d"], "d", 1) == ["d", "a", "b", "c"]
    assert move_to(["a", "b", "c"], "a", 3) == ["b", "c", "a"]
    assert move_to(["a", "b", "c"], "b", 99) == ["a", "c", "b"]


def test_validation():
    assert validate_trick(dict(name="  ", category_id="c")) == {"name": "Укажите название"}
    assert validate_trick(dict(name="Ok", category_id=None))["category_id"]
    assert validate_trick(dict(name="Ok", category_id="c", tutorial_url="ftp://x"))["tutorial_url"]
    assert validate_trick(dict(name="Ok", category_id="c", tutorial_url="https://youtu.be/x")) == {}
    assert validate_url("javascript:alert(1)") is False and validate_url("https://a.b") is True
