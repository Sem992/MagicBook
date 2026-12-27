"""Per-browser-session state: the Supabase client, the loaded catalog, flash messages, safe write helper."""
import streamlit as st

from database.connection import load_snapshot
from services import catalog
from services.progress import mastery


def db():
    return st.session_state["db"]


def user_id() -> str:
    return st.session_state["uid"]


def data() -> dict:
    """Catalog view of the whole database. Loaded once per change: every write calls refresh(), so nothing stale is cached."""
    if "_cat" not in st.session_state:
        try:
            db().rpc("ensure_current_season", {}).execute()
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


def progress() -> dict:
    """Shows per trick and season points right now; compare with a later call to announce level-ups."""
    d = data()
    return {"plays": {t["id"]: t["plays"] for t in d["tricks"].values()}, "season": (d["season"] or {}).get("level", 0)}


def announce(before: dict):
    """Quiet toasts (never a modal) for a trick rank or a season level reached since `before`. Call after a write."""
    d, now = data(), progress()
    for tid, plays in now["plays"].items():
        was = mastery(before["plays"].get(tid, 0))["level"]
        cur = d["tricks"][tid]["mastery"]
        if cur["level"] > was:
            flash(f"«{d['tricks'][tid]['name']}»: новое звание — {cur['name']}", ":material/military_tech:")
    if now["season"] > before["season"]:
        flash(f"Сезон: уровень {now['season']}", ":material/stars:")


def flash(message: str, icon: str = ":material/check:"):
    st.session_state.setdefault("_flash", []).append((message, icon))


def show_flash():
    for message, icon in st.session_state.pop("_flash", []):
        st.toast(message, icon=icon)


def _detail(e: Exception) -> str:
    return str(getattr(e, "message", None) or e)[:300]


def explain(e: Exception) -> str:
    text = _detail(e).lower()
    if "combo_trick_in_use" in text:
        return "Этот фокус уже в другой рутине. Разрешите ему несколько рутин в карточке фокуса."
    if "combo_trick_not_allowed" in text:
        return "Фокус не отмечен как подходящий для рутины. Включите это в карточке фокуса."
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
