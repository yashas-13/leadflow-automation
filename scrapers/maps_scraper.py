import re
import time
import random
from typing import List, Dict, Optional
from playwright.sync_api import sync_playwright, Page
from playwright_stealth import Stealth

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import get_random_ua, get_random_viewport, MAPS_SCROLL_DELAY, MAPS_SCROLL_COUNT


PROXY_LIST = []

def load_proxies(path: str = "proxies.txt") -> List[str]:
    global PROXY_LIST
    if PROXY_LIST:
        return PROXY_LIST
    try:
        with open(path) as f:
            PROXY_LIST = [l.strip() for l in f if l.strip()]
        print(f"[Proxy] Loaded {len(PROXY_LIST)} proxies")
    except FileNotFoundError:
        print("[Proxy] No proxies file found")
    return PROXY_LIST


def random_proxy() -> Optional[str]:
    proxies = load_proxies()
    return f"http://{random.choice(proxies)}" if proxies else None


cookie_path = "/tmp/playwright_maps_cookies.json"


def _build_maps_url(query: str, city: str) -> str:
    q = f"{query} in {city}".replace(" ", "+")
    return f"https://www.google.com/maps/search/{q}"


def _parse_listings(text: str) -> List[Dict]:
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    listings = []
    used_names = set()
    phone_re = re.compile(r'(\d{5})\s?(\d{5})')
    
    i = 0
    while i < len(lines):
        line = lines[i]
        if re.match(r'^\d\.\d$', line) and i >= 1:
            name = lines[i - 1]
            rating = line
            skip_names = {"rating", "hours", "results", "saved", "recents", "share",
                          "directions", "phone", "menu", "reviews", "photos", "about"}
            if name.lower() in skip_names or len(name) < 5:
                i += 1
                continue
            
            address = ""
            if i + 1 < len(lines):
                addr_line = lines[i + 1]
                if "·" in addr_line or any(kw in addr_line.lower() for kw in 
                    ["manufacturer", "pharmaceutical", "company", "store", "shop",
                     "clinic", "hospital", "block", "road", "floor", "nagar", "rd"]):
                    address = addr_line
            
            phone = ""
            if i + 2 < len(lines):
                hours_line = lines[i + 2]
                phone_match = phone_re.search(hours_line)
                if phone_match:
                    raw = f"{phone_match.group(1)}{phone_match.group(2)}"
                    if raw.startswith('0') and len(raw) == 11:
                        raw = raw[1:]
                    if len(raw) == 10 and raw[0] in '6789' and len(set(raw)) > 2 and raw[:5] != raw[5:]:
                        phone = f"{raw[:5]} {raw[5:]}"
            
            if not phone:
                for j in range(max(0, i-1), min(i+6, len(lines))):
                    m = phone_re.search(lines[j])
                    if m:
                        raw = f"{m.group(1)}{m.group(2)}"
                        if raw.startswith('0') and len(raw) == 11:
                            raw = raw[1:]
                        if len(raw) == 10 and raw[0] in '6789' and len(set(raw)) > 2 and raw[:5] != raw[5:]:
                            phone = f"{raw[:5]} {raw[5:]}"
                            break
            
            if name not in used_names and len(name) > 5:
                used_names.add(name)
                listings.append({
                    "business_name": name,
                    "phone": phone,
                    "address": address,
                    "rating": rating,
                    "website": "",
                    "source": "google_maps",
                })
        i += 1
    return listings


def _extract_website_links(page: Page) -> Dict[str, str]:
    websites = {}
    for link in page.query_selector_all("a[href]"):
        try:
            text = link.inner_text().strip()
            href = link.get_attribute("href") or ""
            if "website" in text.lower() and href.startswith("http"):
                parent = link.evaluate_handle(
                    "el => { let p=el; for(let i=0;i<3;i++){p=p.parentElement; if(!p)break;} return p; }"
                )
                if parent:
                    parent_text = parent.evaluate("el => (el.textContent||'').substring(0,800)")
                    name_match = re.search(r'([A-Z][^\n★]{5,80})', parent_text)
                    if name_match:
                        raw_name = name_match.group(1).strip()
                        for suffix in ["Phone", "Directions", "Save", "Website"]:
                            raw_name = raw_name.replace(suffix, "").strip()
                        if raw_name:
                            websites[raw_name[:60]] = href
        except Exception:
            continue
    return websites


