from datetime import datetime

import streamlit as st

from components import forms, ui
from components.trick_card import link_row
from services import session
from utils import helpers
from utils.helpers import fmt_date, fmt_rating, plural

d = session.data()
tricks = list(d["tricks"].values())

c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
with c1:
    today = datetime.now(helpers.tz())
    months = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
    days = "Понедельник Вторник Среда Четверг Пятница Суббота Воскресенье".split()
    ui.page_header(f"{days[today.weekday()]}, {today.day} {months[today.month - 1]}",
                   f"{plural(len(tricks), 'фокус', 'фокуса', 'фокусов')} в репертуаре" if tricks else "Личный архив фокусов")
if c2.button("Добавить фокус", type="primary", icon=":material/add:", use_container_width=True):
    forms.trick_dialog()

if not tricks:
    ui.empty_state("Репертуар пока пуст", "Добавьте первый фокус, затем реквизит, показы и оценки появятся в статистике.")
    st.stop()

rated = [t["rating"] for t in tricks if t["rating"] is not None]
learned = sum(t["status"] == "learned" for t in tricks)
ui.stat_tiles([
    ("Фокусов", len(tricks), f'{sum(t["favorite"] for t in tricks)} в избранном'),
    ("Изучено", learned, f"из {len(tricks)}"),
    ("Показов", len(d["performances"]), "за всё время"),
    ("Предметов реквизита", len(d["props"]), ""),
    ("Средняя оценка", fmt_rating(sum(rated) / len(rated)) if rated else "—", f"оценено {len(rated)} из {len(tricks)}"),
])

season = d["season"]
if season:
    st.markdown(ui.season_hero(season, "home.jpg", slim=True), unsafe_allow_html=True)
    st.page_link("pages/season.py", label="Страница сезона", icon=":material/stars:")

top = [t for t in sorted(tricks, key=lambda t: (t["rating"] or 0, t["rating_filled"]), reverse=True) if t["rating"]][:5]
shows = sorted(d["performances"], key=lambda p: p["performed_at"], reverse=True)[:5]
left, right = st.columns(2, gap="large")
with left:
    if top:
        st.markdown('<div class="mb-section">Лучшие по рейтингу</div>', unsafe_allow_html=True)
        for t in top:
            link_row(t, f'{fmt_rating(t["rating"])} / 5', "top")
with right:
    if shows:
        st.markdown('<div class="mb-section">Недавние показы</div>', unsafe_allow_html=True)
        for p in shows:
            t = d["tricks"].get(p["trick_id"])
            if t:
                link_row(t, fmt_date(p["performed_at"]), f"show_{p['id']}")
