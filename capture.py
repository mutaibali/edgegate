"""Capture a live dashboard after exercising its primary workflow."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright

from app import server


def main():
    with TemporaryDirectory() as directory, server(Path(directory) / "capture.sqlite3") as http:
        worker = Thread(target=http.serve_forever, daemon=True)
        worker.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                page = browser.new_page(viewport={"width": 1440, "height": 1050})
                page.goto(f"http://127.0.0.1:{http.server_port}")
                page.locator("#metrics strong").first.wait_for()
                page.get_by_role("button", name="Send a test request").click()
                page.get_by_role("status").get_by_text("Dispatched to catalog").wait_for()
                page.locator("#metrics strong").nth(1).get_by_text("1", exact=True).wait_for()
                page.screenshot(path="dashboard.png", full_page=True)
                browser.close()
        finally:
            http.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
