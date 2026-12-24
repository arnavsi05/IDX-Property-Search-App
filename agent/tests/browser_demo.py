"""Optional local browser smoke test and README captures. Run from the agent directory."""

import sys

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    record = "--video" in sys.argv
    size = {"width": 1152, "height": 960}
    options = {"record_video_dir": "runs/video", "record_video_size": size} if record else {}
    page = browser.new_page(viewport=size, **options)
    page.route(
        "**/*",
        lambda route: (
            route.continue_()
            if route.request.url.startswith("http://127.0.0.1:5051/")
            else route.abort()
        ),
    )
    page.goto("http://127.0.0.1:5051/assistant")

    def ask(message):
        if record:
            page.get_by_role("textbox").press_sequentially(message, delay=38)
            page.wait_for_timeout(600)
        else:
            page.get_by_role("textbox").fill(message)
        page.get_by_role("button", name="Search", exact=True).click()
        page.locator(".last-query").filter(has_text=message).wait_for()
        if record:
            page.wait_for_timeout(2200)

    ask("Three-bedroom houses in Ann Arbor under $550,000 with 2 baths and a garage")
    assert page.locator(".match").count() == 5
    assert "SYN000017" in page.locator(".match").first.inner_text()
    page.screenshot(path="../docs/search.png", full_page=True)
    ask("Prioritize newer construction")
    assert "Ann Arbor" in page.locator(".constraints").inner_text()
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.screenshot(path="../docs/follow-up.png")
    page.set_viewport_size(size)
    page.get_by_text("Start a new search").click()
    ask("A house under $300000 but above $500000")
    assert "conflict" in page.locator("h2").inner_text()
    ask("At least 40000 square feet")
    assert "No listings" in page.locator("h2").inner_text()
    page.close()
    if record:
        page.video.save_as("../docs/walkthrough.webm")
    browser.close()
