from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import json
import re

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context(storage_state="linkedin_state.json")  # saved session
    page = context.new_page()
    page.goto("https://www.linkedin.com/in/aditya-mahajan-a0364126b/recent-activity/all/")


    if "login" in page.url:
        raise Exception("Session expired — run manual login script")
    for _ in range(5):
        page.mouse.wheel(0, 4000)
        page.wait_for_timeout(2000)

    soup = BeautifulSoup(page.content(), "html.parser")


    posts_js = page.evaluate("""
        () => {
            return Array.from(document.querySelectorAll('div.feed-shared-update-v2'))
                        .map(el => el.innerText);
        }
        """)

    print(posts_js)

    posts_json = [{"text": text} for text in list(posts_js)]

    posts = []
    for raw in list(posts_js):
        # --- extract likes ---
        likes = 0
        likes_match = re.search(r'and (\d+) others', raw)
        if likes_match:
            likes = int(likes_match.group(1)) + 1  # +1 for the first person
        else:
            # fallback: look for number before "Like"
            likes_match2 = re.search(r'(\d+)\s+Like', raw)
            if likes_match2:
                likes = int(likes_match2.group(1))

        # --- extract impressions ---
        impressions_match = re.search(r'(\d[\d,]*)\s+impressions', raw)
        impressions = int(impressions_match.group(1).replace(',', '')) if impressions_match else 0

        # --- extract post text ---
        # Remove the header/profile part until the first empty line followed by the post content
        text = re.sub(r'^(.*?\d+\s+days?\s+ago\s*•\s*Visible to anyone.*?\n)+', '', raw, flags=re.DOTALL)

        # Optional: remove footer lines (likes/comments/etc.)
        lines = text.splitlines()
        text_lines = []
        for line in lines:
            line = line.strip()
            if re.search(r'(Like|Comment|Repost|Send|\d+ impressions)', line):
                break
            text_lines.append(line)
        text = "\n".join(text_lines).strip()

        posts.append({
            "text": text,
            "likes": likes,
            "impressions": impressions
        })


    # Save to file
    with open("posts.json", "w", encoding="utf-8") as f:
        json.dump(posts, f, ensure_ascii=False, indent=2)
