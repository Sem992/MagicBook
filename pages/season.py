import streamlit as st

from components import ui
from services import session
from utils.constants import SEASON_LEVELS
from utils.helpers import fmt_date

d = session.data()
s = d["season"]
ui.page_header("Сезон", "Magic Coins за изучение, показы и выступления")

if not s:
    ui.empty_state("Сейчас сезон не активен", "Зимний сезон проходит с 1 декабря по 28 февраля.")
    if d["past_seasons"]:
        st.markdown('<div class="mb-section">Архив сезонов</div>', unsafe_allow_html=True)
        for p in d["past_seasons"]:
            st.markdown(f'**Season {p["number"]:02d} — {ui.esc(p["name_en"])}** · {ui.esc(p["name_ru"])} · '
                        f'уровень {p["final_level"]}, {p["points"]} Magic Coins')
    st.stop()

st.markdown(ui.season_hero(s, "season.jpg"), unsafe_allow_html=True)
if s.get("period_start") and s.get("period_end"):
    st.caption("Период: {} — {}".format(s["period_start"], s["period_end"]))
ui.stat_tiles([("Magic Coins", s["points"], "сумма событий ниже"), ("Уровень", s["level"], "из 50"),
               ("Событий", len(s["events"]), f'с {fmt_date(s["started_at"])}')])

st.markdown('<div class="mb-section">Уровни</div>', unsafe_allow_html=True)
tiles = "".join(f'<div class="mb-lv{" done" if i < s["level"] else " now" if i == s["level"] else ""}" '
                f'title="{need} Magic Coins"><b>{i + 1}</b><span>{need}</span></div>' for i, need in enumerate(SEASON_LEVELS))
st.markdown(f'<div class="mb-levels">{tiles}</div>', unsafe_allow_html=True)

st.markdown('<div class="mb-section">История Magic Coins</div>', unsafe_allow_html=True)
if not s["events"]:
    st.caption("Событий пока нет: Magic Coins начисляются за изученный фокус (+1), показ в журнале (+3) и выступление с программой или рутиной (+5)")
shown = st.session_state.get("season_shown", 20)
for e in s["events"][:shown]:
    c1, c2, c3 = st.columns([5, 2, 1], vertical_alignment="center")
    c1.markdown(f'**{ui.esc(e["label"])}**' + (f' · {ui.esc(e["detail"])}' if e["detail"] else ""))
    c2.caption(fmt_date(e["created_at"], True))
    c3.markdown(f'<div style="text-align:right;color:var(--gold)">+{e["points"]} MC</div>', unsafe_allow_html=True)
if len(s["events"]) > shown and st.button("Показать ещё"):
    st.session_state["season_shown"] = shown + 20
    st.rerun()

if d["past_seasons"]:
    st.markdown('<div class="mb-section">Архив</div>', unsafe_allow_html=True)
    for p in d["past_seasons"]:
        st.markdown(f'**Season {p["number"]:02d} — {ui.esc(p["name_en"])}** · {ui.esc(p["name_ru"])} · '
                    f'уровень {p["final_level"]}, {p["points"]} Magic Coins')

