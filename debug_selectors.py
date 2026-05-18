"""
Debug script: find what aria-labels Facebook actually uses for post menus.
Run this first to identify correct selectors.
"""

import asyncio
from playwright.async_api import async_playwright

TARGET_URL = "https://www.facebook.com/groups/bestbdgroup"
CDP_PORT = 9222


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(f"http://localhost:{CDP_PORT}")
        contexts = browser.contexts
        context = contexts[0] if contexts else await browser.new_context()
        pages = context.pages
        page = pages[0] if pages else await context.new_page()

        print(f"Current URL: {page.url}")
        print("Navigating ...")
        await page.goto(TARGET_URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(4000)
        print(f"After nav URL: {page.url}")

        # Take screenshot
        await page.screenshot(path="debug_screenshot.png", full_page=False)
        print("Screenshot saved: debug_screenshot.png")

        # Dump all button/div aria-labels
        labels = await page.evaluate("""
            () => {
                const els = document.querySelectorAll('[aria-label]');
                const results = [];
                els.forEach(el => {
                    const label = el.getAttribute('aria-label');
                    const tag = el.tagName;
                    const role = el.getAttribute('role') || '';
                    if (label) results.push(`${tag}[role=${role}] => "${label}"`);
                });
                return [...new Set(results)].slice(0, 100);
            }
        """)
        print("\n=== All aria-labels on page ===")
        for l in labels:
            print(" ", l)

        # Also look for any text containing "delete" or "remove"
        menu_texts = await page.evaluate("""
            () => {
                const els = document.querySelectorAll('[role="menuitem"], [role="button"], button');
                const results = [];
                els.forEach(el => {
                    const txt = el.innerText || el.textContent || '';
                    const label = el.getAttribute('aria-label') || '';
                    if (txt.toLowerCase().includes('delete') ||
                        txt.toLowerCase().includes('remove') ||
                        label.toLowerCase().includes('delete') ||
                        label.toLowerCase().includes('remove') ||
                        txt.toLowerCase().includes('মুছ') ||
                        label.toLowerCase().includes('মুছ')) {
                        results.push(`text="${txt.trim().slice(0,60)}" label="${label.slice(0,60)}"`);
                    }
                });
                return results.slice(0, 30);
            }
        """)
        print("\n=== Elements with delete/remove text ===")
        for t in menu_texts:
            print(" ", t)

        # Click "Actions for this post" then "Remove post" to open popup
        print("\n=== Opening delete popup ===")
        actions_btn = await page.query_selector('[aria-label="Actions for this post"]')
        if actions_btn:
            await actions_btn.scroll_into_view_if_needed()
            await actions_btn.click()
            await page.wait_for_timeout(2000)

            # Dump menu items
            items = await page.query_selector_all('[role="menuitem"], [role="menu"] [role="button"]')
            print("Menu items:")
            remove_btn = None
            for item in items:
                txt = (await item.inner_text()).strip()
                print(f"  '{txt}'")
                if any(k in txt.lower() for k in ["remove", "delete", "মুছ"]):
                    remove_btn = item

            if remove_btn:
                await remove_btn.click()
                await page.wait_for_timeout(3000)
                await page.screenshot(path="popup_screenshot.png")
                print("Popup screenshot saved: popup_screenshot.png")

                # Dump everything inside the dialog
                dialog = await page.query_selector('[role="dialog"]')
                if dialog:
                    btns = await dialog.query_selector_all('[role="button"], button')
                    print("\nDialog buttons:")
                    for b in btns:
                        txt = (await b.inner_text()).strip()
                        label = (await b.get_attribute("aria-label") or "").strip()
                        print(f"  text='{txt[:60]}' aria-label='{label[:60]}'")
                else:
                    print("No [role=dialog] found — dumping all buttons on page:")
                    btns = await page.query_selector_all('[role="button"], button')
                    for b in btns:
                        txt = (await b.inner_text()).strip()
                        label = (await b.get_attribute("aria-label") or "").strip()
                        if txt or label:
                            print(f"  text='{txt[:60]}' aria-label='{label[:60]}'")
            else:
                print("Remove/Delete option not found in menu")
        else:
            print("No 'Actions for this post' button found")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
