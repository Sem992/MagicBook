from datetime import datetime, timezone

import streamlit as st

from components import forms, ui
from components.trick_card import link_row
from services import session
from utils import helpers
from utils.helpers import fmt_date, fmt_rating, parse_ts, plural

d = session.data()
tricks = list(d["tricks"].values())
now = datetime.now(timezone.utc)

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

left, right = st.columns(2, gap="large")


def block(col, title, items, meta, key, empty):
    with col:
        st.markdown(f'<div class="mb-section">{title}</div>', unsafe_allow_html=True)
        if not items:
            st.caption(empty)
        for t in items[:5]:
            link_row(t, meta(t), key)


by = lambda f, rev=True: sorted(tricks, key=f, reverse=rev)
block(left, "Недавно добавленные", by(lambda t: t["created_at"]), lambda t: fmt_date(t["created_at"]), "new", "")
shown = by(lambda t: t["last_played"] or "")
block(left, "Недавно показанные", [t for t in shown if t["last_played"]], lambda t: fmt_date(t["last_played"]), "shown",
      "Пока нет ни одного показа")
block(left, "Последние изменения", by(lambda t: t["updated_at"]), lambda t: fmt_date(t["updated_at"], True), "upd", "")
block(right, "Избранное", [t for t in by(lambda t: t["name"].lower(), False) if t["favorite"]], lambda t: t["category_name"],
      "fav", "Отметьте звёздочкой фокусы, к которым возвращаетесь чаще всего")
block(right, "Лучшие по рейтингу", [t for t in by(lambda t: (t["rating"] or 0, t["rating_filled"])) if t["rating"]],
      lambda t: f'{fmt_rating(t["rating"])} / 5', "top", "Оценок пока нет")
stale = sorted([t for t in tricks if t["status"] == "learned" and (not t["last_played"] or (now - parse_ts(t["last_played"])).days >= 30)],
               key=lambda t: t["last_played"] or "")
block(right, "Давно не показывал", stale, lambda t: fmt_date(t["last_played"]) if t["last_played"] else "ещё не показывал",
      "stale", "Все изученные фокусы показаны за последние 30 дней")
