import streamlit as st

from components import sidebar, ui
from services import session, statistics as stats
from utils.constants import RATING_CRITERIA
from utils.helpers import fmt_rating

d = session.data()
tricks = list(d["tricks"].values())
ui.page_header("Рейтинги", "Среднее по пяти критериям. Оценки меняются на странице фокуса.")
if not tricks:
    ui.empty_state("Рейтингов пока нет", "Добавьте фокусы и оцените их по пяти критериям.")
    st.stop()

sort = st.selectbox("Сортировать по", ["overall", *RATING_CRITERIA], key="rk_sort",
                    format_func=lambda k: "Общей оценке" if k == "overall" else RATING_CRITERIA[k])
cats = [c["name"] for c in sorted(d["categories"].values(), key=lambda c: c["sort"]) if c["kind"] == "trick"]
tabs = st.tabs(["Все фокусы", *cats])
for tab, name in zip(tabs, [None, *cats]):
    with tab:
        pool = [t for t in tricks if name is None or t["category_name"] == name]
        ranked = stats.rank(pool, sort)
        key = (lambda t: t["rating"]) if sort == "overall" else (lambda t: t["ratings"].get(sort))
        rated = [t for t in ranked if key(t) is not None]
        rest = [t for t in ranked if key(t) is None]
        if not pool:
            ui.empty_state("В этой категории пока нет фокусов", "")
        for i, t in enumerate(rated, 1):
            with st.container(border=True):
                crit = "".join(f'<div>{RATING_CRITERIA[k]}<b>{t["ratings"][k] or "—"}</b></div>' for k in RATING_CRITERIA)
                st.markdown(
                    f'<div class="mb-rank"><div class="n">{i}</div><div><div class="mb-title" style="margin:0">{ui.esc(t["name"])}</div>'
                    f'<div style="margin-top:4px">{ui.category_label(t["category_name"])}</div></div>'
                    f'<div class="mb-score">{fmt_rating(t["rating"])}</div></div><div class="mb-crit">{crit}</div>', unsafe_allow_html=True)
                if st.button("Открыть", key=f"rk_{name}_{t['id']}", type="tertiary"):
                    sidebar.open_trick(t["id"])
        if rest:
            with st.expander(f"Без оценки: {len(rest)}"):
                for t in rest:
                    if st.button(t["name"], key=f"ru_{name}_{t['id']}", type="tertiary"):
                        sidebar.open_trick(t["id"])
