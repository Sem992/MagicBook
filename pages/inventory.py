import streamlit as st

from components import forms, sidebar, ui
from database import props as dbp, training as dbtraining
from services import session, storage
from services.training import GIMMICK_TYPES
from utils.constants import AVAILABILITY, CONDITIONS, DECK_CATEGORY

d = session.data()
props = sorted(d["props"].values(), key=lambda p: p["name"].lower())

c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
with c1:
    ui.page_header("Инвентарь", f"{len(props)} предметов")
if c2.button("Добавить предмет", type="primary", icon=":material/add:", use_container_width=True):
    forms.prop_dialog()

if not props:
    ui.empty_state("Инвентарь пуст", "Добавьте колоды карт, монеты, кольца и другой реквизит, чтобы привязывать его к фокусам и показам.")
    st.stop()

cats = [c["name"] for c in sorted(d["categories"].values(), key=lambda c: c["sort"]) if c["kind"] == "prop"]
a, b, c = st.columns([3, 2, 2])
q = a.text_input("Поиск", placeholder="Название, описание, категория", label_visibility="collapsed", icon=":material/search:", key="inv_q")
fc = b.multiselect("Категория", cats, placeholder="Все категории", label_visibility="collapsed", key="inv_cat")
fa = c.multiselect("Наличие", list(AVAILABILITY), format_func=AVAILABILITY.get, placeholder="Любое наличие",
                   label_visibility="collapsed", key="inv_av")
words = q.lower().split()
found = [p for p in props if (not fc or p["category_name"] in fc) and (not fa or p["availability"] in fa)
         and all(w in " ".join(filter(None, [p["name"], p["description"], p["category_name"]])).lower() for w in words)]
st.caption(f"Найдено {len(found)} из {len(props)}")
if not found:
    ui.empty_state("Ничего не найдено", "Измените запрос или фильтры.")

