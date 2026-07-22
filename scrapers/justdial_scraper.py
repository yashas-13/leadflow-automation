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


def _decode_justdial_phone(soup_html: str) -> str:
    """
    Decode JustDial's CSS cipher obfuscated phone numbers.
    
    JustDial encodes phone numbers using CSS icon fonts:
    - Each digit is represented by a span with class "icon-XXXX"
    - The mapping is in a CSS rule that shifts character codes
    """
    try:
        # Extract CSS cipher key
        style_matches = re.findall(r'<style[^>]*type="text/css"[^>]*>(.*?)</style>', soup_html, re.DOTALL)
        if len(style_matches) < 2:
            return ""
        
        cipher_css = style_matches[1]
        
        # Extract mapping: character name -> shifted value
        keys = re.findall(r'-(\w+):before', cipher_css)
        values_raw = re.findall(r'9d0(\d+)', cipher_css)
        values = [int(v) - 1 for v in values_raw]
        
        if not keys or not values or len(keys) != len(values):
            return ""
        
        cipher_dict = dict(zip(keys, values))
        # Map value 10 back to '+'
        for k, v in cipher_dict.items():
            if v == 10:
                cipher_dict[k] = '+'
                break
        
        # Extract icon class names from phone element
        icon_spans = re.findall(r'class="icon-(\w+)"', soup_html)
        # Filter to only the phone icon spans (after telCntct)
        phone_section = re.search(r'telCntct(.*?)$', soup_html, re.DOTALL)
        if phone_section:
            icon_spans = re.findall(r'class="icon-(\w+)"', phone_section.group(1))
        
        # Decode
        phone = ''.join([str(cipher_dict.get(icon, '')) for icon in icon_spans])
        
        # Clean: should be 10 digits
        phone = re.sub(r'[^\d+]', '', phone)
        if phone.startswith('+91'):
            phone = phone[3:]
        if phone.startswith('0'):
            phone = phone[1:]
        
        return phone if len(phone) == 10 and phone[0] in '6789' else ""
    except Exception:
        return ""


def scrape_justdial(query: str, city: str, max_results: int = 50, headless: bool = True, proxy: str = None) -> List[Dict]:
    """Scrape JustDial with stealth, CSS cipher decoding, and retry."""
    results = []
    
    # JustDial search URL patterns
    search_urls = [
        f"https://www.justdial.com/{city}/{query.replace(' ', '-')}/nct-10208540",
        f"https://www.justdial.com/{city}/{query.replace(' ', '+')}",
    ]
    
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
                # Try each URL pattern
                loaded = False
                for search_url in search_urls:
                    try:
                        page.goto(search_url, wait_until="commit", timeout=60000)
                        page.wait_for_timeout(8000)
                        body = page.inner_text("body")
                        if "justdial" in body.lower() and len(body) > 1000:
                            loaded = True
                            break
                    except Exception:
                        continue

                if not loaded:
                    print(f"[JustDial] Could not load search page on attempt {attempt+1}")
                    browser.close()
                    continue

                html = page.content()
                text = page.inner_text("body")
                lines = [l.strip() for l in text.split("\n") if l.strip()]

                # Method 1: Decode CSS cipher phones
                cipher_phones = _decode_justdial_phone(html)
                if cipher_phones:
                    print(f"[JustDial] Decoded cipher phone: {cipher_phones}")

                # Method 2: Extract from data-contact attributes
                data_phones = re.findall(r'data-contact="(?:\+91)?(\d{10})"', html)
                tel_phones = re.findall(r'href="tel:(?:\+91)?(\d{10})"', html)

                # Method 3: Parse visible text for phone patterns
                phone_re = re.compile(r'(\d{5})\s?(\d{5})')

                seen = set()
                
                # Add cipher-decoded phone
                if cipher_phones and cipher_phones not in seen:
                    seen.add(cipher_phones)
                    # Find business name
                    name = ""
                    for line in lines[:10]:
                        if len(line) > 10 and not re.match(r'^\d', line):
                            name = line
                            break
                    results.append({
                        "business_name": name,
                        "phone": f"{cipher_phones[:5]} {cipher_phones[5:]}",
                        "address": city,
                        "rating": "",
                        "website": "",
                        "source": "justdial",
                        "city": city,
                        "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                    })

                # Add data-contact phones
                for raw in data_phones + tel_phones:
                    if raw not in seen and is_valid_mobile(raw):
                        seen.add(raw)
                        results.append({
                            "business_name": "",
                            "phone": f"{raw[:5]} {raw[5:]}",
                            "address": city,
                            "rating": "",
                            "website": "",
                            "source": "justdial",
                            "city": city,
                            "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        })

                # Parse visible text
                for i, line in enumerate(lines):
                    m = phone_re.search(line)
                    if m:
                        raw = f"{m.group(1)}{m.group(2)}"
                        if raw.startswith('0') and len(raw) == 11:
                            raw = raw[1:]
                        if len(raw) == 10 and raw[0] in '6789' and len(set(raw)) > 2 and raw[:5] != raw[5:] and raw not in seen:
                            seen.add(raw)
                            name = ""
                            for j in range(max(0, i-3), i):
                                if len(lines[j]) > 5 and not re.match(r'^\d', lines[j]):
                                    name = lines[j]
                                    break
                            results.append({
                                "business_name": name,
                                "phone": f"{raw[:5]} {raw[5:]}",
                                "address": city,
                                "rating": "",
                                "website": "",
                                "source": "justdial",
                                "city": city,
                                "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                            })

                results = results[:max_results]
                print(f"[JustDial] Found {len(results)} phone numbers")
                browser.close()
                return results

            except Exception as e:
                print(f"[JustDial] Attempt {attempt+1} failed: {str(e)[:80]}")
                browser.close()
                if attempt < max_retries - 1:
                    time.sleep(random.uniform(3, 6))

    return results
