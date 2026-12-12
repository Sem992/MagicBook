import re

_URL = re.compile(r"^https?://\S+$", re.I)


def validate_url(url) -> bool:
    return bool(_URL.match(url or ""))


def validate_trick(d: dict) -> dict:
    """Returns {field: message}; empty dict means valid. Mirrors the CHECK constraints in the database."""
    errors = {}
    if not (d.get("name") or "").strip():
        errors["name"] = "Укажите название"
    if not d.get("category_id"):
        errors["category_id"] = "Выберите категорию"
    if d.get("tutorial_url") and not validate_url(d["tutorial_url"]):
        errors["tutorial_url"] = "Ссылка должна начинаться с http:// или https://"
    return errors


def validate_prop(d: dict) -> dict:
    errors = {}
    if not (d.get("name") or "").strip():
        errors["name"] = "Укажите название"
    if not d.get("category_id"):
        errors["category_id"] = "Выберите категорию"
    if d.get("shop_url") and not validate_url(d["shop_url"]):
        errors["shop_url"] = "Ссылка должна начинаться с http:// или https://"
    return errors
