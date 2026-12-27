import re

import streamlit as st

from components import forms, rating, sidebar, ui
from database import tricks as dbt
from services import session, storage
from utils.constants import ALL_CRITERIA, AUDIENCES, FORMATS, PREP_LEVELS, STATUSES, VIDEO_TYPES
from utils.helpers import fmt_date, fmt_duration

d = session.data()
t = d["tricks"].get(st.session_state.get("trick_id"))
if not t:
    ui.empty_state("Фокус не найден", "Возможно, он был удалён. Вернитесь в коллекцию.")
    st.page_link("pages/collection.py", label="В коллекцию", icon=":material/arrow_back:")
    st.stop()


@st.dialog("Видео")
def video_dialog():
    k = lambda n: f"vd_{t['id']}_{n}"
    kind = st.segmented_control("Что это", ["performance", "material"], default="performance", key=k("kind"),
                                format_func={"performance": "Моё исполнение", "material": "Материал"}.get)
    title = st.text_input("Название", key=k("title"), placeholder="Например, «Показ на кухне»")
    up, link = st.tabs(["Загрузить файл", "Ссылка"])
    file = up.file_uploader("Видео до 50 МБ", type=VIDEO_TYPES, key=k("file"))
    url = link.text_input("Ссылка на видео", key=k("url"), placeholder="https://")
    if st.button("Добавить", type="primary", key=k("add")):
        kind = kind or "performance"
        if file is None and not url.strip():
            st.error("Загрузите файл или вставьте ссылку")
            return
        if file is None and not re.match(r"^https?://\S+$", url.strip(), re.I):
            st.error("Ссылка должна начинаться с http:// или https://")
            return
        path = None
        if file is not None:
            try:
                path = storage.upload(session.db(), session.user_id(), "videos" if kind == "performance" else "materials", file)
            except ValueError as e:
                st.error(str(e))
                return
        name = title.strip() or (file.name if file else "Видео")
        if session.act(dbt.add_video, t["id"], name, url=None if file else url.strip(), storage_path=path, kind=kind,
                       ok="Видео добавлено"):
            st.rerun()
        elif path:
            storage.remove(session.db(), path)


def _remove_video(v):
    if session.act(dbt.delete_video, v["id"], ok="Видео удалено"):
        storage.remove(session.db(), v["storage_path"])
        st.rerun()


top, a1, a2 = st.columns([6, 1, 1], vertical_alignment="center")
top.page_link("pages/collection.py", label="Коллекция", icon=":material/arrow_back:")
if a1.button("Изменить", icon=":material/edit:", use_container_width=True):
    forms.trick_dialog(t["id"])
if a2.button("Удалить", icon=":material/delete:", use_container_width=True):
    forms.confirm(f"Удалить «{t['name']}»? Вместе с ним удалятся его показы, оценки и видео.", dbt.delete_trick, t["id"],
                  ok="Фокус удалён", after=lambda: st.switch_page("pages/collection.py"))

st.markdown(f'<div class="mb-card-top" style="margin-top:8px">{ui.category_label(t["category_name"])}</div>'
            f'<h1 style="margin:0 0 16px">{ui.esc(t["name"])}</h1>', unsafe_allow_html=True)

c1, c2, c3 = st.columns([2, 2, 3], vertical_alignment="center")
new_status = c1.selectbox("Статус", list(STATUSES), index=list(STATUSES).index(t["status"]), format_func=STATUSES.get,
                          key=f"st_{t['id']}_{t['status']}", label_visibility="collapsed")
if new_status != t["status"]:
    before = session.progress()
    if session.act(dbt.set_status, t["id"], new_status, ok="Статус изменён"):
        session.announce(before)
        st.rerun()
if c2.button("В избранном" if t["favorite"] else "В избранное", icon=":material/star:" if t["favorite"] else ":material/star_outline:",
             use_container_width=True):
    if session.act(dbt.set_favorite, t["id"], not t["favorite"]):
        st.rerun()
if c3.button("Записать показ", type="primary", icon=":material/event_available:"):
    forms.performance_dialog(trick_id=t["id"])

m = t["mastery"]
nxt = f'{m["plays"]} из {m["next_at"]} показов до «{m["next_name"]}»' if m["next_name"] else "Высший уровень мастерства"
st.markdown(f'<div class="mb-mastery"><div class="k">Мастерство · уровень {m["level"]} из 15</div>'
            f'<div class="name{" none" if not m["level"] else ""}">{ui.esc(m["name"])}</div>'
            f'{ui.bar(m["fraction"])}<div class="sub">{nxt if m["level"] or m["next_name"] else ""}</div></div>', unsafe_allow_html=True)

ui.stat_tiles([("Показов", t["plays"], f"последний: {fmt_date(t['last_played'])}" if t["last_played"] else "ещё не показывал"),
               ("Оценка", ui.score(t["rating"]), f"заполнено {t['rating_total']} из {len(ALL_CRITERIA)}" + ("" if t["rating"] is None or t["rating_filled"] == 13 else ", предварительная")),
               ("Длительность", fmt_duration(t["duration_sec"]), ""),
               ("Сложность", f"{t['difficulty']} / 5" if t["difficulty"] else "—", "")])

