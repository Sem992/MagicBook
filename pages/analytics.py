from datetime import datetime, timezone

import streamlit as st

from components import charts, ui
from services import session, statistics as stats
from utils.constants import FORMATS, PERIODS, STATUSES
from utils.helpers import fmt_rating

d = session.data()
tricks = list(d["tricks"].values())
ui.page_header("Аналитика", "Всё считается по вашей базе")
if not tricks:
    ui.empty_state("Данных для аналитики пока нет", "Добавьте фокусы и запишите показы.")
    st.stop()

period = st.segmented_control("Период", list(PERIODS), default="all", format_func=PERIODS.get, key="an_period") or "all"
perfs = stats.in_period(d["performances"], period, datetime.now(timezone.utc))
props = list(d["props"].values())
rated = [t["rating"] for t in tricks if t["rating"] is not None]
by_status = {k: sum(t["status"] == k for t in tricks) for k in STATUSES}

ui.stat_tiles([
    ("Фокусов", len(tricks), ""), ("Изучено", by_status["learned"], ""), ("Изучается", by_status["learning"], ""),
    ("Не изучено", by_status["new"], ""),
    (f"Показов · {PERIODS[period].lower()}", len(perfs), ""),
    ("Показов на фокус", fmt_rating(len(d["performances"]) / len(tricks)), "за всё время"),
    ("Средняя оценка", fmt_rating(sum(rated) / len(rated)) if rated else "—", f"оценено {len(rated)}"),
])

st.markdown("### Активность")
if perfs:
    charts.monthly(stats.monthly_activity(perfs))
else:
    st.caption("За выбранный период показов нет")

a, b = st.columns(2, gap="large")
with a:
    st.markdown("### Фокусы по реквизиту")
    st.caption("Сколько фокусов использует предметы каждой категории")
    counts = stats.tricks_by_prop_category(tricks)
    counts["Без специального реквизита"] = sum(not t["needs_special_props"] for t in tricks)
    charts.hbars(sorted(counts.items(), key=lambda kv: -kv[1]))
with b:
    st.markdown("### Показы по реквизиту")
    st.caption("Сколько показов было с каждым типом реквизита")
    shows = stats.shows_by_prop_category(perfs, d["performance_props"], props)
    if shows:
        charts.hbars(sorted(shows.items(), key=lambda kv: -kv[1]))
    else:
        st.caption("Нет показов с указанным реквизитом")

a, b = st.columns(2, gap="large")
plays = {t["id"]: 0 for t in tricks}
for p in perfs:
    plays[p["trick_id"]] += 1
ordered = sorted(tricks, key=lambda t: (-plays[t["id"]], t["name"].lower()))
with a:
    st.markdown("### Чаще всего показываю")
    top = [(t["name"], plays[t["id"]]) for t in ordered if plays[t["id"]]][:7]
    charts.hbars(top) if top else st.caption("Нет показов за период")
with b:
    st.markdown("### Реже всего показываю")
    low = [(t["name"], plays[t["id"]]) for t in ordered[::-1]][:7]
    charts.hbars(low, accent_first=False)

a, b = st.columns(2, gap="large")
with a:
    st.markdown("### Популярный реквизит")
    pop = stats.shows_by_prop(perfs, d["performance_props"], props)[:7]
    charts.hbars(pop) if pop else st.caption("Нет показов с указанным реквизитом")
with b:
    st.markdown("### Репертуар")
    cat_counts = {}
    for t in tricks:
        cat_counts[t["category_name"]] = cat_counts.get(t["category_name"], 0) + 1
    charts.category_bars(cat_counts)
    fmt_counts = sorted(((FORMATS[k], sum(k in t["formats"] for t in tricks)) for k in FORMATS), key=lambda kv: -kv[1])
    st.caption("По форматам исполнения (у фокуса может быть несколько)")
    charts.hbars(fmt_counts)
