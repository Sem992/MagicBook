"""Filters / search / table view on the SEEDED dev server (:8599, see run_dev.sh)."""
import re
import sys

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, ".")
from tests.e2e_common import login

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8599"
def opt(page, text):
    page.locator('[data-testid="stExpander"] [data-testid="stButtonGroup"] button').filter(has_text=re.compile(f"^{text}$")).first.click()


with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport=dict(width=1440, height=1000))
    login(page, URL)
    page.locator('[data-testid="stSidebar"]').get_by_role("link", name="Коллекция").click()
    page.wait_for_timeout(1500)
    found = page.get_by_text("Найдено")
    expect(found).to_contain_text("Найдено 5 из 5")

    page.get_by_text("Фильтры", exact=True).click()
    opt(page, "МКР")
    page.wait_for_timeout(1200)
    expect(found).to_contain_text("Найдено 3 из 5")
    opt(page, "Без подготовки")      # МКР and no prep: 2 of the 3
    page.wait_for_timeout(1200)
    expect(found).to_contain_text("Найдено 2 из 5")
    opt(page, "Лёгкий")               # + easy (difficulty <= 2)
    page.wait_for_timeout(1200)
    expect(found).to_contain_text("Найдено 2 из 5")
    opt(page, "Изучен")   # + learned -> only the coin trick
    page.wait_for_timeout(1200)
    expect(found).to_contain_text("Найдено 1 из 5")
    expect(page.get_by_text("Исчезновение монеты").first).to_be_visible()
    print("ok: five filters combine (1 of 5)")

    page.get_by_role("button", name="Сбросить фильтры").click()
    page.wait_for_timeout(1500)
    expect(found).to_contain_text("Найдено 5 из 5")
    print("ok: reset")

    page.get_by_placeholder("Название, описание, реквизит").fill("моргана")   # found through the prop name
    page.keyboard.press("Enter")
    page.wait_for_timeout(1500)
    expect(found).to_contain_text("Найдено 1 из 5")
    print("ok: search by prop name")
    page.get_by_placeholder("Название, описание, реквизит").fill("")
    page.keyboard.press("Enter")
    page.wait_for_timeout(1000)
    page.locator('[data-testid="stButtonGroup"] button').filter(has_text="Таблица").first.click()
    page.wait_for_timeout(1500)
    expect(page.locator('[data-testid="stDataFrame"]')).to_be_visible()
    print("ok: table view")
    b.close()
