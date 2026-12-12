import streamlit as st

st.set_page_config(page_title="MagicBook", page_icon=":material/auto_stories:", layout="wide",
                   initial_sidebar_state="auto")

from components import sidebar, ui  # noqa: E402
from services import auth, session  # noqa: E402
from utils import helpers  # noqa: E402

ui.load_css()
helpers.set_tz(getattr(st.context, "timezone", None))


def login_screen():
    _, col, _ = st.columns([1, 1.3, 1])
    with col:
        st.markdown('<div class="mb-logo" style="padding:48px 0 16px"><b style="font-size:32px">MagicBook</b>'
                    '<span>Personal Magic Archive</span></div>', unsafe_allow_html=True)
        first_run = not auth.setup_done()
        tabs = st.tabs(["Вход", "Создать аккаунт"]) if first_run else [st.container()]
        with tabs[0]:
            with st.form("login"):
                email = st.text_input("Почта", autocomplete="email")
                pw = st.text_input("Пароль", type="password", autocomplete="current-password")
                if st.form_submit_button("Войти", type="primary", use_container_width=True):
                    err = auth.sign_in(email, pw)
                    st.rerun() if err is None else st.error(err)
        if first_run:
            with tabs[1]:
                st.caption("Первый аккаунт становится владельцем MagicBook. Другие аккаунты данные не увидят.")
                with st.form("register"):
                    email = st.text_input("Почта", key="reg_email")
                    pw = st.text_input("Пароль (от 8 символов)", type="password", key="reg_pw", autocomplete="new-password")
                    if st.form_submit_button("Создать аккаунт", type="primary", use_container_width=True):
                        err = auth.register(email, pw)
                        st.rerun() if err is None else st.error(err)


if not auth.configured():
    st.error("Не заданы SUPABASE_URL и SUPABASE_ANON_KEY. Добавьте их в Settings → Secrets (см. README).")
    st.stop()
auth.ensure_client()
if not auth.signed_in():
    # Registering a single page also switches off Streamlit's automatic pages/ menu and direct page URLs.
    st.navigation([st.Page(login_screen, title="Вход", url_path="login")], position="hidden").run()
    st.stop()

session.show_flash()
pgs = sidebar.pages()
pg = st.navigation(list(pgs.values()), position="hidden")
sidebar.render(pgs)
pg.run()
