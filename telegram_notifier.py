#!/usr/bin/env python3
"""
Telegram Auto-Notifier — watches DB for new leads and sends to Telegram.
Runs as a persistent background service. Deduplicates using last_notified_id.
"""
import os
import sys
import time
import json
import sqlite3
import urllib.request
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "leads.db")
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "notifier_state.json")
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "notifier.log")

TELEGRAM_TOKEN = "8940154740:AAHVq3Ai_AshzJBM3v1O8R4E6rcb4CJQl_E"
TELEGRAM_CHAT_ID = "8762957817"

POLL_INTERVAL = 60  # Check every 60 seconds


def log(msg):
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a") as f:
            f.write(line + "\n")
    except Exception:
        pass


def send_telegram(text):
    """Send a message to Telegram."""
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    data = json.dumps({
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return result.get("ok", False)
    except Exception as e:
        log(f"Telegram error: {str(e)[:100]}")
        return False


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"last_notified_id": 0}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


def format_lead_msg(lead):
    name = (lead.get("business_name") or "Unknown")[:60]
    phone = (lead.get("phone") or "").replace(" ", "").replace("-", "")
    city = lead.get("city") or ""
    address = lead.get("address") or ""
    website = lead.get("website") or ""
    source = lead.get("source") or ""
    rating = lead.get("rating") or ""

    msg = f"🎯 <b>New Lead!</b>\n\n"
    msg += f"📌 <b>{name}</b>\n"
    msg += f"📱 +91{phone}\n"
    if city:
        msg += f"📍 {city}\n"
    if address:
        msg += f"🏠 {address[:120]}\n"
    if website:
        msg += f"🌐 {website}\n"
    if rating:
        msg += f"⭐ {rating}\n"
    msg += f"🔍 Source: {source}\n"
    msg += f"💬 <a href='https://wa.me/91{phone}?text=Hi%20{name}%2C%20I%20am%20Yashas'>WhatsApp Yashas</a>"
    return msg


def get_new_leads(last_id):
    """Fetch leads with id > last_id that have a phone number."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM leads WHERE id > ? AND phone != '' AND phone IS NOT NULL ORDER BY id",
        (last_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def notify_loop():
    state = load_state()
    last_id = state.get("last_notified_id", 0)
    log(f"Notifier started. Last notified ID: {last_id}")
    log(f"Polling every {POLL_INTERVAL}s | Chat: {TELEGRAM_CHAT_ID}")

    # Send startup message
    send_telegram(
        f"🟢 <b>LeadFlow Notifier Online</b>\n\n"
        f"Monitoring for new leads...\n"
        f"Last known ID: {last_id}\n"
        f"Poll interval: {POLL_INTERVAL}s"
    )

    while True:
        try:
            new_leads = get_new_leads(last_id)
            if new_leads:
                log(f"Found {len(new_leads)} new lead(s)")
                batch_text = ""
                count = 0
                for lead in new_leads:
                    msg = format_lead_msg(lead)
                    batch_text += msg + "\n\n"
                    count += 1
                    last_id = lead["id"]
                    # Send in batches of 5 to avoid message length limits
                    if count % 5 == 0:
                        send_telegram(batch_text)
                        batch_text = ""
                        time.sleep(0.5)
                # Send remaining
                if batch_text.strip():
                    send_telegram(batch_text)

                state["last_notified_id"] = last_id
                save_state(state)
                log(f"Notified up to ID {last_id}")
            else:
                log(f"No new leads (checking ID > {last_id})")
        except Exception as e:
            log(f"Error in poll cycle: {str(e)[:150]}")

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Telegram Auto-Notifier for LeadFlow")
    parser.add_argument("--test", action="store_true", help="Send a test message and exit")
    parser.add_argument("--send-all", action="store_true", help="Send all leads to Telegram now")
    parser.add_argument("--poll-interval", type=int, default=POLL_INTERVAL, help="Poll interval in seconds")
    args = parser.parse_args()

    if args.test:
        log("Sending test message...")
        ok = send_telegram("🧪 <b>Test Message</b>\n\nLeadFlow Telegram notifier is working!")
        print(f"Test send: {'SUCCESS' if ok else 'FAILED'}")

    elif args.send_all:
        # Import and run the existing send_all logic
        from send_all_telegram import main as send_all_main
        send_all_main()

    else:
        POLL_INTERVAL = args.poll_interval
        notify_loop()
