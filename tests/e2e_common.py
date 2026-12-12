EMAIL, PASSWORD = "owner@example.com", "correct-horse-1"


def login(page, url):
    """Registers the owner on a fresh dev server, otherwise signs in."""
    page.goto(url)
    page.wait_for_selector('input[aria-label="Почта"]')
    page.wait_for_timeout(800)
    if page.get_by_role("tab", name="Создать аккаунт").count():
        page.get_by_role("tab", name="Создать аккаунт").click()
        page.locator('input[aria-label="Почта"]').last.fill(EMAIL)
        page.locator('input[aria-label^="Пароль"]').last.fill(PASSWORD)
        page.get_by_role("button", name="Создать аккаунт").last.click()
    else:
        page.locator('input[aria-label="Почта"]').fill(EMAIL)
        page.locator('input[aria-label="Пароль"]').fill(PASSWORD)
        page.get_by_role("button", name="Войти").click()
    page.wait_for_selector('[data-testid="stSidebar"]', state="attached", timeout=15000)
    page.wait_for_timeout(2000)
