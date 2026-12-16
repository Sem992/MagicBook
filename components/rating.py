import streamlit as st

from database import ratings as dbr
from services import session
from utils.constants import ALL_CRITERIA, DIFFICULTY_KEY, RATING_CRITERIA, RATING_GROUPS
from utils.helpers import fmt_rating


def editor(t: dict):
    """14 criteria in three groups; any change is saved at once and the overall score is recomputed from the database.
    Technical difficulty is a 1..5 number (5 = very hard), the other 13 are stars; difficulty never enters the mean."""
    new, changed = {}, False
    for group, crits in RATING_GROUPS.items():
        st.markdown(f'<div class="mb-section" style="margin:16px 0 4px">{group}</div>', unsafe_allow_html=True)
        for k, (label, hint) in crits.items():
            key = f"r_{t['id']}_{k}"
            if key not in st.session_state:  # stars keep a 0-based index, difficulty keeps the number itself
                v = t["ratings"][k]
                st.session_state[key] = v if k == DIFFICULTY_KEY or v is None else v - 1
            c1, c2 = st.columns([5, 4], vertical_alignment="center")
            c1.markdown(f'<div style="font-size:14px;line-height:20px">{label}</div>'
                        f'<div class="mb-sub" style="font-size:12px;line-height:16px;min-height:0;color:var(--text3)">{hint}</div>',
                        unsafe_allow_html=True)
            with c2:
                if k == DIFFICULTY_KEY:
                    val = st.segmented_control(label, [1, 2, 3, 4, 5], key=key, label_visibility="collapsed")
                else:
                    idx = st.feedback("stars", key=key)
                    val = None if idx is None else idx + 1
            new[k] = val
            changed |= val != t["ratings"][k]
    if changed and session.act(dbr.save_rating, t["id"], new):
        st.rerun()
    if t["rating"] is None:
        st.markdown('<div class="mb-sub" style="margin:16px 0 8px">Общая оценка появится после первой отметки</div>', unsafe_allow_html=True)
        return
    left = len(RATING_CRITERIA) - t["rating_filled"]
    note = f'Предварительная: не заполнено критериев — {left} из {len(RATING_CRITERIA)}' if left else "Все критерии качества заполнены"
    st.markdown(f'<div style="margin:16px 0 8px"><div class="mb-score" style="font-size:32px">{fmt_rating(t["rating"])} '
                f'<span style="font-size:14px;color:var(--text3)">/ 5</span></div>'
                f'<div class="mb-sub">Заполнено {t["rating_total"]} из {len(ALL_CRITERIA)} · {note}</div></div>', unsafe_allow_html=True)