focus = st.session_state.pop("inv_open", None)
for i in range(0, len(found), 3):
    for col, p in zip(st.columns(3), found[i:i + 3]):
        with col, st.container(border=True):
            photo = storage.url(session.db(), p["photo_path"])
            if photo:
                st.image(photo, use_container_width=True)
            else:
                placeholder = "Изображение недоступно" if p["photo_path"] else "Нет изображения"
                st.markdown(f'<div style="aspect-ratio:16/9;max-height:112px;border:1px solid var(--border);border-radius:8px;display:grid;place-items:center;color:var(--text3);font-size:12px">{placeholder}</div>',
                            unsafe_allow_html=True)
            warn = ' <span class="mb-chip" style="color:var(--warn)">' + ui.esc(AVAILABILITY[p["availability"]]) + "</span>" \
                if p["availability"] != "in_stock" else ""
            st.markdown(f'<div class="mb-card-top">{ui.category_label(p["category_name"])}{warn}</div>'
                        f'<div class="mb-title">{ui.esc(p["name"])}</div>'
                        + (f'<div class="mb-sub">{ui.esc(p["description"])}</div>' if p["description"] else ""),
                        unsafe_allow_html=True)
            m1, m2, m3 = st.columns([1, 1.4, 1], vertical_alignment="center")
            if m1.button("", key=f"dec_{p['id']}", icon=":material/remove:", disabled=p["quantity"] <= 0, help="Уменьшить"):
                if session.act(dbp.set_quantity, p["id"], p["quantity"] - 1):
                    st.rerun()
            m2.markdown(f'<div style="text-align:center;font-variant-numeric:tabular-nums"><b>{p["quantity"]}</b> шт.</div>', unsafe_allow_html=True)
            if m3.button("", key=f"inc_{p['id']}", icon=":material/add:", help="Увеличить"):
                if session.act(dbp.set_quantity, p["id"], p["quantity"] + 1):
                    st.rerun()

            linked = [d["tricks"][i] for i in p["trick_ids"]]
            with st.expander(f"Фокусов: {len(linked)}", expanded=(focus == p["id"])):
                if p["notes"] or p["condition"]:
                    st.caption(" · ".join(x for x in [CONDITIONS.get(p["condition"]), p["notes"]] if x))
                for t in linked:
                    if st.button(t["name"], key=f"il_{p['id']}_{t['id']}", type="tertiary", use_container_width=True):
                        sidebar.open_trick(t["id"])
                if not linked:
                    st.caption("Пока не привязан ни к одному фокусу")

                if p["category_name"] == DECK_CATEGORY:
                    st.markdown('<div class="mb-section" style="margin-top:12px">Гиммики колоды</div>', unsafe_allow_html=True)
                    gimmicks = p.get("special_cards", [])
                    existing_custom = {
                        (card.get("custom_name") or "").strip().casefold()
                        for card in gimmicks if card["kind"] == "custom"
                    }
                    for gimmick in gimmicks:
                        label = gimmick.get("custom_name") if gimmick["kind"] == "custom" else GIMMICK_TYPES[gimmick["kind"]]
                        with st.container(border=True):
                            st.markdown(f'**{ui.esc(label)}**', unsafe_allow_html=True)
                            if gimmick.get("notes"):
                                st.caption(gimmick["notes"])
                            with st.form(f"gimmick_edit_{gimmick['id']}"):
                                kind = st.selectbox("Тип гиммика", list(GIMMICK_TYPES),
                                    index=list(GIMMICK_TYPES).index(gimmick["kind"]),
                                    format_func=GIMMICK_TYPES.get, key=f"gimmick_kind_{gimmick['id']}")
                                custom_name = st.text_input("Своё название", value=gimmick.get("custom_name") or "",
                                    disabled=kind != "custom", key=f"gimmick_name_{gimmick['id']}")
                                notes = st.text_input("Примечание", value=gimmick.get("notes") or "",
                                    key=f"gimmick_notes_{gimmick['id']}")
                                save_gimmick = st.form_submit_button("Сохранить")
                            if save_gimmick:
                                if session.act(dbtraining.update_special_card, gimmick["id"], kind, custom_name, notes,
                                               ok="Гиммик обновлён"):
                                    st.rerun()
                            if st.button("Удалить", key=f"gimmick_delete_{gimmick['id']}",
                                         type="tertiary", icon=":material/delete:"):
                                if session.act(dbtraining.delete_special_card, gimmick["id"], ok="Гиммик удалён"):
                                    st.rerun()

                    existing_types = {card["kind"] for card in gimmicks if card["kind"] != "custom"}
                    available_types = [kind for kind in GIMMICK_TYPES if kind != "custom" and kind not in existing_types]
                    with st.form(f"gimmick_add_{p['id']}"):
                        st.markdown("**Добавить гиммики**")
                        selected_types = st.multiselect("Готовые типы", available_types,
                            format_func=GIMMICK_TYPES.get, placeholder="Можно выбрать несколько")
                        custom_name = st.text_input("Свой гиммик", placeholder="Например, узкий или авторский тип")
                        notes = st.text_input("Общее примечание", placeholder="Необязательно")
                        add = st.form_submit_button("Добавить", use_container_width=True)
                    if add:
                        if custom_name.strip() and custom_name.strip().casefold() in existing_custom:
                            st.error("Такой собственный гиммик уже добавлен к этой колоде.")
                        elif not selected_types and not custom_name.strip():
                            st.error("Выберите хотя бы один тип или введите свой гиммик.")
                        elif session.act(dbtraining.add_gimmicks, p["id"], selected_types, custom_name, notes,
                                         ok="Гиммики добавлены"):
                            st.rerun()

            e1, e2 = st.columns(2)
            if e1.button("Изменить", key=f"ed_{p['id']}", icon=":material/edit:", use_container_width=True):
                forms.prop_dialog(p["id"])
            if e2.button("Удалить", key=f"rm_{p['id']}", icon=":material/delete:", use_container_width=True):
                forms.confirm(f"Удалить «{p['name']}»? Из всех фокусов он будет убран. Если предмет есть в журнале показов, удалить его нельзя.",
                              dbp.delete_prop, p["id"], ok="Предмет удалён")
