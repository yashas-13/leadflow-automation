import csv
import json
import os
from datetime import datetime
from typing import List, Dict


def deduplicate_results(results: List[Dict]) -> List[Dict]:
    """Deduplicate results by normalized phone number, keeping first occurrence."""
    seen_phones = set()
    deduped = []
    for r in results:
        phone = r.get("phone", "").replace(" ", "").replace("-", "")
        if phone and phone not in seen_phones:
            seen_phones.add(phone)
            deduped.append(r)
        elif not phone:
            deduped.append(r)
    return deduped


def export_csv(results: List[Dict], filepath: str) -> str:
    """Export results to CSV."""
    if not results:
        return filepath
    fieldnames = ["business_name", "phone", "address", "rating", "website", "source", "city", "scraped_at"]
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)
    return filepath


def export_json(results: List[Dict], filepath: str) -> str:
    """Export results to JSON."""
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    return filepath


def generate_filename(query: str, extension: str) -> str:
    """Generate timestamped filename."""
    safe_query = query.replace(" ", "_")[:30]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"results_{safe_query}_{timestamp}.{extension}"


def export_results(results: List[Dict], query: str, output_dir: str = "output") -> Dict[str, str]:
    """Export results to both CSV and JSON, returns file paths."""
    os.makedirs(output_dir, exist_ok=True)
    
    deduped = deduplicate_results(results)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_query = query.replace(" ", "_")[:30]
    
    csv_path = os.path.join(output_dir, f"results_{safe_query}_{timestamp}.csv")
    json_path = os.path.join(output_dir, f"results_{safe_query}_{timestamp}.json")
    
    export_csv(deduped, csv_path)
    export_json(deduped, json_path)
    
    return {"csv": csv_path, "json": json_path, "total": len(deduped)}
