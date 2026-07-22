import re
import time
import random
from typing import List, Dict
from playwright.sync_api import sync_playwright
from playwright_stealth import Stealth

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import get_random_ua, get_random_viewport
from phone_extractor import is_valid_mobile

stealth_agent = Stealth()


def scrape_indiamart(query: str, city: str, max_results: int = 50, headless: bool = True, proxy: str = None) -> List[Dict]:
    """Scrape IndiaMart with stealth + retry."""
    results = []
    search_url = f"https://dir.indiamart.com/search.mp?ss={query.replace(' ', '+')}&view=b&loc={city}"
    max_retries = 2

    for attempt in range(max_retries):
        results = []
        with sync_playwright() as p:
            launch_args = {"headless": headless, "args": ["--disable-blink-features=AutomationControlled", "--no-sandbox"]}
            if proxy:
                launch_args["proxy"] = {"server": proxy}
            browser = p.chromium.launch(**launch_args)
            ctx = browser.new_context(
                user_agent=get_random_ua(),
                viewport=get_random_viewport(),
                locale="en-IN",
                timezone_id="Asia/Kolkata",
            )
            page = ctx.new_page()
            stealth_agent.apply_stealth_sync(page)

            try:
                page.goto(search_url, wait_until="commit", timeout=60000)
                page.wait_for_timeout(8000)
                html = page.content()

                # Extract from data-contact + data-compname attributes
                pattern = re.compile(r'data-contact="(\+91(\d{10}))"[^>]*data-compname="([^"]*)"')
                alt_pattern = re.compile(r'data-compname="([^"]*)"[^>]*data-contact="(\+91(\d{10}))"')

                seen = set()
                for match in pattern.finditer(html):
                    phone_digits = match.group(2)
                    name = match.group(3)
                    if is_valid_mobile(phone_digits) and phone_digits not in seen:
                        seen.add(phone_digits)
                        results.append({
                            "business_name": name,
                            "phone": f"{phone_digits[:5]} {phone_digits[5:]}",
                            "address": city,
                            "rating": "",
                            "website": "",
                            "source": "indiamart",
                            "city": city,
                            "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        })

                for match in alt_pattern.finditer(html):
                    name = match.group(1)
                    phone_digits = match.group(3)
                    if is_valid_mobile(phone_digits) and phone_digits not in seen:
                        seen.add(phone_digits)
                        results.append({
                            "business_name": name,
                            "phone": f"{phone_digits[:5]} {phone_digits[5:]}",
                            "address": city,
                            "rating": "",
                            "website": "",
                            "source": "indiamart",
                            "city": city,
                            "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        })

                results = results[:max_results]
                print(f"[IndiaMart] Found {len(results)} phone numbers")
                browser.close()
                return results

            except Exception as e:
                print(f"[IndiaMart] Attempt {attempt+1} failed: {str(e)[:80]}")
                browser.close()
                if attempt < max_retries - 1:
                    time.sleep(random.uniform(3, 6))

    return results
