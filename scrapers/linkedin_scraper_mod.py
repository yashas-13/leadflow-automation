import asyncio
import time
import re
from typing import List, Dict

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from phone_extractor import is_valid_mobile


def scrape_linkedin_companies(query: str, city: str, max_results: int = 20, 
                               headless: bool = True, proxy: str = None,
                               linkedin_email: str = None, linkedin_password: str = None) -> List[Dict]:
    """
    Scrape LinkedIn company pages for phone numbers.
    
    Requires LinkedIn credentials (set via linkedin_email/linkedin_password args
    or LINKEDIN_EMAIL/LINKEDIN_PASSWORD env vars).
    
    This searches LinkedIn for companies matching the query and extracts
    phone numbers from their company pages.
    """
    results = []
    
    try:
        from linkedin_scraper import BrowserManager, CompanyScraper, login_with_credentials
        from linkedin_scraper.callbacks import ConsoleCallback
    except ImportError:
        print("[LinkedIn] linkedin_scraper not installed")
        return results
    
    email = linkedin_email or os.environ.get("LINKEDIN_EMAIL", "")
    password = linkedin_password or os.environ.get("LINKEDIN_PASSWORD", "")
    
    if not email or not password:
        print("[LinkedIn] No credentials found. Set LINKEDIN_EMAIL and LINKEDIN_PASSWORD env vars.")
        print("[LinkedIn] Skipping LinkedIn scraping.")
        return results
    
    async def _scrape():
        res = []
        try:
            async with BrowserManager(headless=headless) as browser:
                # Login
                await login_with_credentials(browser.page, email, password)
                print("[LinkedIn] Logged in successfully")
                
                # Search for companies
                search_url = f"https://www.linkedin.com/search/results/companies/?keywords={query.replace(' ', '%20')}%20{city}"
                await browser.page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
                await browser.page.wait_for_timeout(5000)
                
                # Get company links from search results
                company_links = await browser.page.eval_on_selector_all(
                    'a[href*="/company/"]',
                    'els => els.map(e => e.href).filter(h => h.includes("/company/"))'
                )
                
                # Deduplicate and limit
                seen_urls = set()
                unique_links = []
                for link in company_links:
                    clean = link.split("?")[0].rstrip("/")
                    if clean not in seen_urls and "/company/" in clean:
                        seen_urls.add(clean)
                        unique_links.append(clean)
                
                print(f"[LinkedIn] Found {len(unique_links)} company pages")
                
                # Scrape each company
                callback = ConsoleCallback()
                scraper = CompanyScraper(browser.page, callback)
                
                for company_url in unique_links[:max_results]:
                    try:
                        company = await scraper.scrape(company_url)
                        phone = company.phone or ""
                        
                        # Validate phone
                        phone_digits = re.sub(r'[^\d]', '', phone)
                        if phone_digits.startswith('91') and len(phone_digits) == 12:
                            phone_digits = phone_digits[2:]
                        if len(phone_digits) == 10 and is_valid_mobile(phone_digits):
                            phone = f"{phone_digits[:5]} {phone_digits[5:]}"
                        else:
                            phone = ""
                        
                        if phone or company.website:
                            res.append({
                                "business_name": company.name or "",
                                "phone": phone,
                                "address": company.headquarters or city,
                                "rating": "",
                                "website": company.website or "",
                                "source": "linkedin",
                                "city": city,
                                "scraped_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                            })
                        
                        await browser.page.wait_for_timeout(2000)
                        
                    except Exception as e:
                        print(f"[LinkedIn] Error scraping {company_url}: {str(e)[:60]}")
                        continue
                
        except Exception as e:
            print(f"[LinkedIn] Error: {str(e)[:100]}")
        
        return res
    
    try:
        results = asyncio.run(_scrape())
    except Exception as e:
        print(f"[LinkedIn] Async error: {str(e)[:100]}")
    
    print(f"[LinkedIn] Found {len(results)} phone numbers")
    return results
