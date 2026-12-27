import os

import streamlit as st

from database.connection import make_client


def _secret(name: str):
    try:
        return st.secrets[name]
    except Exception:
        return os.environ.get(name)


def configured() -> bool:
    return bool(_secret("SUPABASE_URL") and _secret("SUPABASE_ANON_KEY"))


def ensure_client():
    if "db" not in st.session_state:
        url = _secret("SUPABASE_URL")
        key = _secret("SUPABASE_ANON_KEY")
        st.session_state["db"] = make_client(url, key)


def signed_in() -> bool:
    return "uid" in st.session_state


def setup_done() -> bool:
    try:
        return bool(st.session_state["db"].rpc("has_owner", {}).execute().data)
    except Exception:
        return True  # unknown -> do not offer registration


def _error_text(exc: Exception) -> str:
    message = getattr(exc, "message", None) or str(exc) or exc.__class__.__name__
    # Keep the diagnostic useful without exposing request headers or credentials.
    return f"{exc.__class__.__name__}: {message}"[:500]


def _finish(res) -> str | None:
    """Claims the app for the first account; a later account is signed out again. Returns an error text or None."""
    db = st.session_state["db"]
    if res.session is None:
        return "Проверьте почту: нужно подтвердить адрес, затем войдите."
    try:
        claimed = db.rpc("claim_owner", {}).execute().data
    except Exception as exc:
        try:
            db.auth.sign_out()
        except Exception:
            pass
        return f"Вход выполнен, но не удалось проверить владельца MagicBook: {_error_text(exc)}"
    if not claimed:
        db.auth.sign_out()
        return "Этот MagicBook уже принадлежит другому аккаунту. Войдите под аккаунтом владельца."
    st.session_state["uid"] = res.user.id
    st.session_state["email"] = res.user.email if hasattr(res.user, "email") else ""
    return None


def sign_in(email: str, password: str) -> str | None:
    try:
        res = st.session_state["db"].auth.sign_in_with_password({
            "email": email.strip().lower(),
            "password": password,
        })
    except Exception as exc:
        return f"Не удалось войти в Supabase Auth: {_error_text(exc)}"
    try:
        return _finish(res)
    except Exception as exc:
        return f"Ошибка после авторизации: {_error_text(exc)}"


def register(email: str, password: str) -> str | None:
    if len(password) < 8:
        return "Пароль должен быть не короче 8 символов."
    try:
        res = st.session_state["db"].auth.sign_up({"email": email.strip().lower(), "password": password})
    except Exception as exc:
        return f"Не удалось создать аккаунт: {_error_text(exc)}"
    try:
        return _finish(res)
    except Exception as exc:
        return f"Ошибка после регистрации: {_error_text(exc)}"


def sign_out():
    try:
        st.session_state["db"].auth.sign_out()
    finally:
        st.session_state.clear()
