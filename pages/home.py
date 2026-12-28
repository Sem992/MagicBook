from datetime import datetime

import streamlit as st

from components import forms, ui
from components.trick_card import link_row
from services import session
from utils import helpers
from utils.helpers import fmt_date, fmt_rating

d = session.data()
tricks = list(d["tricks"].values())
today = datetime.now(helpers.tz())

c1, c2 = st.columns([4, 1], vertical_alignment="center")
with c1:
    ui.page_header("Главная", "Сводка за всё время")
if c2.button("Добавить фокус", type="primary", icon=":material/add:", use_container_width=True):
    forms.trick_dialog()

if not tricks:
    ui.empty_state("Репертуар пока пуст", "Добавьте первый фокус, затем здесь появятся показатели коллекции и показов.")
    st.stop()

learned = sum(t["status"] == "learned" for t in tricks)
learning = sum(t["status"] == "learning" for t in tricks)
rated = [t["rating"] for t in tricks if t["rating"] is not None]
rating_value = fmt_rating(sum(rated) / len(rated)) if rated else "—"
plays = len(d["performances"])
favorites = sum(bool(t["favorite"]) for t in tricks)
progress = learned / len(tricks) if tricks else 0

st.markdown(
    f'<div class="mb-dashboard">'
    f'<section class="mb-primary-metric"><div><div class="eyebrow">Фокусы в репертуаре</div>'
    f'<div class="value">{len(tricks)}</div>'
    f'<div class="detail">{learned} изучено · {learning} в процессе · {len(tricks) - learned - learning} не изучено</div></div>'
    f'<div><div class="track"><i style="width:{progress * 100:.1f}%"></i></div>'
    f'<div class="detail" style="margin-top:7px">{progress * 100:.0f}% репертуара изучено</div></div></section>'
    f'<div class="mb-side-metrics">'
    f'<div class="mb-mini-metric"><div class="k">Реальные показы</div><div class="v">{plays}</div><div class="s">за всё время</div></div>'
    f'<div class="mb-mini-metric"><div class="k">Средняя оценка</div><div class="v">{rating_value}<span style="font-size:12px;color:var(--text3)"> / 5</span></div><div class="s">оценено {len(rated)} фокусов</div></div>'
    f'<div class="mb-mini-metric"><div class="k">В избранном</div><div class="v">{favorites}</div><div class="s">фокусов</div></div>'
    f'<div class="mb-mini-metric"><div class="k">Реквизит</div><div class="v">{len(d["props"])}</div><div class="s">предметов в инвентаре</div></div>'
    f'</div></div>', unsafe_allow_html=True)

season = d["season"]
if season:
    st.markdown(ui.season_hero(season, "home.svg", slim=True), unsafe_allow_html=True)
    st.page_link("pages/season.py", label="Открыть сезон", icon=":material/arrow_forward:")

top = [t for t in sorted(tricks, key=lambda t: (t["rating"] or 0, t["rating_filled"]), reverse=True) if t["rating"]][:5]
shows = sorted(d["performances"], key=lambda p: p["performed_at"], reverse=True)[:5]
left, right = st.columns(2, gap="large")
with left:
    st.markdown('<div class="mb-section">Лучшие по рейтингу</div>', unsafe_allow_html=True)
    if top:
        for t in top:
            link_row(t, f'{fmt_rating(t["rating"])} / 5', "top")
    else:
        st.caption("Пока нет оценённых фокусов")
with right:
    st.markdown('<div class="mb-section">Недавние показы</div>', unsafe_allow_html=True)
    if shows:
        for p in shows:
            t = d["tricks"].get(p["trick_id"])
            if t:
                link_row(t, fmt_date(p["performed_at"]), f"show_{p['id']}")
    else:
        st.caption("Журнал показов пока пуст")
