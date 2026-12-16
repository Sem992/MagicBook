import streamlit as st

from components import sidebar, ui
from services import session, statistics as stats
from utils.constants import DIFFICULTY_KEY, RATING_CRITERIA, RATING_LABELS
from utils.helpers import fmt_rating

d = session.data()
tricks = list(d["tricks"].values())
ui.page_header("Рейтинг", "Качество считается по оценкам, опыт — только по реальным показам из журнала")
if not tricks:
    ui.empty_state("Рейтинга пока нет", "Добавьте фокусы, оцените их и записывайте показы в журнал.")
    st.stop()

mode = st.segmented_control("Рейтинг", ["quality", "experience"], default="quality", key="rk_mode", label_visibility="collapsed",
                            format_func={"quality": "Качество", "experience": "Опыт"}.get) or "quality"
cats = [c["name"] for c in sorted(d["categories"].values(), key=lambda c: c["sort"]) if c["kind"] == "trick"]


def row(i, t, score_html, meta_html, key):
    with st.container(border=True):
        st.markdown(f'<div class="mb-rank"><div class="n">{i}</div><div><div class="mb-title" style="margin:0">{ui.esc(t["name"])}</div>'
                    f'<div style="margin-top:4px">{ui.category_label(t["category_name"])}</div></div>'
                    f'<div class="mb-score">{score_html}</div></div>{meta_html}', unsafe_allow_html=True)
        if st.button("Открыть", key=key, type="tertiary"):
            sidebar.open_trick(t["id"])


if mode == "quality":
    c1, c2 = st.columns([3, 2])
    sort = c1.selectbox("Сортировать по", ["overall", *RATING_CRITERIA, DIFFICULTY_KEY], key="rk_sort",
                        format_func=lambda k: "Общей оценке" if k == "overall" else RATING_LABELS[k] + (" (отдельно)" if k == DIFFICULTY_KEY else ""))
    easy_first = sort == DIFFICULTY_KEY
    first = c2.segmented_control("Порядок", ["high", "low"], default="low" if easy_first else "high", key=f"rk_dir_{sort}",
                                 format_func={"high": "Сначала высокие", "low": "Сначала низкие"}.get) or "high"
    tabs = st.tabs(["Все фокусы", *cats])
    for tab, name in zip(tabs, [None, *cats]):
        with tab:
            pool = [t for t in tricks if name is None or t["category_name"] == name]
            if not pool:
                ui.empty_state("В этой категории пока нет фокусов", "")
            ranked = stats.rank(pool, sort, reverse=first == "high")
            val = (lambda t: t["rating"]) if sort == "overall" else (lambda t: t["ratings"].get(sort))
            rated = [t for t in ranked if val(t) is not None]
            for i, t in enumerate(rated, 1):
                prelim = t["rating_filled"] < len(RATING_CRITERIA)
                note = (f'<div class="mb-sub">Заполнено {t["rating_filled"]} из {len(RATING_CRITERIA)} критериев · предварительная оценка</div>'
                        if prelim and t["rating"] is not None else "")
                diff = t["ratings"][DIFFICULTY_KEY]
                note += f'<div class="mb-sub">Техническая сложность: {diff or "—"} из 5, в общую оценку не входит</div>'
                crit = "".join(f'<div>{l}<b>{t["ratings"][k] or "—"}</b></div>' for k, l in RATING_CRITERIA.items())
                shown = fmt_rating(val(t)) if sort == "overall" else val(t)
                row(i, t, shown, f'{note}<div class="mb-crit">{crit}</div>', f"rk_{name}_{t['id']}")
            rest = [t for t in ranked if val(t) is None]
            if rest:
                with st.expander(f"Без оценки: {len(rest)}"):
                    for t in rest:
                        if st.button(t["name"], key=f"ru_{name}_{t['id']}", type="tertiary"):
                            sidebar.open_trick(t["id"])
else:
    most = (st.segmented_control("Порядок", ["most", "least"], default="most", key="rk_exp_dir", label_visibility="collapsed",
                                 format_func={"most": "Больше показов", "least": "Меньше показов"}.get) or "most") == "most"
    tabs = st.tabs(["Все фокусы", *cats])
    for tab, name in zip(tabs, [None, *cats]):
        with tab:
            pool = [t for t in tricks if name is None or t["category_name"] == name]
            if not pool:
                ui.empty_state("В этой категории пока нет фокусов", "")
            for i, t in enumerate(stats.rank_by_plays(pool, most), 1):
                m = t["mastery"]
                row(i, t, t["plays"], f'<div class="mb-sub">{ui.esc(m["name"])} · уровень {m["level"]} из 15</div>', f"rx_{name}_{t['id']}")
