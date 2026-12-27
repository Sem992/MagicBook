import streamlit as st

from components import ui
from database import training as dbtraining, tricks as dbtricks
from services import session
from services.training import (
    ORDINARY_CHECKPOINTS, SPECIAL_CARD_TYPES, checkpoint_state,
    is_card_trick, matches_required_cards,
)

d = session.data()
tricks = sorted(d["tricks"].values(), key=lambda item: item["name"].casefold())
ui.page_header("Обучение", "Практика фокусов отдельно от журнала выступлений")
if not tricks:
    ui.empty_state("Нет фокусов", "Добавьте фокус в коллекцию, чтобы начать обучение.")
    st.stop()

requested_id = st.session_state.pop("training_trick_id", None)
ids = [item["id"] for item in tricks]
initial = ids.index(requested_id) if requested_id in ids else 0
selected = st.selectbox("Фокус", ids, index=initial,
                        format_func=lambda value: d["tricks"][value]["name"], key="training_selected")
t = d["tricks"][selected]
card_mode = is_card_trick(t)
row = t.get("training") or {}
repetitions = int(row.get("repetitions") or 0)
state = t.get("training_state")

if state is not None:
    desired_status = "learned" if state["learned"] else ("learning" if repetitions or t.get("training_decks") else "new")
    if t.get("stored_status") != desired_status:
        if session.act(dbtricks.set_status, selected, desired_status):
            st.rerun()

st.markdown(f"### {ui.esc(t['name'])}")
st.caption("Карточный фокус" if card_mode else "Обычный фокус")

all_cards = []
for deck in d["props"].values():
    for card in deck.get("special_cards", []):
        all_cards.append((deck, card))
requirement_options = {}
for deck, card in all_cards:
    key = f"{card['kind']}::{(card.get('custom_name') or '').strip().casefold()}"
    requirement_options[key] = (card["kind"], card.get("custom_name"))
current_keys = []
for req in t.get("special_card_requirements", []):
    key = f"{req['kind']}::{(req.get('custom_name') or '').strip().casefold()}"
    if key in requirement_options and key not in current_keys:
        current_keys.append(key)

if card_mode:
    with st.expander("Необходимые специальные карты", expanded=bool(t.get("special_card_requirements"))):
        if not requirement_options:
            st.caption("Сначала добавьте специальные карты в карточки колод в разделе «Инвентарь».")
        else:
            labels = {}
            for key, (kind, custom_name) in requirement_options.items():
                label = SPECIAL_CARD_TYPES[kind]
                if custom_name:
                    label += f" · {custom_name}"
                labels[key] = label
            chosen = st.multiselect("Что требуется для этого фокуса", list(labels),
                                    default=current_keys, format_func=lambda key: labels[key],
                                    key=f"training_requirements_{selected}")
            if st.button("Сохранить требования", key=f"save_req_{selected}"):
                payload = [dict(kind=requirement_options[key][0], custom_name=requirement_options[key][1])
                           for key in chosen]
                if session.act(dbtraining.set_requirements, selected, payload, ok="Требования сохранены"):
                    st.rerun()

st.markdown("#### Этап 1. Базовое изучение")
target = 10 if card_mode else 20
progress = min(repetitions, target)
st.progress(progress / target)
st.markdown(f"**{progress} / {target} повторений**")
left, right = st.columns(2)
if left.button("− 1", key=f"rep_down_{selected}", disabled=repetitions <= 0, use_container_width=True):
    if session.act(dbtraining.set_repetitions, selected, repetitions - 1, ok="Прогресс обновлён"):
        st.rerun()
if right.button("+ 1 повторение", key=f"rep_up_{selected}", disabled=repetitions >= target,
                type="primary", use_container_width=True):
    if session.act(dbtraining.set_repetitions, selected, min(target, repetitions + 1), ok="Повторение засчитано"):
        st.rerun()

if not card_mode:
    checkpoint = checkpoint_state(repetitions)
    st.markdown("#### Контрольные отметки")
    st.markdown("  ·  ".join(("☑ " if n in checkpoint["completed"] else "○ ") + str(n)
                            for n in ORDINARY_CHECKPOINTS))
    st.caption("Отметки сохраняются автоматически при каждом повторении. Для исправления используйте −1.")
    if checkpoint["learned"]:
        st.success("Фокус изучен: выполнено 20 повторений.")
else:
    st.markdown("#### Этап 2. Практика с колодами")
    if repetitions < 10:
        st.info(f"Сначала завершите базовый этап. Осталось повторений: {10 - repetitions}.")
    else:
        decks = [p for p in d["props"].values() if p["category_name"] == "Карты"
                 and p["availability"] == "in_stock" and int(p.get("quantity") or 0) > 0]
        requirements = t.get("special_card_requirements", [])
        suitable = [deck for deck in decks if matches_required_cards(deck.get("special_cards", []), requirements)]
        if requirements and not suitable:
            st.warning("В инвентаре нет колоды со всеми необходимыми специальными картами.")
        elif not decks:
            st.info("В инвентаре пока нет доступных колод. Базовый этап сохранён; фокус будет изучен, когда не останется обязательной практики.")
        else:
            completed = {item["deck_prop_id"] for item in t.get("training_decks", [])
                         if item.get("deck_prop_id") and item.get("completed_at")}
            practice_decks = suitable if requirements else decks
            for deck in practice_decks:
                checked = deck["id"] in completed
                value = st.checkbox(f"{deck['name']} — {'пройдено' if checked else 'не пройдено'}",
                                    value=checked, key=f"deck_practice_{selected}_{deck['id']}")
                if value != checked:
                    if session.act(dbtraining.mark_deck_practice, selected, deck["id"], deck["name"], value,
                                   ok="Практика сохранена" if value else "Отметка снята"):
                        st.rerun()
            remaining = sum(deck["id"] not in completed for deck in practice_decks)
            if remaining == 0:
                st.success("Практика завершена со всеми подходящими колодами.")
    if state and state.get("learned"):
        st.success("Фокус изучен. Новые подходящие колоды появятся в дополнительной практике.")

if state:
    status = "Изучен" if state["learned"] else "Изучается" if repetitions or t.get("training_decks") else "Ещё не изучен"
else:
    status = {"new": "Ещё не изучен", "learning": "Изучается", "learned": "Изучен"}.get(t["status"], t["status"])
st.markdown(f"**Текущий статус:** {status}")
