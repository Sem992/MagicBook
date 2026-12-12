import streamlit as st

from components import ui
from database import backup, tricks as dbt
from services import session
from utils import helpers

d = session.data()
ui.page_header("Настройки")
cats_tab, backup_tab, account_tab = st.tabs(["Категории", "Резервная копия", "Аккаунт"])

with cats_tab:
    for kind, title in (("trick", "Категории фокусов"), ("prop", "Категории реквизита")):
        st.markdown(f'<div class="mb-section">{title}</div>', unsafe_allow_html=True)
        used = {c: 0 for c in d["categories"]}
        for t in d["tricks"].values():
            used[t["category_id"]] += 1
        for p in d["props"].values():
            used[p["category_id"]] += 1
        for c in sorted((c for c in d["categories"].values() if c["kind"] == kind), key=lambda c: c["sort"]):
            a, b = st.columns([5, 1], vertical_alignment="center")
            a.markdown(f'{ui.esc(c["name"])} <span class="m" style="color:var(--text3);font-size:12px">· используется: {used[c["id"]]}</span>',
                       unsafe_allow_html=True)
            if b.button("", key=f"dc_{c['id']}", icon=":material/delete:", disabled=used[c["id"]] > 0,
                        help="Удалить можно только категорию без фокусов и предметов"):
                if session.act(dbt.delete_category, c["id"], ok="Категория удалена"):
                    st.rerun()
        with st.form(f"addcat_{kind}", clear_on_submit=True):
            a, b = st.columns([4, 1], vertical_alignment="bottom")
            name = a.text_input("Новая категория", key=f"nc_{kind}")
            if b.form_submit_button("Добавить") and name.strip():
                if session.act(dbt.add_category, kind, name.strip(), ok="Категория добавлена"):
                    st.rerun()
        st.markdown("<hr>", unsafe_allow_html=True)

with backup_tab:
    st.write("Копия содержит все фокусы, реквизит, показы, оценки, программы и ссылки на файлы. Сами файлы остаются в облачном хранилище.")
    if st.button("Подготовить копию", icon=":material/archive:"):
        try:
            st.session_state["_backup"] = backup.export_json(session.db())
        except Exception as e:
            st.error(session.explain(e))
    if "_backup" in st.session_state:
        st.download_button("Скачать резервную копию", st.session_state["_backup"],
                           file_name=f"magicbook-{helpers.datetime.now().strftime('%Y-%m-%d')}.json", mime="application/json",
                           type="primary", icon=":material/download:")
    st.markdown("<hr>", unsafe_allow_html=True)
    st.markdown('<div class="mb-section">Восстановление</div>', unsafe_allow_html=True)
    st.caption("Записи из копии добавляются и обновляются, остальные данные не удаляются.")
    up = st.file_uploader("Файл копии (.json)", type=["json"], key="restore_file")
    ok = st.checkbox("Понимаю, что данные в базе будут обновлены из файла", key="restore_ok")
    if st.button("Восстановить", disabled=not (up and ok), icon=":material/restore:"):
        try:
            backup.restore_json(session.db(), up.getvalue().decode("utf-8"))
        except ValueError as e:
            st.error(str(e))
        except Exception as e:
            st.error(session.explain(e))
        else:
            session.refresh()
            session.flash("Данные восстановлены")
            st.rerun()

with account_tab:
    st.write(f'Вы вошли как **{ui.esc(st.session_state.get("email", ""))}**.')
    st.caption("Доступ к данным защищён на уровне базы: другие аккаунты ничего не увидят, даже если зарегистрируются.")
