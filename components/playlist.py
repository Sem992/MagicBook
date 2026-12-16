"""The page shared by «Программы» and «Рутины»: both are an ordered list of tricks with comments and durations.
They differ in which tricks may be added, and in the copy."""
import streamlit as st

from components import forms, sidebar, ui
from database.playlists import BY_KIND
from services import session, statistics as stats, storage
from utils.helpers import clean, fmt_duration, move_to, plural

TEXT = {
    "program": dict(page="Программы", sub="Папки с фокусами для выступлений", new="Новая программа", back="Все программы",
                    name="программу", img="programs.jpg", gone="Программа удалена", inside="в программе",
                    empty=("Программ пока нет", "Создайте программу, например «Магия для друзей», и соберите в ней фокусы по порядку.")),
    "routine": dict(page="Рутины", sub="Короткие связки из нескольких фокусов", new="Новая рутина", back="Все рутины",
                    name="рутину", img="routines.jpg", gone="Рутина удалена", inside="в рутине",
                    empty=("Рутин пока нет", "Рутина — несколько фокусов, которые хорошо сочетаются и показываются одним блоком. "
                                            "Отметьте фокусы как «Подходит для рутины» и соберите первую.")),
}


def addable(kind: str, d: dict, items: list) -> list:
    """Programs take any trick. Routines take tricks marked for routines; one that is already in a routine is
    offered again only if it is allowed to live in several."""
    used = {i["trick_id"] for i in items}
    out = [t for t in d["tricks"].values() if t["id"] not in used]
    if kind == "routine":
        out = [t for t in out if t["routine_ok"] and (t["routine_multi"] or t["combo_count"] == 0)]
    return sorted(out, key=lambda t: t["name"].lower())


def page(kind: str):
    pl, tx, d = BY_KIND[kind], TEXT[kind], session.data()
    state = f"{kind}_id"
    lists = sorted(d[pl.table], key=lambda r: r["created_at"], reverse=True)
    items_of = lambda rid: sorted([i for i in d[pl.items] if i[pl.fk] == rid], key=lambda i: i["position"])
    current = next((r for r in lists if r["id"] == st.session_state.get(state)), None)

    if current is None:
        c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
        with c1:
            ui.page_header(tx["page"], tx["sub"])
        if c2.button(tx["new"], type="primary", icon=":material/add:", use_container_width=True):
            forms.playlist_dialog(kind)
        if not lists:
            ui.photo_empty(tx["img"], *tx["empty"])
            return
        for i in range(0, len(lists), 3):
            for col, r in zip(st.columns(3), lists[i:i + 3]):
                with col, st.container(border=True):
                    s = stats.playlist_summary(items_of(r["id"]), d["tricks"], d["props"])
                    cover = storage.url(session.db(), r["cover_path"])
                    if cover:
                        st.image(cover, use_container_width=True)
                    n = plural(s["count"], "фокус", "фокуса", "фокусов").split(" ", 1)[1]
                    st.markdown(f'<div class="mb-card-top"><span class="mb-cat">{ui.esc(r["show_type"] or "")}</span></div>'
                                f'<div class="mb-title">{ui.esc(r["name"])}</div>'
                                f'<div class="mb-meta"><span><b>{s["count"]}</b> {n}</span><span><b>{fmt_duration(s["duration_sec"])}</b></span></div>',
                                unsafe_allow_html=True)
                    if st.button("Открыть", key=f"open_{kind}_{r['id']}", use_container_width=True):
                        st.session_state[state] = r["id"]
                        st.rerun()
        return

    r = current
    items = items_of(r["id"])
    summary = stats.playlist_summary(items, d["tricks"], d["props"])
    top, a0, a1, a2 = st.columns([5, 1.6, 1, 1], vertical_alignment="center")
    if top.button(tx["back"], type="tertiary", icon=":material/arrow_back:"):
        st.session_state.pop(state)
        st.rerun()
    if a0.button("Записать выступление", type="primary", icon=":material/event_available:", disabled=not items,
                 use_container_width=True):
        forms.show_dialog(kind, r["id"])
    if a1.button("Изменить", icon=":material/edit:", use_container_width=True):
        forms.playlist_dialog(kind, r["id"])
    if a2.button("Удалить", icon=":material/delete:", use_container_width=True):
        forms.confirm(f"Удалить {tx['name']} «{r['name']}»? Сами фокусы и журнал показов останутся.", pl.delete, r["id"],
                      ok=tx["gone"], after=lambda: st.session_state.pop(state, None))
    ui.page_header(r["name"], " · ".join(x for x in (r["show_type"], r["description"]) if x))
    unknown = f'у {summary["unknown_duration"]} не указана' if summary["unknown_duration"] else ""
    ui.stat_tiles([("Фокусов", summary["count"], ""), ("Длительность", fmt_duration(summary["duration_sec"]), unknown),
                   ("Предметов реквизита", summary["unique_props"], "без повторов, с колодами")])
    for w in summary["warnings"]:
        st.markdown(f'<div class="mb-warn">{ui.esc(w["message"])}</div>', unsafe_allow_html=True)

    compose, perform = st.tabs(["Состав", "Режим выступления"])
    with compose:
        _compose(kind, d, r, items, summary)
    with perform:
        _perform(d, r, items, summary)


