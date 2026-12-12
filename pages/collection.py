import pandas as pd
import streamlit as st

from components import filters, forms, sidebar, ui
from components.trick_card import grid
from services import search, session
from utils.constants import FORMATS, STATUSES
from utils.helpers import fmt_rating

d = session.data()
tricks = list(d["tricks"].values())

c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
with c1:
    ui.page_header("Коллекция", f"{len(tricks)} фокусов")
if c2.button("Добавить фокус", type="primary", icon=":material/add:", use_container_width=True):
    forms.trick_dialog()

if not tricks:
    ui.empty_state("Коллекция пуста", "Нажмите «Добавить фокус»: название и категория обязательны, остальное можно заполнить позже.")
    st.stop()

f, query, sort, desc, view = filters.render(d)
found = search.sort_tricks(search.filter_tricks(tricks, f, query), sort, desc)
n_active = filters.active(f)
st.caption(f"Найдено {len(found)} из {len(tricks)}" + (f" · активных фильтров: {n_active}" if n_active else ""))

if not found:
    ui.empty_state("Ничего не найдено", "Измените запрос или нажмите «Сбросить фильтры».")
elif view == "table":
    df = pd.DataFrame([{
        "Название": t["name"], "Категория": t["category_name"], "Формат": ", ".join(FORMATS[x] for x in t["formats"]),
        "Статус": STATUSES[t["status"]], "Сложность": t["difficulty"], "Основной реквизит": ", ".join(p["name"] for p in t["main_props"]),
        "Показов": t["plays"], "Оценка": t["rating"], "Избранное": t["favorite"]} for t in found])
    ev = st.dataframe(df, hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row", key="tbl",
                      column_config={"Оценка": st.column_config.NumberColumn(format="%.1f"),
                                     "Избранное": st.column_config.CheckboxColumn()})
    rows = ev.selection.rows
    if st.button("Открыть выбранный", disabled=not rows, icon=":material/open_in_new:"):
        sidebar.open_trick(found[rows[0]]["id"])
else:
    grid(found, "col")
