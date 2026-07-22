import re
import time
from typing import List, Dict
from playwright.sync_api import sync_playwright

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import get_random_ua, get_random_viewport


def scrape_tradeindia(query: str, city: str, max_results: int = 50, headless: bool = True, proxy: str = None) -> List[Dict]:
    """Scrape TradeIndia for business listings with phone numbers."""
    results = []
    search_url = f"https://www.tradeindia.com/search.html?keyword={query.replace(' ', '+')}"
    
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
            page.wait_for_timeout(5000)
            
            text = page.inner_text("body")
            html = page.content()
            
            # TradeIndia is a Next.js app — content loaded via JS
            # Look for product/company cards
            cards = page.query_selector_all("[class*='product'], [class*='company'], [class*='listing'], [class*='card']")
            
            if not cards:
                # Fallback: parse text
                lines = [l.strip() for l in text.split("\n") if l.strip()]
                i = 0
                while i < len(lines) and len(results) < max_results:
                    phones = re.findall(r'(\d{5})\s?(\d{5})', " ".join(lines[max(0,i-3):i+5]))
                    for a, b in phones:
                        num = f"{a}{b}"
                        if num[0] in '6789':
                            name = ""
                            for j in range(max(0, i-5), i):
                                if len(lines[j]) > 10 and not re.match(r'^\d', lines[j]):
                                    name = lines[j]
                                    break
                            results.append({
                                "business_name": name,
                                "phone": f"{a} {b}",
                                "address": city,
                                "rating": "",
                                "website": "",
                                "source": "tradeindia",
                                "city": city,
                                "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                            })
                            break
                    i += 1
            else:
                for card in cards[:max_results]:
                    try:
                        card_text = card.inner_text()
                        phones = re.findall(r'(\d{5})\s?(\d{5})', card_text)
                        phone = ""
                        for a, b in phones:
                            if f"{a}{b}"[0] in '6789':
                                phone = f"{a} {b}"
                                break
                        if phone:
                            lines_card = [l.strip() for l in card_text.split("\n") if l.strip()]
                            name = lines_card[0] if lines_card else ""
                            results.append({
                                "business_name": name,
                                "phone": phone,
                                "address": city,
                                "rating": "",
                                "website": "",
                                "source": "tradeindia",
                                "city": city,
                                "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                            })
                    except Exception:
                        continue
            
            print(f"[TradeIndia] Found {len(results)} phone numbers")
            
        except Exception as e:
            print(f"[TradeIndia] Error: {e}")
        finally:
            browser.close()
    
    return results
