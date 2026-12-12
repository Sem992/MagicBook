import streamlit as st

from components import forms, sidebar, ui
from database import routines as dbr
from services import session, statistics as stats, storage
from utils.constants import STATUSES
from utils.helpers import clean, fmt_duration, plural

d = session.data()
routines = sorted(d["routines"], key=lambda r: r["created_at"], reverse=True)
items_of = lambda rid: sorted([i for i in d["routine_tricks"] if i["routine_id"] == rid], key=lambda i: i["position"])
current = next((r for r in routines if r["id"] == st.session_state.get("routine_id")), None)

if current is None:
    c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
    with c1:
        ui.page_header("Программы", "Папки с фокусами для выступлений")
    if c2.button("Новая программа", type="primary", icon=":material/add:", use_container_width=True):
        forms.routine_dialog()
    if not routines:
        ui.empty_state("Программ пока нет", "Создайте папку, например «Магия для друзей», и соберите в ней фокусы по порядку.")
        st.stop()
    for i in range(0, len(routines), 3):
        for col, r in zip(st.columns(3), routines[i:i + 3]):
            with col, st.container(border=True):
                s = stats.routine_summary(items_of(r["id"]), d["tricks"])
                cover = storage.url(session.db(), r["cover_path"])
                if cover:
                    st.image(cover, use_container_width=True)
                st.markdown(f'<div class="mb-card-top"><span class="mb-cat">{ui.esc(r["show_type"] or "Программа")}</span></div>'
                            f'<div class="mb-title">{ui.esc(r["name"])}</div>'
                            f'<div class="mb-meta"><span><b>{s["count"]}</b> {plural(s["count"], "фокус", "фокуса", "фокусов").split(" ", 1)[1]}</span><span><b>{fmt_duration(s["duration_sec"])}</b></span></div>',
                            unsafe_allow_html=True)
                if st.button("Открыть", key=f"ro_{r['id']}", use_container_width=True):
                    st.session_state["routine_id"] = r["id"]
                    st.rerun()
    st.stop()

# ---- one program ---------------------------------------------------------------------------
r = current
items = items_of(r["id"])
summary = stats.routine_summary(items, d["tricks"])
top, a1, a2 = st.columns([6, 1, 1], vertical_alignment="center")
if top.button("Все программы", type="tertiary", icon=":material/arrow_back:"):
    st.session_state.pop("routine_id")
    st.rerun()
if a1.button("Изменить", icon=":material/edit:", use_container_width=True):
    forms.routine_dialog(r["id"])
if a2.button("Удалить", icon=":material/delete:", use_container_width=True):
    forms.confirm(f"Удалить программу «{r['name']}»? Сами фокусы останутся в коллекции.", dbr.delete_routine, r["id"],
                  ok="Программа удалена", after=lambda: st.session_state.pop("routine_id", None))
ui.page_header(r["name"], " · ".join(x for x in (r["show_type"], r["description"]) if x))
unknown = f'у {summary["unknown_duration"]} не указана' if summary["unknown_duration"] else ""
ui.stat_tiles([("Фокусов", summary["count"], ""), ("Длительность", fmt_duration(summary["duration_sec"]), unknown),
               ("Предметов реквизита", summary["unique_props"], "без повторов")])

for w in summary["warnings"]:
    st.markdown(f'<div class="mb-warn">{ui.esc(w["message"])}</div>', unsafe_allow_html=True)

