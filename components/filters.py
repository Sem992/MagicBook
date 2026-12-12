import streamlit as st

from utils.constants import AUDIENCES, FORMATS, LEVELS, SORTS, STATUSES

DEFAULTS = {"f_cats": [], "f_formats": [], "f_prep": None, "f_special": None, "f_levels": [], "f_aud": [],
            "f_repeat": None, "f_status": [], "f_fav": False, "f_video": False, "f_tutorial": False, "f_prop": None,
            "f_q": ""}


def _reset():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v


def render(d: dict):
    """Draws search / sort / view / filters. Returns (filters, query, sort_key, descending, view)."""
    for k, v in DEFAULTS.items():
        st.session_state.setdefault(k, v)
    c1, c2, c3, c4 = st.columns([4, 2, 1.6, 2.4], vertical_alignment="bottom")
    q = c1.text_input("Поиск", key="f_q", placeholder="Название, описание, реквизит", label_visibility="collapsed",
                      icon=":material/search:")
    sort = c2.selectbox("Сортировка", list(SORTS), format_func=SORTS.get, key="f_sort", label_visibility="collapsed")
    desc = c3.toggle("По убыванию", key="f_desc")
    view = c4.segmented_control("Вид", ["grid", "table"], default="grid", key="f_view", label_visibility="collapsed",
                                format_func=lambda v: {"grid": ":material/grid_view: Сетка", "table": ":material/table_rows: Таблица"}[v])
    cats = [c["name"] for c in sorted(d["categories"].values(), key=lambda c: c["sort"]) if c["kind"] == "trick"]
    props = sorted(d["props"].values(), key=lambda p: p["name"].lower())
    with st.expander("Фильтры", icon=":material/tune:"):
        a, b, c = st.columns(3)
        a.pills("Реквизит", cats, selection_mode="multi", key="f_cats")
        b.pills("Формат исполнения", list(FORMATS), format_func=FORMATS.get, selection_mode="multi", key="f_formats")
        c.pills("Статус", list(STATUSES), format_func=STATUSES.get, selection_mode="multi", key="f_status")
        a, b, c = st.columns(3)
        a.pills("Сложность", list(LEVELS), format_func=LEVELS.get, selection_mode="multi", key="f_levels")
        b.pills("Аудитория", list(AUDIENCES), format_func=AUDIENCES.get, selection_mode="multi", key="f_aud")
        c.segmented_control("Повтор", ["yes", "no"], key="f_repeat",
                            format_func={"yes": "Можно повторять", "no": "Нельзя сразу"}.get)
        a, b, c = st.columns(3)
        a.segmented_control("Подготовка", ["none", "with"], key="f_prep",
                            format_func={"none": "Без подготовки", "with": "С подготовкой"}.get)
        b.segmented_control("Спецреквизит", ["without", "with"], key="f_special",
                            format_func={"without": "Без", "with": "Со спецреквизитом"}.get)
        c.selectbox("Предмет реквизита", [p["id"] for p in props], index=None, key="f_prop", placeholder="Любой",
                    format_func=lambda i: d["props"][i]["name"])
        a, b, c, e = st.columns([1, 1, 1, 1], vertical_alignment="center")
        a.toggle("В избранном", key="f_fav")
        b.toggle("Есть видео", key="f_video")
        c.toggle("Есть обучение", key="f_tutorial")
        e.button("Сбросить фильтры", on_click=_reset, icon=":material/restart_alt:")
    s = st.session_state
    f = dict(categories=s["f_cats"], formats=s["f_formats"], statuses=s["f_status"], levels=s["f_levels"],
             audiences=s["f_aud"], repeat=s["f_repeat"], prep=s["f_prep"], special=s["f_special"],
             prop_id=s["f_prop"], favorite=s["f_fav"], has_video=s["f_video"], has_tutorial=s["f_tutorial"])
    return f, q, sort, desc, view or "grid"


def active(f: dict) -> int:
    return sum(bool(v) for v in f.values())