def scrape_maps(query: str, city: str, max_results: int = 100, headless: bool = True, proxy: str = None) -> List[Dict]:
    """Scrape Google Maps with stealth, proxy rotation, retry and cookie persistence."""
    url = _build_maps_url(query, city)
    max_retries = 3
    stealth_agent = Stealth()
    
    # Build proxy list: direct first (most reliable), then file proxies as fallback
    proxies_to_try = [None]  # None = direct connection
    if proxy:
        proxies_to_try = [proxy]
    file_proxies = load_proxies()
    if file_proxies:
        random.shuffle(file_proxies)
        proxies_to_try.extend(file_proxies[:5])  # Only try 5 random proxies
    
    for attempt in range(max_retries):
        results = []
        current_proxy = None
        
        with sync_playwright() as p:
            launch_args = {
                "headless": headless,
                "args": [
                    '--disable-blink-features=AutomationControlled',
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-dev-shm-usage',
                ]
            }
            
            # Try proxy or direct connection
            if proxies_to_try:
                pp = proxies_to_try[attempt % len(proxies_to_try)]
                if pp is not None:
                    pp_url = f"http://{pp}"
                    launch_args["proxy"] = {"server": pp_url}
                    current_proxy = pp
            
            browser = p.chromium.launch(**launch_args)
            ctx = browser.new_context(
                user_agent=random.choice([
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                ]),
                viewport={"width": 1366, "height": 768},
                locale="en-IN",
                timezone_id="Asia/Kolkata",
                geolocation={"latitude": 28.6139, "longitude": 77.2090},
                permissions=["geolocation"],
            )
            page = ctx.new_page()
            stealth_agent.apply_stealth_sync(page)
            
            try:
                if current_proxy:
                    print(f"[Maps] Attempt {attempt+1} via proxy {current_proxy}")
                else:
                    print(f"[Maps] Attempt {attempt+1} (direct)")
                
                page.goto(url, wait_until="commit", timeout=60000)
                page.wait_for_timeout(12000)
                
                body_text = page.inner_text("body")
                
                if "unusual traffic" in body_text.lower():
                    print(f"[Maps] CAPTCHA on attempt {attempt+1}")
                    browser.close()
                    time.sleep(5)
                    continue
                
                # Scroll
                for _ in range(MAPS_SCROLL_COUNT):
                    feed = page.query_selector('[role="feed"]')
                    if feed:
                        try:
                            feed.evaluate("el => el.scrollTop = el.scrollHeight")
                        except Exception:
                            break
                    page.wait_for_timeout(MAPS_SCROLL_DELAY * 1000)
                
                text = page.inner_text("body")
                listings = _parse_listings(text)
                websites = _extract_website_links(page)
                
                for listing in listings:
                    name = listing["business_name"]
                    for web_name, web_url in websites.items():
                        name_words = set(name.lower().split()[:4])
                        web_words = set(web_name.lower().split()[:4])
                        if len(name_words & web_words) >= 2:
                            listing["website"] = web_url
                            break
                    listing["city"] = city
                    listing["scraped_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                
                results = listings[:max_results]
                phones_count = sum(1 for r in results if r["phone"])
                print(f"[Maps] Found {len(results)} listings, {phones_count} with phones")
                browser.close()
                return results
                
            except Exception as e:
                err = str(e)
                print(f"[Maps] Attempt {attempt+1} failed: {err[:80]}")
                browser.close()
                if attempt < max_retries - 1:
                    time.sleep(random.uniform(5, 10))
    
    print("[Maps] All attempts failed")
    return []
