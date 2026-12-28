"""Add / edit dialogs. Each new record gets its id before the form opens, so a double click saves once (upsert by id)."""
from datetime import datetime

import streamlit as st

from database import performances as dbp, playlists, props as dbprops, tricks as dbt, training as dbtraining
from services import session, storage
from services.validation import validate_prop, validate_trick
from utils import helpers
from services.training import GIMMICK_TYPES
from utils.constants import (AUDIENCES, AVAILABILITY, CONDITIONS, DECK_CATEGORY, FORMATS, IMAGE_TYPES, PREP_LEVELS,
                             SHOW_TYPES, STATUSES)
from utils.helpers import clean, new_id


def _cats(d, kind):
    return [c for c in sorted(d["categories"].values(), key=lambda c: c["sort"]) if c["kind"] == kind]


def _upload(folder: str, file):
    """Returns (path or None, error or None)."""
    if file is None:
        return None, None
    try:
        return storage.upload(session.db(), session.user_id(), folder, file), None
    except ValueError as e:
        return None, str(e)


def _new_id(slot: str) -> str:
    return st.session_state.setdefault(slot, new_id())


@st.dialog("Фокус", width="large")
def trick_dialog(trick_id: str | None = None):
    d = session.data()
    t = d["tricks"].get(trick_id) if trick_id else None
    tid = trick_id or _new_id("_new_trick")
    k = lambda n: f"tf_{tid}_{n}"
    tcats = _cats(d, "trick")
    props = sorted(d["props"].values(), key=lambda p: p["name"].lower())
    pfmt = lambda i: f'{d["props"][i]["name"]} · {d["props"][i]["category_name"]}'

    name = st.text_input("Название *", value=t["name"] if t else "", key=k("name"))
    desc = st.text_area("Эффект: что видит зритель", value=(t["description"] or "") if t else "", key=k("desc"), height=80)
    c1, c2 = st.columns(2)
    cat_ids = [c["id"] for c in tcats]
    cat = c1.selectbox("Категория *", cat_ids, key=k("cat"), format_func=lambda i: d["categories"][i]["name"],
                       index=cat_ids.index(t["category_id"]) if t else 0)
    status = c2.selectbox("Статус изучения", list(STATUSES), key=k("status"), format_func=STATUSES.get,
                          index=list(STATUSES).index(t["status"]) if t else 0)
    formats = st.pills("Формат исполнения", list(FORMATS), format_func=FORMATS.get, selection_mode="multi",
                       default=t["formats"] if t else [], key=k("formats"))

    st.markdown("**Реквизит и подготовка**")
    c1, c2, c3 = st.columns(3)
    prep = c1.toggle("Нужна подготовка", value=t["needs_prep"] if t else False, key=k("prep"))
    special = c2.toggle("Нужен спецреквизит", value=t["needs_special_props"] if t else False, key=k("special"))
    helper = c3.toggle("Нужен помощник", value=t["needs_assistant"] if t else False, key=k("helper"))
    prep_level = st.segmented_control("Объём подготовки", list(PREP_LEVELS), format_func=PREP_LEVELS.get, key=k("preplvl"),
                                      default=t["prep_level"] if t else None,
                                      help="Характеристика самого фокуса, не статус изучения. Можно оставить пустым.")
    pids = [p["id"] for p in props]
    main = st.multiselect("Основной реквизит", pids, format_func=pfmt, key=k("main"),
                          default=[p["id"] for p in t["main_props"]] if t else [],
                          placeholder="Выберите из инвентаря" if pids else "Инвентарь пуст")
    extra = st.multiselect("Дополнительный реквизит", [i for i in pids if i not in main], format_func=pfmt, key=k("extra"),
                           default=[p["id"] for p in t["extra_props"] if p["id"] not in main] if t else [],
                           placeholder="Необязательно")
    extra_text = st.text_input("Реквизита нет в инвентаре? Опишите словами", key=k("xtext"),
                               value=(t["extra_props_text"] or "") if t else "")

    st.markdown("**Характеристики**")
    c1, c2 = st.columns(2)
    diff = c1.segmented_control("Сложность", [1, 2, 3, 4, 5], default=t["difficulty"] if t else None, key=k("diff"))
    dur = (t["duration_sec"] or 0) if t else 0
    m, s = c2.columns(2)
    minutes = m.number_input("Минут", 0, 1440, dur // 60, key=k("min"))
    seconds = s.number_input("Секунд", 0, 59, dur % 60, key=k("sec"))
    aud = st.pills("Количество зрителей", list(AUDIENCES), format_func=AUDIENCES.get, selection_mode="multi",
                   default=t["audiences"] if t else [], key=k("aud"))
    c1, c2 = st.columns(2)
    with c1:
        rep = st.segmented_control("Повторный показ", [True, False], key=k("rep"),
                                   default=t["repeatable"] if t else None,
                                   format_func={True: "Можно повторять", False: "Нельзя сразу"}.get)

    st.markdown("**Рутины**")
    c1, c2 = st.columns(2)
    r_ok = c1.toggle("Подходит для рутины", value=t["routine_ok"] if t else False, key=k("rok"))
    r_multi = c2.toggle("Можно использовать в нескольких рутинах", value=t["routine_multi"] if t else False,
                        key=k("rmulti"), disabled=not r_ok)

    st.markdown("**Материалы**")
    url = st.text_input("Ссылка на обучение", value=(t["tutorial_url"] or "") if t else "", key=k("url"),
                        placeholder="https://")
    notes = st.text_area("Личные заметки", value=(t["notes"] or "") if t else "", key=k("notes"), height=100)
    cover = st.file_uploader("Обложка", type=IMAGE_TYPES, key=k("cover"))

    if st.button("Сохранить", type="primary", key=k("save")):
        payload = dict(id=tid, name=clean(name) or "", description=clean(desc), category_id=cat, status=status,
                       needs_prep=prep, needs_special_props=special, needs_assistant=helper, main_props=main,
                       extra_props=extra, extra_props_text=clean(extra_text), difficulty=diff,
                       duration_sec=int(minutes * 60 + seconds) or None, audiences=aud, repeatable=rep,
                       tutorial_url=clean(url), notes=clean(notes), formats=formats,
                       favorite=t["favorite"] if t else False, cover_path=t["cover_path"] if t else None,
                       prep_level=prep_level, routine_ok=r_ok, routine_multi=r_ok and r_multi)
        errors = validate_trick(payload)
        if errors:
            st.error(" ".join(errors.values()))
            return
        path, err = _upload("covers", cover)
        if err:
            st.error(err)
            return
        if path:
            storage.remove(session.db(), payload["cover_path"])
            payload["cover_path"] = path
        before = session.progress()
        if session.act(dbt.save_trick, payload, ok="Фокус сохранён"):
            session.announce(before)
            st.session_state.pop("_new_trick", None)
            st.session_state["trick_id"] = tid
            st.rerun()


@st.dialog("Предмет реквизита", width="large")
def prop_dialog(prop_id: str | None = None):
    d = session.data()
    p = d["props"].get(prop_id) if prop_id else None
    pid = prop_id or _new_id("_new_prop")
    k = lambda n: f"pr_{pid}_{n}"
    pcats = _cats(d, "prop")
    ids = [c["id"] for c in pcats]

    name = st.text_input("Название *", value=p["name"] if p else "", key=k("name"))
    c1, c2, c3 = st.columns(3)
    cat = c1.selectbox("Категория *", ids, key=k("cat"), format_func=lambda i: d["categories"][i]["name"],
                       index=ids.index(p["category_id"]) if p else 0)
    qty = c2.number_input("Количество", 0, 100000, p["quantity"] if p else 1, key=k("qty"))
    avail = c3.selectbox("Наличие", list(AVAILABILITY), format_func=AVAILABILITY.get, key=k("avail"),
                         index=list(AVAILABILITY).index(p["availability"]) if p else 0)
    cond_i = list(CONDITIONS).index(p["condition"]) if p and p["condition"] else None
    cond = st.selectbox("Состояние", list(CONDITIONS), format_func=CONDITIONS.get, index=cond_i, key=k("cond"),
                        placeholder="Не указано")
    desc = st.text_area("Описание", value=(p["description"] or "") if p else "", key=k("desc"), height=72)
    notes = st.text_area("Личные заметки", value=(p["notes"] or "") if p else "", key=k("notes"), height=72)
    # Preserve legacy links, but new gimmicks are stored as attributes of the deck itself.
    parent = p["parent_prop_id"] if p else None
    photo = st.file_uploader("Фотография", type=IMAGE_TYPES, key=k("photo"))

    # Accept the legacy category name too: some existing databases may not yet have
    # applied migration 004, which renames "Карты" to DECK_CATEGORY.
    selected_category_name = d["categories"][cat]["name"] if cat in d["categories"] else None
    if selected_category_name in {DECK_CATEGORY, "Карты"}:
        st.divider()
        st.markdown("**Гиммики колоды**")
        gimmicks = p.get("special_cards", []) if p else []
        existing_custom = {
            (card.get("custom_name") or "").strip().casefold()
            for card in gimmicks if card["kind"] == "custom"
        }
        for gimmick in gimmicks:
            label = gimmick.get("custom_name") if gimmick["kind"] == "custom" else GIMMICK_TYPES[gimmick["kind"]]
            with st.container(border=True):
                st.markdown(f"**{label}**")
                if gimmick.get("notes"):
                    st.caption(gimmick["notes"])
                with st.form(k(f"gimmick_edit_{gimmick['id']}")):
                    kind = st.selectbox("Тип гиммика", list(GIMMICK_TYPES),
                        index=list(GIMMICK_TYPES).index(gimmick["kind"]),
                        format_func=GIMMICK_TYPES.get, key=k(f"gimmick_kind_{gimmick['id']}"))
                    custom_name_edit = st.text_input("Своё название", value=gimmick.get("custom_name") or "",
                        disabled=kind != "custom", key=k(f"gimmick_name_{gimmick['id']}"))
                    gimmick_notes = st.text_input("Примечание", value=gimmick.get("notes") or "",
                        key=k(f"gimmick_notes_{gimmick['id']}"))
                    save_gimmick = st.form_submit_button("Сохранить гиммик")
                if save_gimmick:
                    if session.act(dbtraining.update_special_card, gimmick["id"], kind, custom_name_edit,
                                   gimmick_notes, ok="Гиммик обновлён"):
                        st.rerun()
                if st.button("Удалить гиммик", key=k(f"gimmick_delete_{gimmick['id']}"),
                             type="tertiary", icon=":material/delete:"):
                    if session.act(dbtraining.delete_special_card, gimmick["id"], ok="Гиммик удалён"):
                        st.rerun()

        existing_types = {card["kind"] for card in gimmicks if card["kind"] != "custom"}
        available_types = [kind for kind in GIMMICK_TYPES if kind != "custom" and kind not in existing_types]
        with st.form(k("gimmick_add")):
            st.markdown("**Добавить гиммики**")
            selected_types = st.multiselect("Готовые типы", available_types,
                format_func=GIMMICK_TYPES.get, placeholder="Можно выбрать несколько", key=k("gimmick_types"))
            custom_name = st.text_input("Свой гиммик", placeholder="Например, узкий или авторский тип",
                                        key=k("gimmick_custom"))
            gimmick_notes = st.text_input("Общее примечание", placeholder="Необязательно", key=k("gimmick_add_notes"))
            add_gimmicks = st.form_submit_button("Добавить гиммики", use_container_width=True)
        if add_gimmicks:
            if custom_name.strip() and custom_name.strip().casefold() in existing_custom:
                st.error("Такой собственный гиммик уже добавлен к этой колоде.")
            elif not selected_types and not custom_name.strip():
                st.error("Выберите хотя бы один тип или введите свой гиммик.")
            elif p and session.act(dbtraining.add_gimmicks, pid, selected_types, custom_name, gimmick_notes,
                                   ok="Гиммики добавлены"):
                st.rerun()
            elif not p:
                st.info("Сначала сохраните новую колоду, затем откройте её через «Изменить», чтобы добавить гиммики.")

    if st.button("Сохранить", type="primary", key=k("save")):
        data = dict(name=clean(name) or "", category_id=cat, quantity=int(qty), availability=avail, condition=cond,
                    description=clean(desc), notes=clean(notes), parent_prop_id=parent,
                    photo_path=p["photo_path"] if p else None)
        errors = validate_prop(data)
        if errors:
            st.error(" ".join(errors.values()))
            return
        path, err = _upload("props", photo)
        if err:
            st.error(err)
            return
        if path:
            storage.remove(session.db(), data["photo_path"])
            data["photo_path"] = path
        if session.act(dbprops.save_prop, pid, data, ok="Предмет сохранён"):
            st.session_state.pop("_new_prop", None)
            st.rerun()


@st.dialog("Показ", width="large")
def performance_dialog(perf_id: str | None = None, trick_id: str | None = None):
    d = session.data()
    perf = next((p for p in d["performances"] if p["id"] == perf_id), None) if perf_id else None
    pid = perf_id or _new_id("_new_perf")
    tricks = sorted(d["tricks"].values(), key=lambda t: t["name"].lower())
    if not tricks:
        st.info("Сначала добавьте хотя бы один фокус в коллекцию.")
        return
    ids = [t["id"] for t in tricks]
    start = (perf["trick_id"] if perf else trick_id)
    k = lambda n: f"pf_{pid}_{n}"
    tid = st.selectbox("Фокус *", ids, key=k("trick"), format_func=lambda i: d["tricks"][i]["name"],
                       index=ids.index(start) if start in ids else None, placeholder="Выберите фокус")
    when = helpers.parse_ts(perf["performed_at"]).astimezone(helpers.tz()) if perf else datetime.now(helpers.tz())
    c1, c2 = st.columns(2)
    day = c1.date_input("Дата *", value=when.date(), key=k("day"), format="DD.MM.YYYY")
    time = c2.time_input("Время", value=when.time().replace(second=0, microsecond=0), key=k("time"))
    c1, c2, c3 = st.columns([2, 2, 1])
    place = c1.text_input("Где показал", value=(perf["place"] or "") if perf else "", key=k("place"))
    who = c2.text_input("Кому показал", value=(perf["audience_name"] or "") if perf else "", key=k("who"))
    n = c3.number_input("Зрителей", 0, 100000, perf["spectators"] if perf else None, key=k("n"))
    comment = st.text_area("Комментарий", value=(perf["comment"] or "") if perf else "", key=k("comment"), height=80)

    pids = [p["id"] for p in sorted(d["props"].values(), key=lambda p: p["name"].lower())]
    if perf:
        default = perf["prop_ids"]
    else:  # props linked to the chosen trick; the key includes the trick, so changing it reloads the default
        default = d["tricks"][tid]["prop_ids"] if tid else []
    used = st.multiselect("Использованный реквизит", pids, default=default, key=k(f"props_{tid}"),
                          format_func=lambda i: d["props"][i]["name"],
                          help="По умолчанию подставлен реквизит фокуса. Измените список, если в этот раз было иначе.")
    if st.button("Сохранить показ", type="primary", key=k("save")):
        if not tid:
            st.error("Выберите фокус")
            return
        performed = datetime.combine(day, time).replace(tzinfo=helpers.tz()).isoformat()
        payload = dict(id=pid, trick_id=tid, performed_at=performed, place=clean(place), audience_name=clean(who),
                       spectators=int(n) if n is not None else None, comment=clean(comment), prop_ids=used)
        before = session.progress()
        if session.act(dbp.save_performance, payload, ok="Показ записан"):
            session.announce(before)
            st.session_state.pop("_new_perf", None)
            st.rerun()


LABELS = {"program": ("Программа", "Программа сохранена"), "routine": ("Рутина", "Рутина сохранена")}


@st.dialog("Название и обложка")
def playlist_dialog(kind: str, pid: str | None = None):
    """Create or edit a program (kind="program") or a routine (kind="routine")."""
    pl, d = playlists.BY_KIND[kind], session.data()
    r = next((x for x in d[pl.table] if x["id"] == pid), None) if pid else None
    rid = pid or _new_id(f"_new_{kind}")
    k = lambda n: f"pl_{rid}_{n}"
    name = st.text_input("Название *", value=r["name"] if r else "", key=k("name"))
    kinds = SHOW_TYPES
    cur = r["show_type"] if r and r["show_type"] in kinds else None
    show = st.selectbox("Тип выступления" if kind == "program" else "Тип или формат", kinds,
                        index=kinds.index(cur) if cur else None, key=k("type"), placeholder="Не указан")
    desc = st.text_area("Описание", value=(r["description"] or "") if r else "", key=k("desc"), height=80)
    cover = st.file_uploader("Обложка", type=IMAGE_TYPES, key=k("cover"))
    if st.button("Сохранить", type="primary", key=k("save")):
        if not name.strip():
            st.error("Укажите название")
            return
        path, err = _upload("covers", cover)
        if err:
            st.error(err)
            return
        data = dict(name=name.strip(), description=clean(desc), show_type=show,
                    cover_path=path or (r["cover_path"] if r else None))
        if session.act(pl.save, rid, data, ok=LABELS[kind][1]):
            st.session_state.pop(f"_new_{kind}", None)
            st.session_state[f"{kind}_id"] = rid
            st.rerun()


@st.dialog("Записать выступление", width="large")
def show_dialog(kind: str | None = None, pid: str | None = None):
    """A real performance of a whole program or routine: one journal row per trick that was actually shown."""
    d = session.data()
    options = [(pl.kind, x["id"], f'{LABELS[pl.kind][0]} · {x["name"]}') for pl in playlists.BY_KIND.values()
               for x in sorted(d[pl.table], key=lambda x: x["name"].lower())
               if any(i[pl.fk] == x["id"] for i in d[pl.items])]
    if not options:
        st.info("Сначала соберите программу или рутину хотя бы из одного фокуса.")
        return
    sid = _new_id("_new_show")
    start = next((i for i, o in enumerate(options) if o[:2] == (kind, pid)), None)
    pick = st.selectbox("Что исполнено *", range(len(options)), index=start, format_func=lambda i: options[i][2],
                        key=f"sh_{sid}_pick", placeholder="Программа или рутина")
    if pick is None:
        return
    kind, pid, label = options[pick]
    pl = playlists.BY_KIND[kind]
    title = next(x["name"] for x in d[pl.table] if x["id"] == pid)
    items = sorted([i for i in d[pl.items] if i[pl.fk] == pid], key=lambda i: i["position"])
    k = lambda n: f"sh_{sid}_{pid}_{n}"
    st.markdown('<div class="mb-section">Что действительно показано</div>', unsafe_allow_html=True)
    done = [i for n, i in enumerate(items, 1)
            if st.checkbox(f'{n}. {d["tricks"][i["trick_id"]]["name"]}', value=True, key=k(f"it_{i['id']}"))]
    when = datetime.now(helpers.tz())
    c1, c2 = st.columns(2)
    day = c1.date_input("Дата *", value=when.date(), key=k("day"), format="DD.MM.YYYY")
    time = c2.time_input("Время", value=when.time().replace(second=0, microsecond=0), key=k("time"))
    c1, c2, c3 = st.columns([2, 2, 1])
    place = c1.text_input("Где", key=k("place"))
    who = c2.text_input("Для кого", key=k("who"))
    n = c3.number_input("Зрителей", 0, 100000, None, key=k("n"))
    comment = st.text_area("Комментарий", key=k("comment"), height=72)
    st.caption("Пропущенные номера в журнал не попадают. Каждый показанный фокус получит свой показ, а выступление целиком — отдельную награду сезона.")
    if st.button("Записать выступление", type="primary", key=k("save"), disabled=not done):
        payload = dict(id=sid, kind=kind, title=title, performed_at=datetime.combine(day, time).replace(tzinfo=helpers.tz()).isoformat(),
                       place=clean(place), audience_name=clean(who), spectators=int(n) if n is not None else None,
                       comment=clean(comment), items=[dict(trick_id=i["trick_id"], prop_ids=d["tricks"][i["trick_id"]]["prop_ids"]) for i in done],
                       **{pl.show_fk: pid})
        before = session.progress()
        if session.act(dbp.save_show, payload, ok="Выступление записано"):
            session.announce(before)
            st.session_state.pop("_new_show", None)
            st.rerun()


@st.dialog("Подтверждение")
def confirm(message: str, fn, *args, ok: str, after=None):
    st.write(message)
    c1, c2 = st.columns(2)
    if c1.button("Удалить", type="primary", use_container_width=True, key="confirm_yes"):
        if session.act(fn, *args, ok=ok):
            if after:
                after()
            st.rerun()
    if c2.button("Отмена", use_container_width=True, key="confirm_no"):
        st.rerun()
