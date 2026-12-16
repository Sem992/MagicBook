import streamlit as st

from components import forms, ui
from database import seasons as dbs
from services import session
from utils.constants import SEASON_LEVELS
from utils.helpers import fmt_date, plural

d = session.data()
s = d["season"]
ui.page_header("Сезон", "Очки за изученные фокусы, показы и выступления с программами и рутинами")

if not s:
    ui.empty_state("Сезон не запущен", "Сезон создаётся при первой настройке. Перезайдите или обратитесь к владельцу приложения.")
    st.stop()

st.markdown(ui.season_hero(s, "season.jpg"), unsafe_allow_html=True)
ui.stat_tiles([("Очков", s["points"], "сумма событий ниже"), ("Уровень", s["level"], "из 50"),
               ("Событий", len(s["events"]), f'с {fmt_date(s["started_at"])}')])

st.markdown('<div class="mb-section">Уровни</div>', unsafe_allow_html=True)
tiles = "".join(f'<div class="mb-lv{" done" if i < s["level"] else " now" if i == s["level"] else ""}" '
                f'title="{need} очков"><b>{i + 1}</b><span>{need}</span></div>' for i, need in enumerate(SEASON_LEVELS))
st.markdown(f'<div class="mb-levels">{tiles}</div>', unsafe_allow_html=True)

st.markdown('<div class="mb-section">История</div>', unsafe_allow_html=True)
if not s["events"]:
    st.caption("Событий пока нет: очки начисляются за изученный фокус (+1), показ в журнале (+3) и выступление с программой или рутиной (+5)")
shown = st.session_state.get("season_shown", 20)
for e in s["events"][:shown]:
    c1, c2, c3 = st.columns([5, 2, 1], vertical_alignment="center")
    c1.markdown(f'**{ui.esc(e["label"])}**' + (f' · {ui.esc(e["detail"])}' if e["detail"] else ""))
    c2.caption(fmt_date(e["created_at"], True))
    c3.markdown(f'<div style="text-align:right;color:var(--gold)">+{e["points"]}</div>', unsafe_allow_html=True)
if len(s["events"]) > shown and st.button("Показать ещё"):
    st.session_state["season_shown"] = shown + 20
    st.rerun()

if d["past_seasons"]:
    st.markdown('<div class="mb-section">Архив</div>', unsafe_allow_html=True)
    for p in d["past_seasons"]:
        st.markdown(f'**Season {p["number"]:02d} — {ui.esc(p["name_en"])}** · {ui.esc(p["name_ru"])} · '
                    f'уровень {p["final_level"]}, {plural(p["points"], "очко", "очка", "очков")}')


@st.dialog("Завершить сезон")
def finish_dialog():
    st.write(f'Сезон «{s["name_ru"]}» уйдёт в архив с {plural(s["points"], "очком", "очками", "очками")} и уровнем {s["level"]}. '
             "Мастерство фокусов не сбрасывается, новый сезон начнётся с нуля.")
    ru = st.text_input("Название нового сезона")
    en = st.text_input("Название по-английски")
    if st.button("Завершить и начать новый", type="primary", disabled=not (ru.strip() and en.strip()), use_container_width=True):
        if session.act(dbs.start_next, ru.strip(), en.strip(), s["level"], ok="Новый сезон начат"):
            st.rerun()


with st.expander("Управление сезоном"):
    st.caption("Архивирует текущий сезон и открывает следующий. Действие нельзя отменить")
    if st.button("Завершить сезон"):
        finish_dialog()
