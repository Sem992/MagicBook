"""Opens every page in a real browser against the dev server and fails on any Streamlit exception. Usage: python tests/e2e_smoke.py [url]"""
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, ".")
from tests.e2e_common import login

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8599"
PAGES = {"home": "Главная", "collection": "Коллекция", "inventory": "Инвентарь", "programs": "Программы",
         "routines": "Рутины", "performances": "Журнал показов", "ratings": "Рейтинг", "season": "Сезон", "training": "Обучение", "settings": "Настройки"}
problems = []

def check(page, label):
    page.wait_for_timeout(1800)
    errs = page.locator('[data-testid="stException"], [data-testid="stAlert"]:has-text("Traceback")').all_inner_texts()
    if errs:
        problems.append((label, errs[0][:300]))
    overflow = page.evaluate("Math.max(document.body.scrollWidth, document.documentElement.scrollWidth) - document.documentElement.clientWidth")
    if overflow > 2:
        problems.append((label, f"horizontal overflow: {overflow}px"))

with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp in (("desktop", dict(width=1440, height=900)), ("mobile", dict(width=390, height=844))):
        ctx = b.new_context(viewport=vp, device_scale_factor=1)
        page = ctx.new_page()
        login(page, URL)
        check(page, f"{name}/home")
        page.screenshot(path=f"shots/{name}_home.png", full_page=True)
        for pg, label in list(PAGES.items())[1:]:
            if name == "mobile":  # the sidebar is collapsed on phones
                if page.locator('[data-testid="stExpandSidebarButton"]').count():
                    page.locator('[data-testid="stExpandSidebarButton"]').click()
                    page.wait_for_timeout(500)
            page.locator('[data-testid="stSidebar"]').get_by_role("link", name=label).click()
            if name == "mobile" and page.locator('[data-testid="stSidebarCollapseButton"] button').count():
                page.locator('[data-testid="stSidebarCollapseButton"] button').first.click()
            check(page, f"{name}/{pg}")
            page.screenshot(path=f"shots/{name}_{pg}.png", full_page=True)
        ctx.close()
    b.close()
print("PROBLEMS:", problems or "none")
