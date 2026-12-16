import streamlit as st

from components import forms, sidebar, ui
from database import performances as dbp
from services import session
from utils.helpers import fmt_date

d = session.data()
perfs = d["performances"]

c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
with c1:
    ui.page_header("Журнал показов", f"{len(perfs)} записей · учитываются только реальные показы")
if c2.button("Записать показ", type="primary", icon=":material/add:", use_container_width=True):
    forms.performance_dialog()
if st.button("Записать выступление с программой или рутиной", icon=":material/playlist_add_check:"):
    forms.show_dialog()

if not perfs:
    ui.empty_state("Показов пока нет", "Записывайте каждый реальный показ: счётчики, рейтинги и аналитика пересчитаются сами.")
    st.stop()

a, b, c = st.columns([2, 3, 1.4], vertical_alignment="bottom")
tid = a.selectbox("Фокус", list(d["tricks"]), index=None, format_func=lambda i: d["tricks"][i]["name"], placeholder="Все фокусы",
                  label_visibility="collapsed", key="pf_filter")
q = b.text_input("Поиск", placeholder="Место, кому показал, комментарий", label_visibility="collapsed", icon=":material/search:", key="pf_q")
asc = c.toggle("Сначала старые", key="pf_asc")
words = q.lower().split()
found = [p for p in perfs if (not tid or p["trick_id"] == tid)
         and all(w in " ".join(filter(None, [p["place"], p["audience_name"], p["comment"]])).lower() for w in words)]
found.sort(key=lambda p: p["performed_at"], reverse=not asc)
st.caption(f"Найдено {len(found)} из {len(perfs)}")
if not found:
    ui.empty_state("Ничего не найдено", "Измените фильтр или запрос.")

limit = st.session_state.setdefault("pf_limit", 30)
for p in found[:limit]:
    with st.container(border=True):
        c1, c2, c3 = st.columns([5, 2.4, 1.6], vertical_alignment="center")
        with c1:
            if st.button(p["trick_name"], key=f"pt_{p['id']}", type="tertiary"):
                sidebar.open_trick(p["trick_id"])
            if p.get("show_title"):
                st.markdown(f'<div class="mb-tag">Выступление: {ui.esc(p["show_title"])}</div>', unsafe_allow_html=True)
            who = " · ".join(x for x in (p["place"], p["audience_name"], f'{p["spectators"]} зрит.' if p["spectators"] else None) if x)
            props = ", ".join(d["props"][i]["name"] for i in p["prop_ids"] if i in d["props"])
            st.markdown(f'<div class="mb-sub">{ui.esc(who) or "Место и зрители не указаны"}</div>'
                        + (f'<div class="mb-sub">Реквизит: {ui.esc(props)}</div>' if props else "")
                        + (f'<div class="mb-sub" style="color:var(--text)">{ui.esc(p["comment"])}</div>' if p["comment"] else ""),
                        unsafe_allow_html=True)
        c2.markdown(f'<div class="m" style="color:var(--text2);font-size:13px">{fmt_date(p["performed_at"], True)}</div>', unsafe_allow_html=True)
        with c3:
            e, r = st.columns(2)
            if e.button("", key=f"pe_{p['id']}", icon=":material/edit:", help="Изменить"):
                forms.performance_dialog(p["id"])
            if r.button("", key=f"pd_{p['id']}", icon=":material/delete:", help="Удалить"):
                forms.confirm(f"Удалить показ «{p['trick_name']}» от {fmt_date(p['performed_at'], True)}?",
                              dbp.delete_performance, p["id"], ok="Показ удалён")
if len(found) > limit and st.button("Показать ещё"):
    st.session_state["pf_limit"] = limit + 30
    st.rerun()
