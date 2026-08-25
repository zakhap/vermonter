#!/usr/bin/env python3
"""Mint fresh Akamai bot-manager cookies for rider.amtrak.com.

The API itself needs no credentials, but Akamai gates it on cookies that are
only issued to a client that executes the sensor JavaScript. A real browser
loading amtrak.com earns them; we then reuse them for plain HTTP calls.
"""
import json, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).parent
UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) "
      "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148")

def launch(p):
    """Prefer system Chrome; fall back to Playwright's own Chromium.

    Akamai's sensor runs real browser JavaScript, so any Chromium-family browser
    earns the cookies. Chrome is preferred only because it needs no download.
    """
    try:
        return p.chromium.launch(headless=True, channel="chrome")
    except Exception:
        return p.chromium.launch(headless=True)


def mint():
    with sync_playwright() as p:
        browser = launch(p)
        ctx = browser.new_context(user_agent=UA, viewport={"width": 390, "height": 844},
                                  is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.goto("https://www.amtrak.com/track-your-train.html",
                  wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(6000)          # let the Akamai sensor post
        cookies = ctx.cookies()
        browser.close()
    jar = "; ".join(f"{c['name']}={c['value']}" for c in cookies
                    if c["domain"].endswith("amtrak.com"))
    return jar, [c["name"] for c in cookies if c["domain"].endswith("amtrak.com")]

def main():
    jar, names = mint()
    if not jar:
        print("no amtrak cookies obtained", file=sys.stderr)
        return 1
    headers = {
        "appType": "IOS",
        "versionNumber": "6.1.6",
        "Accept": "*/*",
        "Accept-Language": "en;q=1",
        "Cache-Control": "no-store,no-cache",
        "Content-Type": "application/json; charset=UTF-8",
        "User-Agent": UA,
        "Cookie": jar,
    }
    (ROOT / "headers.json").write_text(json.dumps(headers, indent=1))
    print(f"minted {len(names)} cookies: {names}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
