from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)  # headless=False so you can see login
    context = browser.new_context()
    page = context.new_page()
    page.goto("https://www.linkedin.com/login")

    # wait for you to log in manually
    print(">>> Log in to LinkedIn manually, then press Enter here...")
    input()

    # after you log in successfully, save session cookies
    context.storage_state(path="linkedin_state.json")
    print("✅ Login state saved to linkedin_state.json")

    browser.close()
