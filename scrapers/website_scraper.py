import re
import httpx
from typing import List, Dict
from bs4 import BeautifulSoup
import time

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from phone_extractor import extract_all_phones
from config import get_random_ua, random_delay


CONTACT_PATHS = ["/contact", "/contact-us", "/about", "/about-us", "/contactus"]


def scrape_website(url: str, business_name: str = "", timeout: int = 10) -> Dict:
    """Scrape a single business website for phone numbers."""
    result = {"business_name": business_name, "phone": "", "address": "", "website": url, "source": "website"}
    headers = {"User-Agent": get_random_ua(), "Accept": "text/html,application/xhtml+xml"}
    
    phones_found = set()
    
    try:
        with httpx.Client(headers=headers, follow_redirects=True, timeout=timeout) as client:
            # Check main page
            resp = client.get(url)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "lxml")
                text = soup.get_text(separator=" ")
                phones_found.update(extract_all_phones(text, resp.text))
            
            # Check contact pages
            base = url.rstrip("/")
            for path in CONTACT_PATHS:
                try:
                    resp = client.get(f"{base}{path}")
                    if resp.status_code == 200:
                        soup = BeautifulSoup(resp.text, "lxml")
                        text = soup.get_text(separator=" ")
                        phones_found.update(extract_all_phones(text, resp.text))
                except Exception:
                    continue
    
    except Exception:
        pass
    
    if phones_found:
        result["phone"] = sorted(phones_found)[0]  # Take first valid phone
    
    return result


def scrape_websites(businesses: List[Dict], max_results: int = 50) -> List[Dict]:
    """Scrape multiple business websites for phone numbers."""
    results = []
    for biz in businesses[:max_results]:
        url = biz.get("website", "")
        if not url or not url.startswith("http"):
            continue
        result = scrape_website(url, biz.get("business_name", ""))
        if result["phone"]:
            results.append(result)
        random_delay(1, 3)
    print(f"[Websites] Found {len(results)} phone numbers from {len(businesses)} websites")
    return results
