import streamlit as st

from components import forms, sidebar, ui
from database import props as dbp, training as dbtraining
from services import session, storage
from utils.constants import AVAILABILITY, CONDITIONS, DECK_CATEGORY
from services.training import SPECIAL_CARD_TYPES
from utils.helpers import fmt_date

d = session.data()
props = sorted(d["props"].values(), key=lambda p: p["name"].lower())

c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
with c1:
    ui.page_header("Инвентарь", f"{len(props)} предметов")
if c2.button("Добавить предмет", type="primary", icon=":material/add:", use_container_width=True):
    forms.prop_dialog()

if not props:
    ui.empty_state("Инвентарь пуст", "Добавьте колоды, монеты, кольца и другой реквизит, чтобы привязывать его к фокусам и показам.")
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
                        + (f'<div class="mb-sub">{ui.esc(p["description"])}</div>' if p["description"] else "")
                        + (f'<div class="mb-sub">Гиммик к колоде: {ui.esc(d["props"][p["parent_prop_id"]]["name"])}</div>'
                           if p["parent_prop_id"] else ""), unsafe_allow_html=True)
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
                if p["category_name"] == DECK_CATEGORY or p["gimmick_ids"]:
                    st.markdown('<div class="mb-section" style="margin-top:12px">Совместимые гиммики</div>', unsafe_allow_html=True)
                    for g in (d["props"][i] for i in p["gimmick_ids"]):
                        g1, g2 = st.columns([4, 1], vertical_alignment="center")
                        if g1.button(g["name"], key=f"gm_{p['id']}_{g['id']}", type="tertiary", use_container_width=True):
                            st.session_state["inv_open"] = g["id"]
                            st.rerun()
                        if g2.button("", key=f"gu_{p['id']}_{g['id']}", icon=":material/link_off:", help="Отвязать от колоды"):
                            if session.act(dbp.set_parent, g["id"], None, ok="Гиммик отвязан"):
                                st.rerun()
                    if not p["gimmick_ids"]:
                        st.caption("Гиммики не привязаны")
                    if p["category_name"] == DECK_CATEGORY:
                        st.markdown('<div class="mb-section" style="margin-top:12px">Специальные карты</div>', unsafe_allow_html=True)
                        for card in p.get("special_cards", []):
                            with st.form(f"special_card_edit_{card['id']}"):
                                card_kind = st.selectbox("Тип", list(SPECIAL_CARD_TYPES),
                                    index=list(SPECIAL_CARD_TYPES).index(card["kind"]),
                                    format_func=SPECIAL_CARD_TYPES.get, key=f"sc_edit_kind_{card['id']}")
                                custom_name = st.text_input("Название своего типа", value=card.get("custom_name") or "",
                                    disabled=card_kind != "custom", key=f"sc_edit_name_{card['id']}")
                                card_notes = st.text_input("Примечание", value=card.get("notes") or "",
                                    key=f"sc_edit_notes_{card['id']}")
                                save_card = st.form_submit_button("Сохранить карту")
                            if save_card:
                                if session.act(dbtraining.update_special_card, card["id"], card_kind, custom_name, card_notes,
                                               ok="Специальная карта обновлена"):
                                    st.rerun()
                            if st.button("Удалить карту", key=f"sc_del_{card['id']}", type="tertiary",
                                         icon=":material/delete:"):
                                if session.act(dbtraining.delete_special_card, card["id"], ok="Специальная карта удалена"):
                                    st.rerun()
                        with st.form(f"special_card_add_{p['id']}"):
                            card_kind = st.selectbox("Новый тип", list(SPECIAL_CARD_TYPES),
                                format_func=SPECIAL_CARD_TYPES.get, key=f"sc_kind_{p['id']}")
                            custom_name = st.text_input("Название своего типа", key=f"sc_custom_{p['id']}",
                                disabled=card_kind != "custom")
                            card_notes = st.text_input("Примечание", key=f"sc_notes_{p['id']}")
                            add_card = st.form_submit_button("Добавить карту", use_container_width=True)
                        if add_card:
                            if session.act(dbtraining.add_special_card, p["id"], card_kind, custom_name, card_notes,
                                           ok="Специальная карта добавлена"):
                                st.rerun()
                    free = [x["id"] for x in props if x["id"] != p["id"] and not x["parent_prop_id"] and not x["gimmick_ids"]]
                    pick = st.selectbox("Привязать гиммик", free, index=None, key=f"gp_{p['id']}", placeholder="Выберите предмет",
                                        format_func=lambda i: d["props"][i]["name"])
                    if pick and st.button("Привязать", key=f"ga_{p['id']}"):
                        if session.act(dbp.set_parent, pick, p["id"], ok="Гиммик привязан"):
                            st.rerun()
            e1, e2 = st.columns(2)
            if e1.button("Изменить", key=f"ed_{p['id']}", icon=":material/edit:", use_container_width=True):
                forms.prop_dialog(p["id"])
            if e2.button("Удалить", key=f"rm_{p['id']}", icon=":material/delete:", use_container_width=True):
                forms.confirm(f"Удалить «{p['name']}»? Из всех фокусов он будет убран. Если предмет есть в журнале показов, удалить его нельзя.",
                              dbp.delete_prop, p["id"], ok="Предмет удалён")
