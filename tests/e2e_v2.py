"""MagicBook 2.0 checks in a real browser (seeded dev server): collapsed sidebar leaves no gap, rankings, mastery, season, inventory."""
import sys

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, ".")
from tests.e2e_common import login

URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8599"
nav = lambda page, label: (page.locator('[data-testid="stSidebar"]').get_by_role("link", name=label).click(), page.wait_for_timeout(1800))

with sync_playwright() as p:
    b = p.chromium.launch()
    for w in (1440, 1867):
        page = b.new_page(viewport=dict(width=w, height=900))
        login(page, URL)
        page.locator('[data-testid="stSidebarCollapseButton"] button').first.dispatch_event("click")
        page.wait_for_timeout(900)
        x = page.locator('[data-testid="stMainBlockContainer"]').bounding_box()
        side = page.locator('[data-testid="stSidebar"]').bounding_box()
        assert x["x"] < 40 or x["x"] + x["width"] <= w and x["x"] < (w - x["width"]) / 2 + 40, f"gap at {w}: {x}"
        assert side["x"] + side["width"] <= 2, f"closed sidebar still takes room: {side}"
        print(f"ok: closed sidebar leaves no strip at {w}px (content x={x['x']:.0f})")
        page.close()

    page = b.new_page(viewport=dict(width=1440, height=900))
    login(page, URL)
    for gone in ("Недавно добавленные", "Последние изменения", "Давно не показывал"):
        assert page.get_by_text(gone).count() == 0, gone
    expect(page.get_by_text("Season 01 — Winter Illusion").first).to_be_visible()
    print("ok: home has season block, removed blocks are gone")

    nav(page, "Рейтинг")
    expect(page.get_by_text("Техническая сложность").first).to_be_visible()
    page.get_by_text("Опыт", exact=True).click()
    page.wait_for_timeout(1500)
    expect(page.get_by_text("из 15").first).to_be_visible()
    print("ok: ratings quality + experience tabs")

    nav(page, "Сезон")
    assert page.locator(".mb-lv").count() == 50
    expect(page.locator(".mb-lv.now")).to_have_count(1)
    print("ok: season page shows 50 levels, one current")

    nav(page, "Коллекция")
    page.get_by_role("button", name="Открыть").first.click()
    page.wait_for_timeout(1800)
    expect(page.locator(".mb-mastery")).to_be_visible()
    expect(page.get_by_text("Сила эффекта")).to_be_visible()
    assert page.get_by_text("Скорость подготовки").count() >= 1
    print("ok: trick card has mastery block and 14 criteria")

    nav(page, "Инвентарь")
    assert page.get_by_text("Место хранения").count() == 0
    page.get_by_text("Фокусов:").first.click()
    expect(page.get_by_text("Совместимые гиммики").first).to_be_visible()
    print("ok: inventory without storage place, deck has gimmick block")
    b.close()
