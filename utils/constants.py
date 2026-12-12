"""Labels and fixed vocabularies. Category lists themselves live in the database (table categories)."""

STATUSES = {"new": "Ещё не изучен", "learning": "Изучается", "learned": "Изучен"}
FORMATS = {"micro": "Микромагия", "closeup": "Close-up", "stage": "Сценическая магия", "mental": "Ментализм"}
FORMAT_HINTS = {
    "micro": "Небольшое расстояние, внимание на руках",
    "closeup": "За столом или непосредственно перед зрителями",
    "stage": "Большая аудитория, сцена, дистанция",
    "mental": "Предсказания, чтение мыслей, психологические эффекты",
}
AUDIENCES = {"one": "Один зритель", "small": "Небольшая компания", "large": "Большая аудитория"}
LEVELS = {"easy": "Лёгкий", "medium": "Средний", "hard": "Сложный"}
CONDITIONS = {"new": "Новый", "good": "Хорошее", "worn": "Изношен", "broken": "Сломан"}
AVAILABILITY = {"in_stock": "В наличии", "lent": "Одолжен", "missing": "Нет в наличии"}
RATING_CRITERIA = {
    "effect": "Сила эффекта",
    "ease": "Простота исполнения",
    "reliability": "Надёжность",
    "improv": "Удобство импровизации",
    "appeal": "Личная привлекательность",
}
PERIODS = {"week": "Неделя", "month": "Месяц", "year": "Год", "all": "Всё время"}
SHOW_TYPES = ["Для друзей", "Уличная программа", "Close-up", "Сцена", "Эксперименты", "Другое"]
SORTS = {"name": "Название", "created_at": "Дата добавления", "plays": "Показы", "difficulty": "Сложность", "rating": "Оценка"}

# Muted hues that tell trick categories apart; anything beyond the three defaults falls back to neutral.
CATEGORY_COLORS = {"Карточные": "#C98B6B", "МКР": "#6FA7A3", "Прочий реквизит": "#9A95C9"}
NEUTRAL_DOT = "#7B8190"

BUCKET = "magicbook"
FOLDERS = {"covers": "Обложки", "props": "Реквизит", "videos": "Видео", "materials": "Материалы"}
MAX_UPLOAD_MB = 50
VIDEO_TYPES = ["mp4", "mov", "webm", "m4v"]
IMAGE_TYPES = ["jpg", "jpeg", "png", "webp"]
