"""Capture crisp production UI screenshots from the live PauseGraph server via Playwright."""

from __future__ import annotations

import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parents[2]
SHOTS_DIR = ROOT_DIR / "docs" / "screenshots"
BASE_URL = os.getenv("PAUSEGRAPH_URL", "http://127.0.0.1:8000")

EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def _executable() -> str | None:
    if Path(CHROME_PATH).exists():
        return CHROME_PATH
    if Path(EDGE_PATH).exists():
        return EDGE_PATH
    return None


def main() -> None:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    exe = _executable()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe, headless=True) if exe else p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
        page.goto(BASE_URL, wait_until="networkidle")
        page.wait_for_timeout(800)

        # 1. Studio Ready (before analysis)
        page.screenshot(path=str(SHOTS_DIR / "01_studio_topic_ready.png"), full_page=True)

        # 2. Click OpenCode Free-Model pill
        page.locator(".llm-pill").click()
        page.wait_for_timeout(500)
        page.screenshot(path=str(SHOTS_DIR / "07_opencode_modal.png"))
        page.locator(".modal .btn").first.click()
        page.wait_for_timeout(300)

        # 3. Open P04 Attempt 1 session showing dramatic Red/Amber DAG + 3s replay
        a1_btns = page.locator("button.topic-item:has-text('P04 (Synthetic) · #1')")
        if a1_btns.count() == 0:
            a1_btns = page.locator("button.topic-item:has-text('· #1')")
        if a1_btns.count() > 0:
            a1_btns.first.click()
            page.wait_for_timeout(900)
            page.screenshot(path=str(SHOTS_DIR / "02_studio_xray_red_amber.png"), full_page=True)

        # 4. Open P04 Attempt 2 session showing 64 -> 100 Diff View
        a2_btns = page.locator("button.topic-item:has-text('P04 (Synthetic) · #2')")
        if a2_btns.count() == 0:
            a2_btns = page.locator("button.topic-item:has-text('· #2')")
        if a2_btns.count() > 0:
            a2_btns.first.click()
            page.wait_for_timeout(900)
            page.screenshot(path=str(SHOTS_DIR / "03_studio_diff_view.png"), full_page=True)

        # 5. Benchmark Lab
        page.get_by_role("button", name="Benchmark Lab").click()
        page.wait_for_timeout(900)
        page.screenshot(path=str(SHOTS_DIR / "04_benchmark_lab.png"), full_page=True)

        # 6. Crossover Study
        page.get_by_role("button", name="Crossover Study").click()
        page.wait_for_timeout(900)
        page.screenshot(path=str(SHOTS_DIR / "05_crossover_study.png"), full_page=True)

        # 7. Export & Demo
        page.get_by_role("button", name="Export & Demo").click()
        page.wait_for_timeout(900)
        page.screenshot(path=str(SHOTS_DIR / "06_export_and_demo.png"), full_page=True)

        browser.close()
    print(f"DONE: Captured screenshots -> {SHOTS_DIR}")


if __name__ == "__main__":
    main()
