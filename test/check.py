"""Check short-form.txt against the live sites in Firefox with real uBlock Origin.

Starts the installed Firefox with a new, empty profile (your own profile is not
touched), installs uBlock Origin, pastes short-form.txt into "My filters", then
visits each site logged out and checks what is blocked, hidden or still shown.

Usage:
    uv run --with selenium python test/check.py <path to ublock-origin.xpi> [--headed]

Logged-out pages show less than logged-in ones: the YouTube Home and
Subscriptions shelves, and everything inside Instagram and Facebook, can only
be checked by hand in a signed-in browser.
"""
import json
import sys
import time
import uuid
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "short-form.txt"  # override with --list <path>
UBO_ID = "uBlock0@raymondhill.net"
UBO_UUID = str(uuid.uuid4())

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""), flush=True)


def blocked(driver):
    return driver.current_url.startswith("moz-extension://") and "document-blocked" in driver.current_url


def visible_count(driver, js_selector_expr):
    """Count elements from a JS expression returning a list, that are rendered."""
    return driver.execute_script(
        f"return [...({js_selector_expr})].filter(e => e.getClientRects().length > 0).length"
    )


def total_count(driver, js_selector_expr):
    return driver.execute_script(f"return [...({js_selector_expr})].length")


def load(driver, url, settle=6):
    driver.get(url)
    time.sleep(settle)


