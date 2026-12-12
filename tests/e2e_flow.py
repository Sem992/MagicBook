"""The owner's main scenario through the real UI on an EMPTY dev server (MAGICBOOK_SEED= ./run_dev.sh):
prop -> trick with that prop -> rating -> show -> statistics -> routine. Usage: python tests/e2e_flow.py [url]"""
import sys

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, ".")
from tests.e2e_common import login

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8600"


def nav(page, label):
    page.locator('[data-testid="stSidebar"]').get_by_role("link", name=label).click()
    page.wait_for_timeout(1200)


def settle(page):
    page.wait_for_timeout(1500)


def pick(page, label, option):
    page.get_by_label(label, exact=False).first.click()
    page.get_by_role("option", name=option).first.click()


with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport=dict(width=1440, height=1000))
    login(page, URL)
    expect(page.get_by_text("Репертуар пока пуст")).to_be_visible()

    nav(page, "Инвентарь")
    expect(page.get_by_text("Инвентарь пуст")).to_be_visible()
    page.get_by_role("button", name="Добавить предмет").click()
    page.get_by_label("Название *").fill("Bicycle Rider Back")
    page.get_by_role("button", name="Сохранить").click()
    settle(page)
    expect(page.get_by_text("Bicycle Rider Back").first).to_be_visible()
    print("ok: prop created")

    nav(page, "Коллекция")
    expect(page.get_by_text("Коллекция пуста")).to_be_visible()
    page.get_by_role("button", name="Добавить фокус").click()
    page.get_by_role("button", name="Сохранить").click()          # empty name must be refused
    expect(page.get_by_text("Укажите название")).to_be_visible()
    page.get_by_label("Название *").fill("Амбициозная карта")
    page.get_by_label("Основной реквизит").click()
    page.get_by_role("option", name="Bicycle Rider Back").click()
    page.keyboard.press("Escape")
    page.get_by_test_id("stDialog").locator('[data-testid="stButtonGroup"] button').filter(has_text="3").first.click()
    page.get_by_role("button", name="Сохранить").click()
    settle(page)
    expect(page.get_by_text("Амбициозная карта").first).to_be_visible()
    print("ok: trick created with prop")

    page.get_by_role("button", name="Открыть", exact=True).first.click()
    settle(page)
    expect(page.get_by_text("Bicycle Rider Back").first).to_be_visible()
    groups = page.locator('[data-testid="stFeedback"]')
    for i, value in enumerate([5, 4, 5, 3, 5]):                      # the five criteria, in order
        groups.nth(i).locator("button").nth(value - 1).click()
        page.wait_for_timeout(1300)
    expect(page.locator(".mb-score").first).to_contain_text("4,4")
    print("ok: rating 4,4 from five criteria")

    page.get_by_role("button", name="Записать показ").click()
    page.get_by_label("Где показал").fill("Кафе")
    page.get_by_role("button", name="Сохранить показ").click()
    settle(page)
    tile = lambda label: page.locator(".mb-stat", has_text=label).first.locator(".v")
    expect(tile("Показов")).to_have_text("1")
    print("ok: show recorded, counter = 1")

    nav(page, "Аналитика")
    page.wait_for_timeout(1500)
    expect(page.locator("svg.main-svg").first).to_be_visible()
    expect(page.get_by_text("Карты").first).to_be_visible()
    expect(tile("Показов · всё время")).to_have_text("1")
    print("ok: analytics shows prop category 'Карты' and 1 show")

    nav(page, "Программы")
    page.get_by_role("button", name="Новая программа").click()
    page.get_by_label("Название *").fill("Магия для друзей")
    page.get_by_role("button", name="Сохранить").click()
    settle(page)
    page.get_by_label("Добавить фокус").click()
    page.get_by_role("option", name="Амбициозная карта").click()
    page.get_by_role("button", name="Добавить", exact=True).click()
    settle(page)
    expect(tile("Фокусов")).to_have_text("1")
    expect(tile("Предметов реквизита")).to_have_text("1")
    expect(page.locator(".mb-warn", has_text="ещё не изучен")).to_be_visible()          # warning, but adding was allowed
    print("ok: routine with 1 trick, 1 prop, warning shown")

    nav(page, "Журнал показов")
    page.locator('[class*="st-key-pd_"] button').first.click()
    page.get_by_role("dialog").get_by_role("button", name="Удалить").click()
    settle(page)
    expect(page.get_by_text("Показов пока нет")).to_be_visible()
    nav(page, "Коллекция")
    expect(page.get_by_text("0 показов")).to_be_visible()
    print("ok: show deleted, counter back to 0")
    page.screenshot(path="shots/flow_end.png")
    b.close()
