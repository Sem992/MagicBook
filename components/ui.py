"""Small HTML building blocks. Every user-supplied string goes through esc()."""
from html import escape as esc  # noqa: F401  (re-exported)
from pathlib import Path

import streamlit as st

from utils.constants import CATEGORY_COLORS, NEUTRAL_DOT, STATUSES
from utils.helpers import fmt_rating, plural

STAR = '<svg class="mb-star {c}" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.5l2.6 5.6 6.1.7-4.5 4.2 1.2 6-5.4-3-5.4 3 1.2-6L3.3 9.8l6.1-.7z"/></svg>'


def load_css():
    st.markdown(f"<style>{Path('styles/theme.css').read_text()}</style>", unsafe_allow_html=True)


def page_header(title: str, subtitle: str = ""):
    sub = f"<p>{esc(subtitle)}</p>" if subtitle else ""
    st.markdown(f'<div class="mb-head"><h1>{esc(title)}</h1>{sub}</div>', unsafe_allow_html=True)


def empty_state(title: str, text: str):
    st.markdown(f'<div class="mb-empty"><b>{esc(title)}</b><span>{esc(text)}</span></div>', unsafe_allow_html=True)


def img(name: str) -> str:
    """CSS url() of a bundled photo, served by Streamlit static serving (see .streamlit/config.toml)."""
    return f"url(/app/static/img/{name})"


def photo_empty(image: str, title: str, text: str):
    st.markdown(f'<div class="mb-photo-empty" style="--img:{img(image)}"><div class="ph"></div>'
                f'<div><b>{esc(title)}</b><span>{esc(text)}</span></div></div>', unsafe_allow_html=True)


def bar(fraction: float) -> str:
    return f'<div class="mb-bar"><i style="width:{max(0, min(1, fraction)) * 100:.0f}%"></i></div>'


def stat_tiles(items: list):
    """items: (label, value, note)"""
    html = "".join(f'<div class="mb-stat"><div class="k">{esc(k)}</div><div class="v">{esc(str(v))}</div>'
                   f'<div class="s">{esc(s)}</div></div>' for k, v, s in items)
    st.markdown(f'<div class="mb-stats">{html}</div>', unsafe_allow_html=True)


def category_color(name: str) -> str:
    return CATEGORY_COLORS.get(name, NEUTRAL_DOT)


def category_label(name: str) -> str:
    return f'<span class="mb-cat"><span class="mb-dot" style="background:{category_color(name)}"></span>{esc(name)}</span>'


def pips(difficulty) -> str:
    if not difficulty:
        return '<span style="color:var(--text3)">—</span>'
    dots = "".join(f'<i class="{"on" if i < difficulty else ""}"></i>' for i in range(5))
    return f'<span class="mb-pips" title="Сложность {difficulty} из 5">{dots}</span>'


def status_chip(status: str) -> str:
    return f'<span class="mb-chip {status}">{esc(STATUSES[status])}</span>'


def star(on: bool) -> str:
    return STAR.format(c="on" if on else "off")


def score(value) -> str:
    return fmt_rating(value)


def season_hero(s: dict, image: str, slim: bool = False) -> str:
    """Season block: name, level, points, progress to the next level. Shared by home and the season page."""
    nxt = (f'до уровня {s["level"] + 1} — {plural(s["to_go"], "очко", "очка", "очков")}' if s["next_at"]
           else "максимальный уровень")
    return (f'<div class="mb-hero{" slim" if slim else ""}" style="--img:{img(image)}">'
            f'<div class="eyebrow">Season {s["number"]:02d} — {esc(s["name_en"])}</div><h2>{esc(s["name_ru"])}</h2>'
            f'<div class="lvl"><b>{s["level"]}</b><span>уровень из 50 · {plural(s["points"], "очко", "очка", "очков")}</span></div>'
            f'{bar(s["fraction"])}<div class="note">{nxt}</div></div>')
