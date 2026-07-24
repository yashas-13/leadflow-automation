#!/usr/bin/env python3
"""
Auto Scraper v2 — Rotates cities across hourly runs to prevent timeout.
Sends each new lead to Telegram. Deduplicates by phone number.
"""
import sys
import os
import time
import json
import re
import traceback
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from lead_db import (
    add_lead, get_stats, get_conn, init_db
)
from phone_extractor import is_valid_mobile

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "auto_scraper.log")
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "scraper_state.json")
TELEGRAM_TOKEN = "8940154740:AAHVq3Ai_AshzJBM3v1O8R4E6rcb4CJQl_E"
TELEGRAM_CHAT_ID = "8762957817"

ALL_CITIES = ["Delhi", "Mumbai", "Bangalore", "Chennai", "Pune", "Jaipur", "Ahmedabad", "Hyderabad"]
QUERIES = [
    "ayurvedic manufacturers",
    "herbal product manufacturers",
    "ayurvedic medicine suppliers",
    "natural product manufacturers",
]
CITIES_PER_RUN = 3  # Only scrape 3 cities per hourly cron run


def log(msg):
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs"), exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    try:
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")
    except Exception:
        pass


def send_telegram(text):
    """Send a message to Telegram."""
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        data = json.dumps({"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML"}).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            if result.get("ok"):
                log("Telegram: sent OK")
            else:
                log(f"Telegram error: {result}")
    except Exception as e:
        log(f"Telegram send failed: {str(e)[:100]}")


def send_lead_to_telegram(lead):
    """Send a single lead detail to Telegram."""
    name = lead.get("business_name", "Unknown") or "Unknown"
    phone = lead.get("phone", "").replace(" ", "").replace("-", "")
    city = lead.get("city", "")
    source = lead.get("source", "")
    address = lead.get("address", "")
    website = lead.get("website", "")

    msg = (
        f"🎯 <b>New Lead Found!</b>\n\n"
        f"📌 <b>{name}</b>\n"
        f"📱 +91{phone}\n"
    )
    if city:
        msg += f"📍 {city}\n"
    if address:
        msg += f"🏠 {address[:100]}\n"
    if website:
        msg += f"🌐 {website}\n"
    msg += f"🔍 Source: {source}\n"
    msg += f"💬 <a href='https://wa.me/91{phone}'>Open WhatsApp</a>"

    send_telegram(msg)


def send_summary_to_telegram(total_new, elapsed, stats, cities_scraped):
    """Send a summary message after scraping completes."""
    msg = (
        f"✅ <b>Scraper Complete</b>\n\n"
        f"🏙 Cities: {', '.join(cities_scraped)}\n"
        f"➕ New leads: {total_new}\n"
        f"📊 Total in DB: {stats['total']}\n"
        f"📱 With phone: {stats['with_phone']}\n"
        f"⏱ Time: {elapsed:.0f}s\n"
        f"🕐 Run at: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    )
    send_telegram(msg)


def load_state():
    """Load scraper rotation state."""
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"city_index": 0, "last_run": None, "runs_count": 0, "leads_this_session": 0}


def save_state(state):
    """Save scraper rotation state."""
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs"), exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2)


def get_cities_for_this_run():
    """Get the next batch of cities to scrape using round-robin rotation."""
    state = load_state()
    start_idx = state.get("city_index", 0) % len(ALL_CITIES)
    cities = []
    for i in range(CITIES_PER_RUN):
        idx = (start_idx + i) % len(ALL_CITIES)
        cities.append(ALL_CITIES[idx])
    # Advance the index for next run
    state["city_index"] = (start_idx + CITIES_PER_RUN) % len(ALL_CITIES)
    state["last_run"] = datetime.now().isoformat()
    state["runs_count"] = state.get("runs_count", 0) + 1
    save_state(state)
    return cities


