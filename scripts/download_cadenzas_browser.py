#!/usr/bin/env python3
"""Download cadenza PDFs from IMSLP using a real browser (Playwright).

IMSLP has bot detection that requires JavaScript execution, a disclaimer
acceptance, and a 15-second wait timer. After the timer, IMSLP redirects
to the actual file URL. This script automates that flow.

Usage: pip install playwright && playwright install chromium
       python scripts/download_cadenzas_browser.py
"""

import json
import time
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CADENZA_DIR = DATA_DIR / "cadenza_pdfs"


def load_manifest() -> list[dict]:
    manifest_path = CADENZA_DIR / "manifest.json"
    if not manifest_path.exists():
        print("No manifest.json found. Run download_cadenzas.py --dry-run first.")
        return []
    with open(manifest_path) as f:
        return json.load(f)


def download_all():
    from playwright.sync_api import sync_playwright

    CADENZA_DIR.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    if not manifest:
        return

    print(f"Downloading {len(manifest)} cadenza PDFs via browser...")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()

        downloaded = 0
        skipped = 0
        failed = 0

        for i, entry in enumerate(manifest):
            filename = entry["file"]
            url = entry["url"]
            if url.startswith("//"):
                url = "https:" + url

            dest = CADENZA_DIR / filename
            if dest.exists() and dest.stat().st_size > 1000:
                skipped += 1
                continue

            print(f"  [{i+1}/{len(manifest)}] {filename}")

            try:
                # Step 1: Navigate to the image URL -> hits Disclaimer page
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(1)

                title = page.title()

                # Step 2: Handle Bot Check if needed
                if "Bot Check" in title:
                    page.get_by_role("button", name="Start Verification").click()
                    time.sleep(3)
                    page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    time.sleep(1)
                    title = page.title()

                # Step 3: Accept Disclaimer
                if "Disclaimer" in title:
                    page.get_by_role("link", name="I understand").click()
                    page.wait_for_load_state("domcontentloaded")
                    time.sleep(1)
                    title = page.title()

                # Step 4: Wait through the 15-second timer on Subscribe page
                if "Subscribe" in title:
                    # The page has a JS countdown. After it expires, it either:
                    # - Opens the PDF in a new window/tab
                    # - Redirects to the file
                    # - Triggers a download

                    # Listen for popup (new tab with PDF)
                    try:
                        with page.expect_popup(timeout=25000) as popup_info:
                            time.sleep(20)
                        popup = popup_info.value
                        popup.wait_for_load_state("load", timeout=15000)
                        pdf_url = popup.url
                        popup.close()

                        # Now download the actual PDF URL directly with cookies
                        cookies = context.cookies()
                        cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)

                        import requests
                        resp = requests.get(pdf_url, headers={
                            "Cookie": cookie_header,
                            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
                        }, timeout=30)

                        if resp.headers.get("Content-Type", "").startswith("application/pdf") or len(resp.content) > 5000:
                            dest.write_bytes(resp.content)
                            downloaded += 1
                            print(f"    OK via popup ({len(resp.content) / 1024:.0f} KB)")
                            continue
                    except Exception:
                        pass

                    # Alternative: check if the page itself redirected
                    current_url = page.url
                    if ".pdf" in current_url.lower() and "Special:" not in current_url:
                        import requests
                        cookies = context.cookies()
                        cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
                        resp = requests.get(current_url, headers={
                            "Cookie": cookie_header,
                            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
                        }, timeout=30)
                        if len(resp.content) > 5000:
                            dest.write_bytes(resp.content)
                            downloaded += 1
                            print(f"    OK via redirect ({len(resp.content) / 1024:.0f} KB)")
                            continue

                    # Alternative: look for a download link on the page
                    try:
                        dl_link = page.locator("a[href*='.pdf']").first
                        if dl_link.count() > 0:
                            href = dl_link.get_attribute("href")
                            if href and not href.startswith("http"):
                                href = "https://imslp.org" + href
                            cookies = context.cookies()
                            cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
                            import requests
                            resp = requests.get(href, headers={
                                "Cookie": cookie_header,
                                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
                            }, timeout=30)
                            if len(resp.content) > 5000:
                                dest.write_bytes(resp.content)
                                downloaded += 1
                                print(f"    OK via link ({len(resp.content) / 1024:.0f} KB)")
                                continue
                    except Exception:
                        pass

                print(f"    SKIP (unhandled page state: {title})")
                failed += 1

            except Exception as e:
                err_str = str(e)[:100]
                print(f"    FAILED: {err_str}")
                failed += 1

            time.sleep(2)

        browser.close()

    print(f"\nDownloaded: {downloaded}, Skipped: {skipped}, Failed: {failed}, Total: {len(manifest)}")


if __name__ == "__main__":
    download_all()
