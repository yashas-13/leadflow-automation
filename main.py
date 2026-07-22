#!/usr/bin/env python3
"""Phone Number Scraper — CLI Entry Point"""
import argparse
import time
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scrapers import (
    scrape_maps, scrape_websites, scrape_justdial,
    scrape_indiamart, scrape_tradeindia, scrape_linkedin_companies
)
from exporter import export_results, deduplicate_results
from config import DEFAULT_CITY


def run_scrape(query, city, sources, max_results, headless, proxy=None,
               linkedin_email=None, linkedin_password=None):
    """Run the scraper pipeline and return results."""
    source_list = [s.strip() for s in sources.split(",")]
    all_results = []
    start_time = time.time()

    for source in source_list:
        print(f"\n--- Scraping {source.upper()} ---")
        try:
            if source == "maps":
                results = scrape_maps(query, city, max_results, headless, proxy)
            elif source == "website":
                websites_with_url = [r for r in all_results if r.get("website")]
                results = scrape_websites(websites_with_url, max_results=20) if websites_with_url else []
            elif source == "justdial":
                results = scrape_justdial(query, city, max_results, headless, proxy)
            elif source == "indiamart":
                results = scrape_indiamart(query, city, max_results, headless, proxy)
            elif source == "tradeindia":
                results = scrape_tradeindia(query, city, max_results, headless, proxy)
            elif source == "linkedin":
                results = scrape_linkedin_companies(
                    query, city, max_results, headless, proxy,
                    linkedin_email, linkedin_password
                )
            else:
                print(f"Unknown source: {source}")
                continue
            all_results.extend(results)
        except Exception as e:
            print(f"[{source.upper()}] Error: {str(e)[:100]}")

    deduped = deduplicate_results(all_results)
    elapsed = time.time() - start_time
    output = export_results(deduped, query)

    print(f"\n{'='*60}")
    print(f"SCRAPING COMPLETE")
    print(f"{'='*60}")
    print(f"Query:          {query}")
    print(f"City:           {city}")
    print(f"Sources:        {sources}")
    print(f"Total found:    {len(all_results)}")
    print(f"After dedup:    {len(deduped)}")
    print(f"Time elapsed:   {elapsed:.1f}s")
    print(f"CSV exported:   {output['csv']}")
    print(f"JSON exported:  {output['json']}")
    print(f"{'='*60}")

    print(f"\nPHONE NUMBERS FOUND:")
    print(f"{'-'*60}")
    for i, r in enumerate(deduped, 1):
        phone = r.get("phone", "N/A")
        name = r.get("business_name", "Unknown")[:40]
        src = r.get("source", "")
        print(f"  {i:3d}. {phone}  |  {name}  |  [{src}]")
    print(f"{'-'*60}")

    return deduped, output


def main():
    parser = argparse.ArgumentParser(description="Phone Number Scraper for Indian Businesses")
    parser.add_argument("--query", "-q", default="ayurvedic manufacturers")
    parser.add_argument("--city", "-c", default=DEFAULT_CITY)
    parser.add_argument("--sources", "-s", default="maps",
                        help="Comma-separated: maps,justdial,indiamart,tradeindia,linkedin,website")
    parser.add_argument("--max-results", "-m", type=int, default=100)
    parser.add_argument("--headless", action="store_true", default=True)
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--proxy", "-p", default=None)
    parser.add_argument("--linkedin-email", default=None)
    parser.add_argument("--linkedin-password", default=None)

    args = parser.parse_args()
    headless = not args.headed

    run_scrape(args.query, args.city, args.sources, args.max_results, headless,
               args.proxy, args.linkedin_email, args.linkedin_password)


if __name__ == "__main__":
    main()