def get_existing_phones():
    """Get all existing phone numbers from DB for dedup."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT phone FROM leads WHERE phone != '' AND phone IS NOT NULL"
        ).fetchall()
        return {r["phone"].replace(" ", "").replace("-", "") for r in rows}


def normalize_phone(raw):
    """Normalize a phone number to 10 digits."""
    digits = re.sub(r'[^\d]', '', raw)
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if len(digits) == 10 and digits[0] in "6789" and is_valid_mobile(digits):
        return digits
    return None


def save_lead(lead, source_tag, existing_phones):
    """Save a lead to DB if it's new. Returns True if saved."""
    phone = normalize_phone(lead.get("phone", ""))
    if not phone:
        return False
    if phone in existing_phones:
        return False

    formatted = f"{phone[:5]} {phone[5:]}"
    lid = add_lead({
        "business_name": lead.get("business_name", ""),
        "phone": formatted,
        "address": lead.get("address", ""),
        "city": lead.get("city", ""),
        "rating": lead.get("rating", ""),
        "source": source_tag,
        "website": lead.get("website", ""),
    })
    if lid and lid > 0:
        existing_phones.add(phone)
        return True
    return False


def run_maps_scraper(query, city, max_results=50):
    try:
        from scrapers.maps_scraper import scrape_maps
        return scrape_maps(query, city, max_results, headless=True, proxy=None)
    except Exception as e:
        log(f"  Maps error: {str(e)[:100]}")
        return []


def run_indiamart_scraper(query, city, max_results=50):
    try:
        from scrapers.indiamart_scraper import scrape_indiamart
        return scrape_indiamart(query, city, max_results, headless=True, proxy=None)
    except Exception as e:
        log(f"  IndiaMart error: {str(e)[:100]}")
        return []


def run_website_scraper(leads_with_urls, max_results=20):
    try:
        from scrapers.website_scraper import scrape_websites
        return scrape_websites(leads_with_urls, max_results)
    except Exception as e:
        log(f"  Website error: {str(e)[:100]}")
        return []


def scrape_city(city, queries=None, existing_phones=None):
    """Scrape a single city across all queries. Returns count of new leads."""
    if queries is None:
        queries = QUERIES

    total_new = 0
    all_results = []

    for query in queries:
        log(f"  Query: {query} in {city}")

        # Google Maps
        maps_results = run_maps_scraper(query, city, 50)
        log(f"    Maps: {len(maps_results)} results")
        all_results.extend(maps_results)
        time.sleep(2)

        # IndiaMart
        im_results = run_indiamart_scraper(query, city, 50)
        log(f"    IndiaMart: {len(im_results)} results")
        all_results.extend(im_results)
        time.sleep(2)

    # Website scraper for leads with URLs
    websites_to_check = [r for r in all_results if r.get("website")]
    if websites_to_check:
        web_results = run_website_scraper(websites_to_check, 20)
        log(f"    Websites: {len(web_results)} additional phones")
        all_results.extend(web_results)

    # Deduplicate within this batch
    seen = set()
    deduped = []
    for r in all_results:
        p = r.get("phone", "").replace(" ", "").replace("-", "")
        if p and p not in seen:
            seen.add(p)
            deduped.append(r)
    log(f"  Total unique from scrapers: {len(deduped)}")

    # Save to DB
    for lead in deduped:
        src = lead.get("source", "auto")
        if save_lead(lead, src, existing_phones):
            total_new += 1
            send_lead_to_telegram(lead)
            time.sleep(0.5)

    return total_new


def main():
    init_db()
    log("=" * 60)
    log("AUTO SCRAPER v2 STARTED")
    log("=" * 60)

    cities = get_cities_for_this_run()
    log(f"Cities this run: {', '.join(cities)}")

    send_telegram(f"🔄 <b>Scraper started</b> — scanning: {', '.join(cities)}")

    start = time.time()
    existing_phones = get_existing_phones()
    log(f"Existing leads with phones: {len(existing_phones)}")

    total_new = 0
    for city in cities:
        log(f"\nScraping {city}...")
        try:
            new = scrape_city(city, existing_phones=existing_phones)
            total_new += new
            log(f"  {city}: {new} new leads saved")
            time.sleep(3)
        except Exception as e:
            log(f"  {city} ERROR: {str(e)[:100]}")
            log(traceback.format_exc())

    elapsed = time.time() - start
    stats = get_stats()

    log(f"\n{'=' * 60}")
    log(f"COMPLETED in {elapsed:.0f}s")
    log(f"New leads added: {total_new}")
    log(f"Total in DB: {stats['total']}")
    log(f"With phone: {stats['with_phone']}")
    log(f"{'=' * 60}")

    send_summary_to_telegram(total_new, elapsed, stats, cities)


if __name__ == "__main__":
    main()
