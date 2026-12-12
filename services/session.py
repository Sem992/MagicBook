"""Per-browser-session state: the Supabase client, the loaded catalog, flash messages, safe write helper."""
import streamlit as st

from database.connection import load_snapshot
from services import catalog


def db():
    return st.session_state["db"]


def user_id() -> str:
    return st.session_state["uid"]


def data() -> dict:
    """Catalog view of the whole database. Loaded once per change: every write calls refresh(), so nothing stale is cached."""
    if "_cat" not in st.session_state:
        try:
            st.session_state["_cat"] = catalog.build(load_snapshot(db()))
        except Exception as e:
            st.error("Не удалось загрузить данные. Проверьте интернет и повторите попытку.")
            st.caption(_detail(e))
            st.button("Повторить", on_click=refresh)
            st.stop()
    return st.session_state["_cat"]


def refresh():
    st.session_state.pop("_cat", None)
    for k in [k for k in st.session_state if str(k).startswith(("r_", "sig_"))]:
        del st.session_state[k]


def flash(message: str, icon: str = ":material/check:"):
    st.session_state.setdefault("_flash", []).append((message, icon))


def show_flash():
    for message, icon in st.session_state.pop("_flash", []):
        st.toast(message, icon=icon)


def _detail(e: Exception) -> str:
    return str(getattr(e, "message", None) or e)[:300]


def explain(e: Exception) -> str:
    text = _detail(e).lower()
    if "foreign key" in text and "performance" in text:
        return "Нельзя удалить: предмет указан в журнале показов. Уменьшите количество или отметьте его как отсутствующий."
    if "foreign key" in text:
        return "Нельзя удалить: запись используется в других разделах."
    if "duplicate" in text or "unique" in text:
        return "Такая запись уже существует."
    if "jwt" in text or "permission" in text or "row-level" in text:
        return "Сессия устарела. Войдите заново."
    return f"Не удалось выполнить операцию: {_detail(e)}"


def act(fn, *args, ok: str | None = None, **kwargs) -> bool:
    """Runs a write, reloads data on success, reports the outcome. Returns True on success."""
    try:
        fn(db(), *args, **kwargs)
    except Exception as e:
        st.error(explain(e), icon=":material/error:")
        return False
    refresh()
    if ok:
        flash(ok)
    return True