main, side = st.columns([3, 2], gap="large")
with main:
    if t["description"]:
        st.markdown(f'<div class="mb-section">Эффект</div><p style="color:var(--text2)">{ui.esc(t["description"])}</p>', unsafe_allow_html=True)
    if t["cover_path"]:
        cover_url = storage.url(session.db(), t["cover_path"])
        if cover_url:
            st.image(cover_url, use_container_width=True)
        else:
            st.caption("Изображение временно недоступно. Проверьте подключение к хранилищу.")
    else:
        st.caption("Обложка не добавлена.")

    st.markdown('<div class="mb-section">Характеристики</div>', unsafe_allow_html=True)
    yes = lambda v: "да" if v else "нет"
    rep = {True: "можно повторять", False: "нельзя сразу", None: "—"}[t["repeatable"]]
    rows = [("Формат", ", ".join(FORMATS[f] for f in t["formats"]) or "—"),
            ("Зрители", ", ".join(AUDIENCES[a] for a in t["audiences"]) or "—"), ("Повторный показ", rep),
            ("Подготовка", yes(t["needs_prep"])),
            *([("Объём подготовки", PREP_LEVELS[t["prep_level"]])] if t["prep_level"] else []),
            *([("Для рутин", "в нескольких" if t["routine_multi"] else "в одной")] if t["routine_ok"] else []), ("Спецреквизит", yes(t["needs_special_props"])),
            ("Помощник", yes(t["needs_assistant"]))]
    st.markdown("".join(f'<div class="mb-row"><span>{k}</span><span class="m" style="color:var(--text)">{ui.esc(v)}</span></div>'
                        for k, v in rows), unsafe_allow_html=True)

    st.markdown('<div class="mb-section" style="margin-top:24px">Реквизит</div>', unsafe_allow_html=True)
    if not (t["main_props"] or t["extra_props"] or t["extra_props_text"]):
        st.caption("Реквизит не указан")
    for label, items in (("Основной", t["main_props"]), ("Дополнительный", t["extra_props"])):
        for p in items:
            p1, p2 = st.columns([3, 2], vertical_alignment="center")
            if p1.button(p["name"], key=f"pp_{p['id']}", type="tertiary", use_container_width=True):
                st.session_state["inv_open"] = p["id"]
                st.switch_page("pages/inventory.py")
            p2.caption(f"{label} · {p['category_name']}")
    if t["extra_props_text"]:
        st.markdown(f'<div class="mb-note">Нет в инвентаре: {ui.esc(t["extra_props_text"])}</div>', unsafe_allow_html=True)

    st.markdown('<div class="mb-section" style="margin-top:24px">Материалы</div>', unsafe_allow_html=True)
    if t["tutorial_url"]:
        st.link_button("Открыть обучение", t["tutorial_url"], icon=":material/school:")
    if not t["videos"] and not t["tutorial_url"]:
        st.caption("Ссылки на обучение и видео пока нет")
    for v in t["videos"]:
        with st.container(border=True):
            st.markdown(f'**{ui.esc(v["title"])}** <span class="mb-chip">{"Исполнение" if v["kind"] == "performance" else "Материал"}</span>',
                        unsafe_allow_html=True)
            if v["storage_path"]:
                link = storage.url(session.db(), v["storage_path"])
                st.video(link) if link else st.warning("Не удалось получить ссылку на файл")
            elif re.search(r"(youtube\.com|youtu\.be|vimeo\.com)", v["url"]):
                st.video(v["url"])
            else:
                st.link_button("Открыть видео", v["url"], icon=":material/play_circle:")
            if st.button("Удалить видео", key=f"dv_{v['id']}", type="tertiary", icon=":material/delete:"):
                forms.confirm(f"Удалить видео «{v['title']}»?", dbt.delete_video, v["id"], ok="Видео удалено")
    if st.button("Добавить видео", icon=":material/video_call:"):
        video_dialog()

    if t["notes"]:
        st.markdown(f'<div class="mb-section" style="margin-top:24px">Заметки</div><p style="color:var(--text2);white-space:pre-wrap">{ui.esc(t["notes"])}</p>',
                    unsafe_allow_html=True)

with side:
    st.markdown('<div class="mb-section">Моя оценка</div>', unsafe_allow_html=True)
    with st.container(border=True):
        rating.editor(t)
    st.markdown('<div class="mb-section" style="margin-top:24px">История показов</div>', unsafe_allow_html=True)
    mine = [p for p in d["performances"] if p["trick_id"] == t["id"]]
    if not mine:
        st.caption("Показов пока нет")
    for p in mine:
        who = ", ".join(x for x in (p["place"], p["audience_name"]) if x)
        st.markdown(f'<div class="mb-row"><span>{ui.esc(who) or "—"}</span><span class="m">{fmt_date(p["performed_at"], True)}</span></div>'
                    + (f'<div class="mb-sub">{ui.esc(p["comment"])}</div>' if p["comment"] else ""), unsafe_allow_html=True)
