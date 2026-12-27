"""Private Supabase Storage: <user id>/<folder>/<uuid>.<ext>, shown through short-lived signed links."""
import time

import streamlit as st

from utils.constants import BUCKET, FOLDERS, MAX_UPLOAD_MB
from utils.helpers import new_id

TTL = 3600


def upload(db, uid: str, folder: str, file) -> str:
    """Stores an uploaded file, returns its storage path. Raises ValueError with a user-facing message."""
    assert folder in FOLDERS
    if file.size > MAX_UPLOAD_MB * 1024 * 1024:
        raise ValueError(f"Файл больше {MAX_UPLOAD_MB} МБ")
    ext = file.name.rsplit(".", 1)[-1].lower() if "." in file.name else "bin"
    path = f"{uid}/{folder}/{new_id()}.{ext}"
    try:
        db.storage.from_(BUCKET).upload(path, file.getvalue(), {"content-type": file.type or "application/octet-stream"})
    except Exception as e:
        raise ValueError(f"Не удалось загрузить файл: {getattr(e, 'message', e)}") from e
    return path


def url(db, path: str | None) -> str | None:
    """Signed link, reused for 50 minutes so reruns do not hit the API every time."""
    if not path:
        return None
    cache = st.session_state.setdefault("_urls", {})
    hit = cache.get(path)
    if hit and hit[1] > time.time():
        return hit[0]
    try:
        res = db.storage.from_(BUCKET).create_signed_url(path, TTL)
        if isinstance(res, dict):
            link = res.get("signedURL") or res.get("signedUrl")
        else:
            link = getattr(res, "signed_url", None) or getattr(res, "signedURL", None)
        if not link:
            raise ValueError("Storage не вернул signed URL")
    except Exception as e:
        st.session_state.setdefault("_storage_errors", {})[path] = str(getattr(e, "message", None) or e)[:240]
        return None
    cache[path] = (link, time.time() + TTL - 600)
    return link


def remove(db, path: str | None):
    if path:
        try:
            db.storage.from_(BUCKET).remove([path])
        except Exception:
            pass  # an orphaned file is harmless; the database row is what matters
