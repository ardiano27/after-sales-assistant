"""Capture real screenshots of the running Streamlit app with Playwright.

Run the app first, then:
    python scripts/capture_screenshots.py

The script uses the installed Chrome/Edge channel, so no Playwright browser
download is required. It only clicks the real UI and saves what is rendered.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
URL = "http://localhost:8502"


def _wait_idle(page: Page) -> None:
    """Wait for Streamlit's running indicator to disappear."""
    page.wait_for_timeout(600)
    for _ in range(240):
        running = page.locator('[data-testid="stStatusWidget"]')
        if running.count() == 0:
            return
        page.wait_for_timeout(500)


def _shot(page: Page, name: str) -> None:
    _wait_idle(page)
    page.screenshot(path=str(OUT / name), full_page=False)
    print("saved", name)


def main() -> int:
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(
            viewport={"width": 1440, "height": 1000},
            device_scale_factor=1,
        )
        page.goto(URL, wait_until="networkidle", timeout=120_000)
        page.get_by_text("After-Sales Support Assistant").first.wait_for(
            timeout=120_000
        )
        _shot(page, "01_home.png")

        # 1. Warranty answer with citations.
        page.get_by_role(
            "button", name="What is the warranty period of the gateway?"
        ).first.click()
        page.get_by_text("24 months").first.wait_for(timeout=180_000)
        page.get_by_text("Warranty_and_Service_Policy__WAR-POL-211.pdf").first.scroll_into_view_if_needed()
        _shot(page, "02_warranty_sources.png")

        # 2. Ticket statistics with a real tool trace.
        page.get_by_role("button", name="Clear chat").click()
        page.get_by_role(
            "button",
            name="How many tickets are open and how many are in progress?",
        ).first.click()
        page.get_by_text("Total tickets: 35").first.wait_for(timeout=120_000)
        trace = page.get_by_text("TOOL TRACE", exact=False).last
        trace.scroll_into_view_if_needed()
        trace.click()
        page.wait_for_timeout(800)
        _shot(page, "03_ticket_tool_trace.png")

        output_label = page.get_by_text("Output returned by the tool", exact=False).last
        output_label.scroll_into_view_if_needed()
        page.wait_for_timeout(800)
        _shot(page, "03b_tool_output.png")

        # 3. Safety escalation.
        page.get_by_role("button", name="Clear chat").click()
        box = page.locator('textarea[data-testid="stChatInputTextArea"]')
        box.fill("There is a burning smell coming from the gateway")
        box.press("Enter")
        page.get_by_text("Safety escalation", exact=False).first.wait_for(
            timeout=120_000
        )
        page.get_by_text("switch the SmartHub X2 off", exact=False).first.scroll_into_view_if_needed()
        _shot(page, "04_safety_escalation.png")

        # 4. Tickets tab with the T-2025-1026 safety flag.
        page.get_by_role("tab", name="Tickets").click()
        page.get_by_label("Ticket ID or serial number").fill("T-2025-1026")
        page.get_by_role("button", name="Look up").click()
        result = page.get_by_text("Ticket: T-2025-1026", exact=False).first
        result.wait_for(timeout=120_000)
        result.scroll_into_view_if_needed()
        page.wait_for_timeout(800)
        _shot(page, "05_ticket_lookup.png")

        # Also capture the safety flag itself.
        safety = page.get_by_text("SAFETY ESCALATION", exact=False).last
        safety.scroll_into_view_if_needed()
        page.wait_for_timeout(800)
        _shot(page, "05b_ticket_safety_flag.png")

        # 5. Knowledge-base tab with a grounded answer.
        page.get_by_role("tab", name="Knowledge base").click()
        page.get_by_label("Ask a document question").fill(
            "What does three short red blinks after a firmware update mean?"
        )
        page.get_by_role("button", name="Search and answer").click()
        page.get_by_text("firmware image corrupted", exact=False).first.wait_for(
            timeout=180_000
        )
        page.get_by_text("firmware image corrupted", exact=False).first.scroll_into_view_if_needed()
        _shot(page, "06_knowledge_base.png")

        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
