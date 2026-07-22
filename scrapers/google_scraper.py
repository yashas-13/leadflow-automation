import re
import time
from typing import List, Dict
from playwright.sync_api import sync_playwright

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import get_random_ua, get_random_viewport


def scrape_google_search(query: str, city: str, max_results: int = 50, headless: bool = True, proxy: str = None) -> List[Dict]:
    """Scrape Google search organic results for business info."""
    results = []
    search_url = f"https://www.google.com/search?q={query.replace(' ', '+')}+in+{city}&udm=1"
    
    with sync_playwright() as p:
        launch_args = {"headless": headless}
        if proxy:
            launch_args["proxy"] = {"server": proxy}
        
        browser = p.chromium.launch(**launch_args)
        ctx = browser.new_context(
            user_agent=get_random_ua(),
            viewport=get_random_viewport(),
            locale="en-IN",
        )
        page = ctx.new_page()
        
        try:
            page.goto(search_url, wait_until="commit", timeout=60000)
            page.wait_for_timeout(3000)
            
            text = page.inner_text("body")
            
            if "unusual traffic" in text.lower():
                print("[Google] CAPTCHA detected")
                browser.close()
                return results
            
            # Parse search results
            lines = [l.strip() for l in text.split("\n") if l.strip()]
            for i, line in enumerate(lines):
                phones = re.findall(r'(\d{5})\s?(\d{5})', " ".join(lines[max(0,i-2):i+3]))
                for a, b in phones:
                    num = f"{a}{b}"
                    if num[0] in '6789':
                        name = ""
                        for j in range(max(0, i-3), i):
                            if len(lines[j]) > 10:
                                name = lines[j]
                                break
                        results.append({
                            "business_name": name,
                            "phone": f"{a} {b}",
                            "address": "",
                            "rating": "",
                            "website": "",
                            "source": "google_search",
                            "city": city,
                            "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        })
                        break
            
            results = results[:max_results]
            print(f"[Google Search] Found {len(results)} phone numbers")
            
        except Exception as e:
            print(f"[Google Search] Error: {e}")
        finally:
            browser.close()
    
    return results
