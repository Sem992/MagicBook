import streamlit as st

from services import auth

NAV = [("home", "Главная", "home"), ("collection", "Коллекция", "style"), ("inventory", "Инвентарь", "inventory_2"),
       ("programs", "Программы", "playlist_play"), ("routines", "Рутины", "layers"),
       ("performances", "Журнал показов", "event_note"), ("ratings", "Рейтинг", "military_tech"), ("season", "Сезон", "stars"), ("training", "Обучение", "school")]
FOOT = [("settings", "Настройки", "settings")]
HIDDEN = [("analytics", "Аналитика", "monitoring")]  # still reachable by URL, no longer in the menu


def pages() -> dict:
    out = {k: st.Page(f"pages/{k}.py", title=t, icon=f":material/{i}:", url_path=k, default=(k == "home"))
           for k, t, i in NAV + FOOT + HIDDEN}
    out["trick_detail"] = st.Page("pages/trick_detail.py", title="Фокус", url_path="trick")
    return out


def render(pgs: dict):
    with st.sidebar:
        st.markdown('<div class="mb-logo"><b>MagicBook</b><span>Personal Magic Archive</span></div>', unsafe_allow_html=True)
        for k, _, _ in NAV:
            st.page_link(pgs[k])
        st.page_link(pgs["settings"])
        st.markdown(f'<div class="mb-side-foot">{st.session_state.get("email", "")}</div>', unsafe_allow_html=True)
        if st.button("Выйти", type="tertiary", icon=":material/logout:", key="logout"):
            auth.sign_out()
            st.rerun()


def open_trick(trick_id: str):
    st.session_state["trick_id"] = trick_id
    st.switch_page("pages/trick_detail.py")
