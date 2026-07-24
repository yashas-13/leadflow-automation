#!/usr/bin/env python3
"""
Send all leads from DB to Telegram in batches.
Telegram rate limit: ~30 msg/sec for bots. We send with delay to be safe.
"""
import sys, os, json, time, urllib.request, sqlite3

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "leads.db")
TELEGRAM_TOKEN = "8940154740:AAHVq3Ai_AshzJBM3v1O8R4E6rcb4CJQl_E"
TELEGRAM_CHAT_ID = "8762957817"

BATCH_SIZE = 5  # Send 5 leads per message to reduce API calls


def send_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    data = json.dumps({"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result.get("ok", False)
    except Exception as e:
        print(f"  Telegram error: {str(e)[:100]}")
        return False


def format_lead(lead, index):
    name = (lead[1] or "Unknown")[:60]
    phone = (lead[2] or "").replace(" ", "").replace("-", "")
    city = lead[6] or "N/A"
    source = lead[10] or "N/A"
    website = lead[5] or ""
    
    msg = f"<b>{index}. {name}</b>\n"
    msg += f"   +91{phone}\n"
    msg += f"   {city} | {source}\n"
    if website:
        msg += f"   <a href='{website}'>Website</a>\n"
    msg += f"   <a href='https://wa.me/91{phone}'>WhatsApp</a>"
    return msg


def main():
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT id, business_name, phone, phone_2, email, website, address, city, state, rating, source, source_url, stage, scraped_at FROM leads WHERE phone != '' AND phone IS NOT NULL ORDER BY id"
    ).fetchall()
    conn.close()

    total = len(rows)
    print(f"Total leads with phone: {total}")

    # Send header
    header = (
        f"<b>📋 LeadFlow — All Leads Export</b>\n\n"
        f"<b>Total leads:</b> {total}\n"
        f"<b>Sources:</b> Google Maps, IndiaMart, Website\n"
        f"<b>Generated:</b> {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        f"Sending in batches of {BATCH_SIZE}..."
    )
    send_telegram(header)
    time.sleep(1)

    # Send in batches
    sent = 0
    failed = 0
    for i in range(0, total, BATCH_SIZE):
        batch = rows[i:i+BATCH_SIZE]
        lines = []
        for j, lead in enumerate(batch, start=i+1):
            lines.append(format_lead(lead, j))
        
        batch_msg = "\n\n".join(lines)
        
        if send_telegram(batch_msg):
            sent += len(batch)
            print(f"  Sent {sent}/{total} leads")
        else:
            failed += len(batch)
            print(f"  FAILED batch starting at {i+1}")
        
        time.sleep(0.5)  # Rate limit

    # Send summary
    summary = (
        f"<b>✅ Export Complete</b>\n\n"
        f"Sent: {sent}/{total}\n"
        f"Failed: {failed}\n"
        f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}"
    )
    send_telegram(summary)
    print(f"\nDone! Sent {sent}, failed {failed}")


if __name__ == "__main__":
    main()
