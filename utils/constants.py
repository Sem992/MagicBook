"""Labels and fixed vocabularies. Category lists themselves live in the database (table categories)."""

STATUSES = {"new": "Ещё не изучен", "learning": "Изучается", "learned": "Изучен"}
FORMATS = {"micro": "Микромагия", "closeup": "Close-up", "stage": "Сценическая магия", "mental": "Ментализм",
           "table": "На столе"}
FORMAT_HINTS = {
    "micro": "Небольшое расстояние, внимание на руках",
    "closeup": "За столом или непосредственно перед зрителями",
    "stage": "Большая аудитория, сцена, дистанция",
    "mental": "Предсказания, чтение мыслей, психологические эффекты",
    "table": "Всё происходит на столе, без работы в руках",
}
PREP_LEVELS = {"quick": "Быстрая подготовка", "long": "Долгая и большая подготовка"}
AUDIENCES = {"one": "Один зритель", "small": "Небольшая компания", "large": "Большая аудитория"}
LEVELS = {"easy": "Лёгкий", "medium": "Средний", "hard": "Сложный"}
CONDITIONS = {"new": "Новый", "good": "Хорошее", "worn": "Изношен", "broken": "Сломан"}
AVAILABILITY = {"in_stock": "В наличии", "lent": "Одолжен", "missing": "Нет в наличии"}
# 14 criteria, each 1..5. `difficulty` is the exception: 5 means "very hard" and it never enters the quality mean.
# Column names are the trick_ratings columns (the old `ease` column is kept in the database but no longer used).
RATING_GROUPS = {
    "Впечатление на зрителя": {
        "effect": ("Сила эффекта", "насколько сильно фокус впечатляет"),
        "surprise": ("Неожиданность", "насколько неожиданным оказывается результат"),
        "beauty": ("Визуальная красота", "насколько красиво выглядит исполнение"),
        "impossible": ("Невозможность происходящего", "насколько невозможным кажется эффект"),
        "memorable": ("Запоминаемость", "насколько долго зритель помнит фокус"),
        "wow": ("Вау-эффект", "насколько яркая реакция возможна"),
        "interactive": ("Интерактивность", "насколько активно участвует зритель"),
    },
    "Исполнение": {
        "tech_difficulty": ("Техническая сложность", "1 — очень простой, 5 — очень сложный; в общую оценку не входит"),
        "reliability": ("Надёжность", "насколько редко возникают проблемы"),
        "prep_speed": ("Скорость подготовки", "1 — долго и сложно готовить, 5 — быстро и просто"),
        "improv": ("Удобство импровизации", "можно ли исполнить без долгой подготовки"),
    },
    "Практическая ценность": {
        "versatility": ("Универсальность", "подходит ли для разных ситуаций"),
        "compact": ("Компактность", "насколько удобно носить нужный реквизит"),
        "appeal": ("Личная привлекательность", "насколько самому хочется показывать этот фокус"),
    },
}
RATING_LABELS = {k: v[0] for g in RATING_GROUPS.values() for k, v in g.items()}
DIFFICULTY_KEY = "tech_difficulty"
RATING_CRITERIA = {k: l for k, l in RATING_LABELS.items() if k != DIFFICULTY_KEY}  # the 13 that make the quality mean
ALL_CRITERIA = list(RATING_LABELS)
PERIODS = {"week": "Неделя", "month": "Месяц", "year": "Год", "all": "Всё время"}
SHOW_TYPES = ["Для друзей", "Уличная программа", "Close-up", "Сцена", "Эксперименты", "Другое"]
DECK_CATEGORY = "Карты"  # inventory category that holds decks (gimmicks may sit there too: the link is explicit)
SORTS = {"name": "Название", "created_at": "Дата добавления", "plays": "Показы", "difficulty": "Сложность", "rating": "Оценка"}

# Muted hues that tell trick categories apart; anything beyond the three defaults falls back to neutral.
CATEGORY_COLORS = {"Карточные": "#C98B6B", "МКР": "#6FA7A3", "Прочий реквизит": "#9A95C9"}
NEUTRAL_DOT = "#7B8190"

BUCKET = "magicbook"
FOLDERS = {"covers": "Обложки", "props": "Реквизит", "videos": "Видео", "materials": "Материалы"}
MAX_UPLOAD_MB = 50
VIDEO_TYPES = ["mp4", "mov", "webm", "m4v"]
IMAGE_TYPES = ["jpg", "jpeg", "png", "webp"]

# Mastery of one trick: (title, shows needed). Level 0 = not shown yet.
MASTERY = [("Первое чудо", 1), ("Ученик", 3), ("Практик", 5), ("Исполнитель", 7), ("Специалист", 10), ("Искусник", 15),
           ("Умелец", 20), ("Повелитель внимания", 25), ("Виртуоз", 30), ("Маэстро", 35), ("Магический артист", 40),
           ("Повелитель невозможного", 45), ("Легенда иллюзии", 50), ("Легендарный исполнитель", 60),
           ("Абсолютный мастер", 75)]

# Season levels: total season points needed to reach level 1..50 (cumulative, not per level).
SEASON_LEVELS = [3, 5, 7, 10, 15, 20, 25, 30, 40, 50] + list(range(60, 451, 10))
SEASON_POINTS = {"learned": 1, "performance": 3, "show": 5}
SEASON_EVENT_LABELS = {"learned": "Выучил фокус", "performance": "Показал фокус", "show": "Выступил с полной программой"}
