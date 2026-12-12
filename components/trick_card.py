import streamlit as st

from components import sidebar, ui
from database import tricks as dbt
from services import session
from utils.constants import FORMATS
from utils.helpers import fmt_rating, plural


def card(t: dict, key: str):
    with st.container(border=True):
        main = t["main_props"][0]["name"] if t["main_props"] else None
        chips = "".join(f'<span class="mb-chip">{ui.esc(FORMATS[f])}</span> ' for f in t["formats"])
        st.markdown(
            f'<div class="mb-card-top">{ui.category_label(t["category_name"])}{ui.star(t["favorite"])}</div>'
            f'<div class="mb-title">{ui.esc(t["name"])}</div>'
            f'<div class="mb-sub">{ui.esc(main) if main else "Реквизит не указан"}</div>'
            f'<div class="mb-meta"><span>{ui.pips(t["difficulty"])}</span>'
            f'<span><b>{t["plays"]}</b> {plural(t["plays"], "показ", "показа", "показов").split(" ", 1)[1]}</span>'
            f'<span>Оценка <b>{fmt_rating(t["rating"])}</b></span></div>'
            f'<div class="mb-chips">{ui.status_chip(t["status"])} {chips}</div>',
            unsafe_allow_html=True)
        c1, c2 = st.columns([4, 1])
        if c1.button("Открыть", key=f"open_{key}_{t['id']}", use_container_width=True):
            sidebar.open_trick(t["id"])
        if c2.button("", key=f"fav_{key}_{t['id']}", type="tertiary", help="Избранное",
                     icon=":material/star:" if t["favorite"] else ":material/star_outline:"):
            if session.act(dbt.set_favorite, t["id"], not t["favorite"]):
                st.rerun()


def grid(tricks: list, key: str, cols: int = 3):
    for i in range(0, len(tricks), cols):
        row = st.columns(cols)
        for col, t in zip(row, tricks[i:i + cols]):
            with col:
                card(t, key)


def link_row(t: dict, meta: str, key: str):
    c1, c2 = st.columns([3, 2], vertical_alignment="center")
    if c1.button(t["name"], key=f"lr_{key}_{t['id']}", type="tertiary", use_container_width=True):
        sidebar.open_trick(t["id"])
    c2.markdown(f'<div class="m" style="text-align:right;color:var(--text3);font-size:12px">{ui.esc(meta)}</div>',
                unsafe_allow_html=True)
