"""
Delete Facebook group posts one by one.
Connects to existing Chrome via CDP (port 9222).

BEFORE RUNNING:
  ./launch_chrome.sh   → log in once → close Chrome
  Next runs: ./launch_chrome.sh then venv/bin/python delete_posts.py
"""

import asyncio
from playwright.async_api import async_playwright

TARGET_URL = "https://www.facebook.com/groups/bestbdgroup"
DELAY_BETWEEN = 0  # seconds between deletions
CDP_PORT = 9222

# Delete-related keywords in English + Bengali
DELETE_KEYWORDS = [
    "delete", "move to trash", "remove post",
    "মুছে ফেলুন", "মুছুন", "ডিলিট", "পোস্ট মুছুন", "সরিয়ে দিন",
]

CONFIRM_KEYWORDS = [
    "confirm", "remove", "delete", "move to trash",
    "মুছে ফেলুন", "মুছুন", "ডিলিট", "সরিয়ে দিন",
]


def text_matches(text, keywords):
    t = (text or "").lower().strip()
    return any(kw in t for kw in keywords)


async def find_and_delete_posts(page):
    print(f"Navigating to {TARGET_URL} ...")
    await page.goto(TARGET_URL, wait_until="domcontentloaded")
    await page.wait_for_timeout(4000)

    deleted = 0
    consecutive_no_delete = 0

    while True:
        # Scroll down to trigger feed post loading, then back up
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(1000)
        await page.evaluate("window.scrollBy(0, 800)")
        await page.wait_for_timeout(2000)
        await page.evaluate("window.scrollBy(0, 800)")
        await page.wait_for_timeout(2000)
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(1500)

        menu_buttons = await page.query_selector_all('[aria-label^="Actions for this post"]')
        print(f"Found {len(menu_buttons)} action menu(s) on page | URL: {page.url}")

        if not menu_buttons:
            await page.screenshot(path="no_menu_debug.png")
            print("Screenshot saved: no_menu_debug.png")
            # Scroll down to load more posts
            prev_h = await page.evaluate("document.body.scrollHeight")
            await page.evaluate("window.scrollBy(0, window.innerHeight * 4)")
            await page.wait_for_timeout(3000)
            new_h = await page.evaluate("document.body.scrollHeight")
            if new_h > prev_h:
                print("No menus visible — scrolled to load more ...")
                continue
            # Try full page reload
            print("No menus visible — reloading page ...")
            await page.goto(TARGET_URL, wait_until="domcontentloaded")
            await page.wait_for_timeout(4000)
            # Check again after reload
            menu_buttons = await page.query_selector_all('[aria-label^="Actions for this post"]')
            if not menu_buttons:
                print("No more posts found after reload. Done.")
                break
            continue

        found_deletable = False

        for i, btn in enumerate(menu_buttons):
            try:
                await btn.scroll_into_view_if_needed()
                await page.wait_for_timeout(500)
                await btn.click()
                await page.wait_for_timeout(2000)

                # Collect all visible menu items
                menu_items = await page.query_selector_all('[role="menuitem"], [role="menu"] [role="button"]')
                delete_option = None

                for item in menu_items:
                    txt = (await item.inner_text()).strip()
                    label = (await item.get_attribute("aria-label") or "").strip()
                    if text_matches(txt, DELETE_KEYWORDS) or text_matches(label, DELETE_KEYWORDS):
                        delete_option = item
                        print(f"  [menu {i+1}] Found delete option: '{txt or label}'")
                        break

                if not delete_option:
                    # Log what menu items are visible for debugging
                    texts = []
                    for item in menu_items:
                        t = (await item.inner_text()).strip()
                        if t:
                            texts.append(t)
                    if texts:
                        print(f"  [menu {i+1}] No delete found. Menu items: {texts}")
                    else:
                        print(f"  [menu {i+1}] No delete found. No menu items visible.")
                    await page.keyboard.press("Escape")
                    await page.wait_for_timeout(600)
                    continue

                await delete_option.click()
                await page.wait_for_timeout(2500)

                # Handle confirmation dialog — search inside dialog only
                confirm_btn = None
                try:
                    dialog = await page.wait_for_selector('[role="dialog"]', timeout=4000)
                except Exception:
                    dialog = None

                search_root = dialog if dialog else page
                candidates = await search_root.query_selector_all('[role="button"], button')
                for c in candidates:
                    txt = (await c.inner_text()).strip()
                    label = (await c.get_attribute("aria-label") or "").strip()
                    if text_matches(txt, CONFIRM_KEYWORDS) or text_matches(label, CONFIRM_KEYWORDS):
                        confirm_btn = c
                        print(f"  Confirm button: '{txt or label}'")
                        break

                if not confirm_btn and dialog:
                    # Fallback: scroll dialog to bottom, then pick last visible button
                    await page.evaluate("el => el.scrollTop = el.scrollHeight", dialog)
                    await page.wait_for_timeout(800)
                    all_btns = await dialog.query_selector_all('[role="button"], button')
                    if all_btns:
                        confirm_btn = all_btns[-1]
                        txt = (await confirm_btn.inner_text()).strip()
                        print(f"  Fallback confirm button: '{txt}'")

                if confirm_btn:
                    await page.evaluate("el => el.scrollIntoView()", confirm_btn)
                    await page.wait_for_timeout(500)
                    # JS click bypasses overlay interception
                    await page.evaluate("el => el.click()", confirm_btn)
                    await page.wait_for_timeout(2000)

                deleted += 1
                print(f"[{deleted}] Post deleted. Waiting {DELAY_BETWEEN}s ...")
                await asyncio.sleep(DELAY_BETWEEN)
                # Navigate back to group in case FB redirected to profile
                if "facebook.com/groups/bestbdgroup" not in page.url:
                    print(f"  Redirected to {page.url} — going back to group ...")
                    await page.goto(TARGET_URL, wait_until="domcontentloaded")
                    await page.wait_for_timeout(3000)
                found_deletable = True
                consecutive_no_delete = 0
                break  # restart scan from top

            except Exception as e:
                print(f"  Error on menu {i+1}: {e}")
                try:
                    await page.keyboard.press("Escape")
                except Exception:
                    pass
                await page.wait_for_timeout(600)

        if not found_deletable:
            consecutive_no_delete += 1
            print(f"No deletable posts in view ({consecutive_no_delete}). Scrolling ...")
            prev_h = await page.evaluate("document.body.scrollHeight")
            await page.evaluate("window.scrollBy(0, window.innerHeight * 3)")
            await page.wait_for_timeout(3000)
            new_h = await page.evaluate("document.body.scrollHeight")
            if new_h == prev_h or consecutive_no_delete >= 5:
                print("Reached bottom or no more deletable posts.")
                break

    print(f"\nTotal deleted: {deleted}")


async def main():
    async with async_playwright() as p:
        print(f"Connecting to Chrome on port {CDP_PORT} ...")
        try:
            browser = await p.chromium.connect_over_cdp(f"http://localhost:{CDP_PORT}")
        except Exception as e:
            print(f"ERROR: {e}")
            print("Start Chrome first:  ./launch_chrome.sh")
            return

        contexts = browser.contexts
        if contexts:
            context = contexts[0]
            pages = context.pages
            target_page = next(
                (pg for pg in pages if "facebook.com/groups/bestbdgroup" in pg.url),
                pages[0] if pages else None
            )
            if not target_page:
                target_page = await context.new_page()
        else:
            context = await browser.new_context()
            target_page = await context.new_page()

        print(f"Using page: {target_page.url}")
        await find_and_delete_posts(target_page)
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