def main():
    xpi = Path(sys.argv[1]).resolve()
    headed = "--headed" in sys.argv
    global LIST
    if "--list" in sys.argv:
        LIST = Path(sys.argv[sys.argv.index("--list") + 1]).resolve()

    opts = Options()
    if not headed:
        opts.add_argument("-headless")
    opts.set_preference("extensions.webextensions.uuids", json.dumps({UBO_ID: UBO_UUID}))
    opts.set_preference("intl.accept_languages", "en-US, en")
    opts.binary_location = "/Applications/Firefox.app/Contents/MacOS/firefox"
    # WebDriver may not navigate to extension pages; the browser chrome may.
    driver = webdriver.Firefox(options=opts, service=Service(service_args=["--allow-system-access"]))
    driver.set_window_size(1400, 1000)
    try:
        driver.install_addon(str(xpi), temporary=False)  # signed AMO build
        time.sleep(8)  # uBO builds its filter lists on first start

        # Paste the list into "My filters" and apply it.
        with driver.context(driver.CONTEXT_CHROME):
            driver.execute_script(
                "gBrowser.selectedBrowser.fixupAndLoadURIString(arguments[0], "
                "{triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal()});",
                f"moz-extension://{UBO_UUID}/1p-filters.html",
            )
        time.sleep(4)
        text = LIST.read_text()
        driver.execute_script(
            "document.querySelector('#userFilters .CodeMirror').CodeMirror.setValue(arguments[0]);", text
        )
        time.sleep(1)
        driver.execute_script("document.querySelector('#userFiltersApply').click();")
        time.sleep(3)
        lint = driver.execute_script(
            "return [...document.querySelectorAll('#userFilters .CodeMirror-lintgutter .CodeMirror-lintmarker, "
            "#userFilters .cm-error, #userFilters .badline')].map(e => e.closest('.CodeMirror-gutter-wrapper, .CodeMirror-line, pre')?.innerText || e.className)"
        )
        check("uBO accepts every line of the list", not lint, f"flagged: {lint}" if lint else "")
        saved = driver.execute_script(
            "return document.querySelector('#userFilters .CodeMirror').CodeMirror.getValue().trim();"
        )
        check("list saved in My filters", saved == text.strip())
        time.sleep(3)

        # ---- YouTube ----
        load(driver, "https://www.youtube.com/shorts/iJQqn86vrck")
        check("YouTube: a Shorts URL is blocked", blocked(driver), driver.current_url[:80])

        load(driver, "https://www.youtube.com/watch?v=jNQXAC9IVRw")
        check("YouTube: a normal video still loads", "watch?v=" in driver.current_url and not blocked(driver))

        load(driver, "https://www.youtube.com/")
        guide_all = total_count(driver, "document.querySelectorAll('ytd-guide-entry-renderer, ytd-mini-guide-entry-renderer')")
        guide_shorts = visible_count(
            driver,
            "[...document.querySelectorAll('ytd-guide-entry-renderer, ytd-mini-guide-entry-renderer')]"
            ".filter(e => /^\\s*Shorts\\s*$/.test(e.innerText))",
        )
        guide_home = visible_count(
            driver,
            "[...document.querySelectorAll('ytd-guide-entry-renderer, ytd-mini-guide-entry-renderer')]"
            ".filter(e => /^\\s*Home\\s*$/.test(e.innerText))",
        )
        check("YouTube: Shorts sidebar entry hidden", guide_all > 0 and guide_shorts == 0, f"{guide_shorts} visible of {guide_all} entries")
        check("YouTube: Home sidebar entry still shown", guide_home > 0)

        load(driver, "https://www.youtube.com/results?search_query=pasta+recipe", settle=7)
        driver.execute_script("window.scrollBy(0, 4000)")
        time.sleep(3)
        shorts_total = total_count(driver, "document.querySelectorAll('a[href^=\"/shorts/\"]')")
        shorts_vis = visible_count(driver, "document.querySelectorAll('a[href^=\"/shorts/\"]')")
        videos_vis = visible_count(driver, "document.querySelectorAll('a[href^=\"/watch?v=\"]')")
        check("YouTube search: Shorts present in the page but none visible", shorts_total > 0 and shorts_vis == 0, f"{shorts_vis} visible of {shorts_total}")
        check("YouTube search: normal videos still visible", videos_vis > 0, f"{videos_vis} visible")
        chip = visible_count(
            driver,
            "[...document.querySelectorAll('yt-chip-cloud-chip-renderer, chip-view-model')].filter(e => /^\\s*Shorts\\s*$/.test(e.innerText))",
        )
        check("YouTube search: Shorts filter chip hidden", chip == 0)

        # Navigation inside YouTube without a page load: click a (hidden) Shorts link.
        clicked = driver.execute_script(
            "const a = document.querySelector('a[href^=\"/shorts/\"]'); if (!a) return false; a.click(); return true;"
        )
        time.sleep(6)
        playing = driver.execute_script(
            "return [...document.querySelectorAll('video')].filter(v => !v.paused && v.currentTime > 0).length"
        )
        shorts_player = total_count(driver, "document.querySelectorAll('ytd-shorts')")
        check(
            "YouTube: Shorts opened without a page load do not play",
            clicked and playing == 0 and shorts_player == 0,
            f"url={driver.current_url[:70]} playing={playing} ytd-shorts={shorts_player}",
        )

        load(driver, "https://www.youtube.com/@MrBeast")
        tab_all = total_count(driver, "document.querySelectorAll('yt-tab-shape')")
        tab_shorts = visible_count(
            driver, "[...document.querySelectorAll('yt-tab-shape')].filter(e => /^\\s*Shorts\\s*$/.test(e.innerText))"
        )
        tab_videos = visible_count(
            driver, "[...document.querySelectorAll('yt-tab-shape')].filter(e => /^\\s*Videos\\s*$/.test(e.innerText))"
        )
        check("YouTube channel: Shorts tab hidden", tab_all > 0 and tab_shorts == 0, f"{tab_shorts} visible of {tab_all} tabs")
        check("YouTube channel: Videos tab still shown", tab_videos > 0)

        # ---- Instagram, Facebook, TikTok: direct loads ----
        for name, url in [
            ("Instagram: Reels feed blocked", "https://www.instagram.com/reels/"),
            ("Instagram: a single Reel blocked", "https://www.instagram.com/reel/C0000000000/"),
            ("Instagram: Explore blocked", "https://www.instagram.com/explore/"),
            ("Facebook: Reels blocked", "https://www.facebook.com/reel/1000000000000000"),
            ("TikTok: blocked", "https://www.tiktok.com/"),
        ]:
            load(driver, url, settle=4)
            check(name, blocked(driver), driver.current_url[:80])

        load(driver, "https://www.instagram.com/", settle=5)
        check("Instagram: home page still loads", "instagram.com" in driver.current_url and not blocked(driver))
        load(driver, "https://www.facebook.com/", settle=5)
        check("Facebook: home page still loads", "facebook.com" in driver.current_url and not blocked(driver))
    finally:
        if not headed:
            driver.quit()

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
