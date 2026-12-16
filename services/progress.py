"""Mastery of a trick and season levels. Pure functions: everything is derived from counts, nothing is stored."""
from utils.constants import MASTERY, SEASON_LEVELS


def mastery(plays: int) -> dict:
    """level 0 = not shown yet. `next_*` is None at the top level. `fraction` is progress inside the current band."""
    level = sum(plays >= need for _, need in MASTERY)
    cur_need = MASTERY[level - 1][1] if level else 0
    nxt = MASTERY[level] if level < len(MASTERY) else None
    return dict(level=level, name=MASTERY[level - 1][0] if level else "Не показан", plays=plays,
                next_name=nxt[0] if nxt else None, next_at=nxt[1] if nxt else None,
                to_go=nxt[1] - plays if nxt else 0,
                fraction=(plays - cur_need) / (nxt[1] - cur_need) if nxt else 1.0)


def season_progress(points: int) -> dict:
    """level 0..50. `next_at` is the cumulative total needed for the next level (None at 50)."""
    level = sum(points >= need for need in SEASON_LEVELS)
    cur_need = SEASON_LEVELS[level - 1] if level else 0
    nxt = SEASON_LEVELS[level] if level < len(SEASON_LEVELS) else None
    return dict(level=level, points=points, next_at=nxt, to_go=nxt - points if nxt else 0,
                fraction=(points - cur_need) / (nxt - cur_need) if nxt else 1.0)