compose, perform = st.tabs(["Состав", "Режим выступления"])
with compose:
    for n, it in enumerate(items):
        t = d["tricks"][it["trick_id"]]
        with st.container(border=True):
            c0, c1, c2, c3, c4 = st.columns([0.7, 4, 1.8, 1.4, 1.6], vertical_alignment="center")
            c0.markdown(f'<div class="mb-score" style="color:var(--text3)">{n + 1}</div>', unsafe_allow_html=True)
            with c1:
                if st.button(t["name"], key=f"rn_{it['id']}", type="tertiary", use_container_width=True):
                    sidebar.open_trick(t["id"])
                if it["comment"]:
                    st.caption(it["comment"])
            c2.markdown(f'{ui.status_chip(t["status"])}', unsafe_allow_html=True)
            c3.markdown(f'<span style="font-variant-numeric:tabular-nums">{fmt_duration(it["duration_sec"] or t["duration_sec"])}</span>',
                        unsafe_allow_html=True)
            with c4:
                b = st.columns(4)
                if b[0].button("", key=f"up_{it['id']}", icon=":material/arrow_upward:", disabled=n == 0, help="Выше"):
                    ids = [i["id"] for i in items]
                    ids[n - 1], ids[n] = ids[n], ids[n - 1]
                    if session.act(dbr.reorder, r["id"], ids):
                        st.rerun()
                if b[1].button("", key=f"dn_{it['id']}", icon=":material/arrow_downward:", disabled=n == len(items) - 1, help="Ниже"):
                    ids = [i["id"] for i in items]
                    ids[n + 1], ids[n] = ids[n], ids[n + 1]
                    if session.act(dbr.reorder, r["id"], ids):
                        st.rerun()
                with b[2].popover("", icon=":material/tune:", help="Комментарий и длительность"):
                    cm = st.text_area("Комментарий", value=it["comment"] or "", key=f"cm_{it['id']}", height=80)
                    dur = it["duration_sec"] or 0
                    m, s_ = st.columns(2)
                    mi = m.number_input("Минут", 0, 600, dur // 60, key=f"mi_{it['id']}")
                    se = s_.number_input("Секунд", 0, 59, dur % 60, key=f"se_{it['id']}")
                    if st.button("Сохранить", key=f"sv_{it['id']}", type="primary"):
                        if session.act(dbr.update_item, it["id"], clean(cm), int(mi * 60 + se) or None, ok="Сохранено"):
                            st.rerun()
                if b[3].button("", key=f"rm_{it['id']}", icon=":material/close:", help="Убрать из программы"):
                    if session.act(dbr.remove_trick, it["id"]):
                        left = [i["id"] for i in items if i["id"] != it["id"]]
                        session.act(dbr.reorder, r["id"], left)  # keep positions 1..n without gaps
                        st.rerun()
    free = [t for t in sorted(d["tricks"].values(), key=lambda t: t["name"].lower()) if t["id"] not in {i["trick_id"] for i in items}]
    if not d["tricks"]:
        st.caption("Сначала добавьте фокусы в коллекцию")
    else:
        a, b = st.columns([4, 1], vertical_alignment="bottom")
        pick = a.selectbox("Добавить фокус", [t["id"] for t in free], index=None, key=f"add_{r['id']}_{len(items)}",
                           format_func=lambda i: d["tricks"][i]["name"], placeholder="Выберите из коллекции" if free else "Все фокусы уже в программе")
        if b.button("Добавить", type="primary", disabled=not pick, use_container_width=True):
            if session.act(dbr.add_trick, r["id"], pick, len(items) + 1, ok="Фокус добавлен"):
                st.rerun()
    if summary["props"]:
        st.markdown('<div class="mb-section" style="margin-top:24px">Необходимый реквизит</div>', unsafe_allow_html=True)
        st.markdown("".join(f'<div class="mb-row"><span>{ui.esc(p["name"])}</span><span class="m">{ui.esc(p["category_name"])} · {p["quantity"]} шт.</span></div>'
                            for p in summary["props"]), unsafe_allow_html=True)

with perform:
    if not items:
        st.caption("Добавьте фокусы, чтобы увидеть программу целиком")
    for n, it in enumerate(items, 1):
        t = d["tricks"][it["trick_id"]]
        props = ", ".join(p["name"] for p in t["main_props"] + t["extra_props"])
        st.markdown(f'<div class="mb-rank" style="padding:16px 0;border-bottom:1px solid var(--line)"><div class="n">{n}</div>'
                    f'<div><div class="mb-title" style="margin:0;font-size:22px;line-height:28px">{ui.esc(t["name"])}</div>'
                    f'<div class="mb-sub">{ui.esc(props) or "Без реквизита"}</div>'
                    + (f'<div class="mb-sub" style="color:var(--text)">{ui.esc(it["comment"])}</div>' if it["comment"] else "")
                    + f'</div><div class="m" style="color:var(--text2)">{fmt_duration(it["duration_sec"] or t["duration_sec"])}</div></div>',
                    unsafe_allow_html=True)
    if summary["props"]:
        st.markdown('<div class="mb-section" style="margin-top:24px">Взять с собой</div>', unsafe_allow_html=True)
        for p in summary["props"]:
            st.checkbox(f'{p["name"]} ({p["quantity"]} шт.)', key=f"pack_{r['id']}_{p['id']}")