def _compose(kind, d, r, items, summary):
    pl, tx = BY_KIND[kind], TEXT[kind]
    for n, it in enumerate(items, 1):
        t = d["tricks"][it["trick_id"]]
        with st.container(border=True):
            c0, c1, c2, c3, c4 = st.columns([1.1, 4, 1.6, 1.3, 1.3], vertical_alignment="center")
            # the number is the control: type the position you want and everything else shifts
            pos = c0.number_input("Позиция", 1, len(items), n, key=f"pos_{it['id']}_{n}", label_visibility="collapsed")
            if int(pos) != n and session.act(pl.reorder, r["id"], move_to([i["id"] for i in items], it["id"], int(pos))):
                st.rerun()
            with c1:
                if st.button(t["name"], key=f"rn_{it['id']}", type="tertiary", use_container_width=True):
                    sidebar.open_trick(t["id"])
                if it["comment"]:
                    st.caption(it["comment"])
            c2.markdown(ui.status_chip(t["status"]), unsafe_allow_html=True)
            c3.markdown(f'<span style="font-variant-numeric:tabular-nums">{fmt_duration(it["duration_sec"] or t["duration_sec"])}</span>',
                        unsafe_allow_html=True)
            with c4:
                b = st.columns(2)
                with b[0].popover("", icon=":material/tune:", help="Комментарий и длительность"):
                    cm = st.text_area("Комментарий", value=it["comment"] or "", key=f"cm_{it['id']}", height=80)
                    dur = it["duration_sec"] or 0
                    m, s_ = st.columns(2)
                    mi = m.number_input("Минут", 0, 600, dur // 60, key=f"mi_{it['id']}")
                    se = s_.number_input("Секунд", 0, 59, dur % 60, key=f"se_{it['id']}")
                    if st.button("Сохранить", key=f"sv_{it['id']}", type="primary"):
                        if session.act(pl.update_item, it["id"], clean(cm), int(mi * 60 + se) or None, ok="Сохранено"):
                            st.rerun()
                if b[1].button("", key=f"rm_{it['id']}", icon=":material/close:", help="Убрать из списка"):
                    if session.act(pl.remove_trick, it["id"]):
                        session.act(pl.reorder, r["id"], [i["id"] for i in items if i["id"] != it["id"]])  # no gaps in 1..n
                        st.rerun()
    free = addable(kind, d, items)
    if not d["tricks"]:
        st.caption("Сначала добавьте фокусы в коллекцию")
    else:
        empty = "Выберите из коллекции" if free else (
            f"Все подходящие фокусы уже {tx['inside']}" if kind == "program" else
            "Нет доступных фокусов: отметьте их «Подходит для рутины» в карточке")
        a, b = st.columns([4, 1], vertical_alignment="bottom")
        pick = a.selectbox("Добавить фокус", [t["id"] for t in free], index=None, key=f"add_{r['id']}_{len(items)}",
                           format_func=lambda i: d["tricks"][i]["name"], placeholder=empty)
        if b.button("Добавить", type="primary", disabled=not pick, use_container_width=True):
            if session.act(pl.add_trick, r["id"], pick, len(items) + 1, ok="Фокус добавлен"):
                st.rerun()
    if summary["props"]:
        st.markdown('<div class="mb-section" style="margin-top:24px">Необходимый реквизит</div>', unsafe_allow_html=True)
        st.markdown("".join(_prop_row(p) for p in summary["props"]), unsafe_allow_html=True)


def _prop_row(p: dict) -> str:
    why = f' <span class="mb-reason">колода для: {ui.esc(", ".join(p["reasons"]))}</span>' if p["reasons"] else ""
    return (f'<div class="mb-row"><span>{ui.esc(p["name"])}{why}</span>'
            f'<span class="m">{ui.esc(p["category_name"])} · {p["quantity"]} шт.</span></div>')


def _perform(d, r, items, summary):
    if not items:
        st.caption("Добавьте фокусы, чтобы увидеть всё целиком")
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
            why = f' · колода для: {", ".join(p["reasons"])}' if p["reasons"] else ""
            st.checkbox(f'{p["name"]} ({p["quantity"]} шт.){why}', key=f"pack_{r['id']}_{p['id']}")
