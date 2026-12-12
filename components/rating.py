import streamlit as st

from database import ratings as dbr
from services import session
from utils.constants import RATING_CRITERIA
from utils.helpers import fmt_rating


def editor(t: dict):
    """Five star inputs; any change is saved at once and the overall score is recomputed from the database rows."""
    new, changed = {}, False
    for k, label in RATING_CRITERIA.items():
        key = f"r_{t['id']}_{k}"
        if key not in st.session_state:
            st.session_state[key] = None if t["ratings"][k] is None else t["ratings"][k] - 1
        c1, c2 = st.columns([5, 4], vertical_alignment="center")
        c1.markdown(f'<span style="font-size:14px">{label}</span>', unsafe_allow_html=True)
        with c2:
            idx = st.feedback("stars", key=key)
        new[k] = None if idx is None else idx + 1
        changed |= new[k] != t["ratings"][k]
    if changed and session.act(dbr.save_rating, t["id"], new):
        st.rerun()
    filled = t["rating_filled"]
    if t["rating"] is None:
        st.markdown('<div class="mb-sub" style="margin:16px 0 8px">Общая оценка появится после первой звезды</div>', unsafe_allow_html=True)
        return
    st.markdown(f'<div style="margin:16px 0 8px"><div class="mb-score" style="font-size:32px">{fmt_rating(t["rating"])} '
                f'<span style="font-size:14px;color:var(--text3)">/ 5</span></div>'
                f'<div class="mb-sub">Заполнено критериев: {filled} из 5</div></div>', unsafe_allow_html=True)
