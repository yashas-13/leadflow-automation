#!/usr/bin/env python3
"""
LeadFlow Telegram Bot — Handles messages, auto follow-ups, conversion tracking.
Uses raw Telegram Bot API (no extra dependencies).
"""
import os
import sys
import json
import time
import sqlite3
import urllib.request
import urllib.parse
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.chdir(os.path.dirname(os.path.abspath(__file__)))

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "leads.db")
STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "bot_state.json")
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "bot.log")

TELEGRAM_TOKEN = "8940154740:AAHVq3Ai_AshzJBM3v1O8R4E6rcb4CJQl_E"
TELEGRAM_CHAT_ID = "8762957817"
BOT_NAME = "LeadFlow Bot"
POLL_INTERVAL = 2
FOLLOWUP_INTERVAL_HOURS = 24

# ─── COLD MESSAGE TEMPLATES ──────────────────────────────────
COLD_TEMPLATES = {
    "default": (
        "Hi {name},\n\n"
        "I am Yashas. I came across your business and wanted to connect. "
        "We help businesses like yours grow with the right digital solutions. "
        "Would love to chat for 5 minutes — when works for you?"
    ),
    "intro": (
        "Hi {name},\n\n"
        "I'm Yashas. I noticed your amazing work in {city}. "
        "I'd love to discuss how we can collaborate. "
        "Are you available for a quick call today?"
    ),
    "offer": (
        "Hi {name},\n\n"
        "I am Yashas from LeadFlow. We're working with top businesses in {city} "
        "and I think you'd be a great fit. "
        "Can I share a quick 2-min overview? No obligations."
    ),
    "followup": (
        "Hi {name},\n\n"
        "Just following up from my last message. "
        "I'm Yashas — would love to connect whenever you're free. "
        "Have a great day!"
    ),
    "referral": (
        "Hi {name},\n\n"
        "A mutual connection suggested I reach out to you. "
        "I am Yashas, and we help businesses in {city} scale. "
        "Would a quick 5-min chat work for you?"
    ),
}

SELF_NAME = "Yashas"
SELF_PHONE = ""  # optional: your WhatsApp number

# ─── HELPERS ──────────────────────────────────────────────────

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


def api_call(method, data=None, timeout=15):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/{method}"
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"} if body else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        log(f"API error ({method}): {str(e)[:80]}")
        return {"ok": False}


def send_msg(chat_id, text, parse_mode="HTML", reply_markup=None):
    data = {"chat_id": chat_id, "text": text, "parse_mode": parse_mode, "disable_web_page_preview": True}
    if reply_markup:
        data["reply_markup"] = reply_markup
    return api_call("sendMessage", data)


def build_wa_link(phone, template_key="default", lead=None):
    """Build a WhatsApp wa.me link with pre-filled cold message."""
    digits = phone.replace(" ", "").replace("-", "").replace("+91", "")
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    if not digits or len(digits) != 10:
        return None

    tmpl = COLD_TEMPLATES.get(template_key, COLD_TEMPLATES["default"])
    name = (lead.get("business_name") or "there").split(",")[0].strip()[:30] if lead else "there"
    city = lead.get("city") or "your area" if lead else "your area"

    msg = tmpl.format(name=name, city=city)
    encoded = urllib.parse.quote(msg)
    return f"https://wa.me/91{digits}?text={encoded}"


def send_cold_whatsapp(chat_id, lead, template_key="default"):
    """Send a cold WhatsApp message link to the Telegram chat."""
    name = (lead.get("business_name") or "Unknown")[:40]
    phone = (lead.get("phone") or "").replace(" ", "")
    lid = lead.get("id", "?")
    city = lead.get("city") or ""
    wa_link = build_wa_link(phone, template_key, lead)

    if not wa_link:
        send_msg(chat_id, f"❌ Invalid phone for lead #{lid}")
        return

    # Log activity
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_conn()
    conn.execute(
        "INSERT INTO activities (lead_id, action, details, created_at) VALUES (?,?,?,?)",
        (lid, "cold_whatsapp", f"Cold message ({template_key}) prepared", now)
    )
    conn.execute("UPDATE leads SET last_contacted=?, stage=CASE WHEN stage='new' THEN 'contacted' ELSE stage END, updated_at=? WHERE id=?",
                 (now, now, lid))
    conn.commit()
    conn.close()

    msg = (
        f"📱 <b>WhatsApp Cold Message</b>\n\n"
        f"📌 <b>{name}</b> (#{lid})\n"
        f"📱 +91{phone}\n"
        f"📍 {city}\n"
        f"📝 Template: <b>{template_key}</b>\n\n"
        f"Tap below to open WhatsApp and send:"
    )

    kb = {
        "inline_keyboard": [
            [{"text": "💬 Open WhatsApp & Send", "url": wa_link}],
            [
                {"text": "📨 Default", "callback_data": f"cwa_{lid}_default"},
                {"text": "🤝 Intro", "callback_data": f"cwa_{lid}_intro"},
                {"text": "🎁 Offer", "callback_data": f"cwa_{lid}_offer"},
            ],
            [
                {"text": "🔄 Follow-up", "callback_data": f"cwa_{lid}_followup"},
                {"text": "👥 Referral", "callback_data": f"cwa_{lid}_referral"},
            ],
        ]
    }
    send_msg(chat_id, msg, reply_markup=kb)


def handle_wa_batch(chat_id, template_key="default"):
    """Send cold WhatsApp links for all leads needing follow-up."""
    leads = get_leads_needing_followup(12)
    if not leads:
        send_msg(chat_id, "✅ No leads need WhatsApp outreach right now!")
        return
    for lead in leads[:8]:
        send_cold_whatsapp(chat_id, lead, template_key)
        time.sleep(0.3)
    if len(leads) > 8:
        send_msg(chat_id, f"📋 {len(leads) - 8} more leads available. Use /cold to see all.")


def get_conn():

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def get_db_stats():
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    with_phone = conn.execute("SELECT COUNT(*) FROM leads WHERE phone != '' AND phone IS NOT NULL").fetchone()[0]
    stages = {}
    for row in conn.execute("SELECT stage, COUNT(*) as cnt FROM leads GROUP BY stage"):
        stages[row["stage"]] = row["cnt"]
    recent = conn.execute(
        "SELECT COUNT(*) FROM leads WHERE scraped_at >= date('now', '-24 hours')"
    ).fetchone()[0]
    conn.close()
    return {"total": total, "with_phone": with_phone, "stages": stages, "recent_24h": recent}


def find_lead_by_phone(phone):
    digits = phone.replace(" ", "").replace("-", "").replace("+91", "").replace("91", "")
    if len(digits) > 10:
        digits = digits[-10:]
    conn = get_conn()
    lead = conn.execute("SELECT * FROM leads WHERE phone LIKE ?", (f"%{digits}%",)).fetchone()
    conn.close()
    return dict(lead) if lead else None


def search_leads_local(query, limit=10):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM leads WHERE (business_name LIKE ? OR phone LIKE ? OR city LIKE ?) AND phone != '' ORDER BY id DESC LIMIT ?",
        (f"%{query}%", f"%{query}%", f"%{query}%", limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_lead_stage(lead_id, new_stage):
    valid_stages = ["new", "contacted", "qualified", "proposal", "negotiation", "closed_won", "closed_lost", "junk"]
    if new_stage not in valid_stages:
        return False
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_conn()
    conn.execute("UPDATE leads SET stage=?, updated_at=? WHERE id=?", (new_stage, now, lead_id))
    conn.execute(
        "INSERT INTO activities (lead_id, action, details, created_at) VALUES (?,?,?,?)",
        (lead_id, "stage_change", f"Stage changed to {new_stage}", now)
    )
    conn.commit()
    conn.close()
    return True


def update_lead_priority(lead_id, priority):
    conn = get_conn()
    conn.execute("UPDATE leads SET priority=?, updated_at=? WHERE id=?",
                 (priority, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), lead_id))
    conn.commit()
    conn.close()


def add_note(lead_id, note):
    now = datetime.now().strftime("%Y-%m-%d %d %H:%M:%S")
    conn = get_conn()
    conn.execute(
        "INSERT INTO activities (lead_id, action, details, created_at) VALUES (?,?,?,?)",
        (lead_id, "note", note, now)
    )
    conn.commit()
    conn.close()


def get_leads_needing_followup(hours=24):
    cutoff = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_conn()
    rows = conn.execute(
        """SELECT * FROM leads 
           WHERE stage NOT IN ('closed_won','closed_lost','junk') 
           AND phone != '' 
           AND (last_contacted IS NULL OR last_contacted = '' OR last_contacted < ?)
           ORDER BY priority DESC, id DESC LIMIT 10""",
        (cutoff,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_contacted(lead_id):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    next_fu = (datetime.now() + timedelta(hours=FOLLOWUP_INTERVAL_HOURS)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_conn()
    conn.execute("UPDATE leads SET last_contacted=?, next_followup=?, updated_at=? WHERE id=?",
                 (now, next_fu, now, lead_id))
    conn.execute(
        "INSERT INTO activities (lead_id, action, details, created_at) VALUES (?,?,?,?)",
        (lead_id, "contacted", "Marked as contacted via Telegram", now)
    )
    conn.commit()
    conn.close()


# ─── COMMAND HANDLERS ─────────────────────────────────────────

def handle_start(chat_id):
    send_msg(chat_id, (
        f"👋 <b>Welcome to LeadFlow Bot!</b>\n\n"
        f"Your AI-powered lead management assistant.\n\n"
        f"<b>Commands:</b>\n"
        f"/stats — Dashboard overview\n"
        f"/leads — List recent leads\n"
        f"/search &lt;query&gt; — Search leads\n"
        f"/lead &lt;phone&gt; — Get lead details\n"
        f"/stage &lt;id&gt; &lt;stage&gt; — Update lead stage\n"
        f"/priority &lt;id&gt; &lt;1-5&gt; — Set lead priority\n"
        f"/followups — Leads needing follow-up\n"
        f"/convert &lt;id&gt; — Mark as converted (closed_won)\n"
        f"/lost &lt;id&gt; — Mark as lost (closed_lost)\n"
        f"/note &lt;id&gt; &lt;text&gt; — Add note to lead\n"
        f"/sources — Leads by source\n"
        f"/stages — Leads by stage\n"
        f"/send &lt;phone&gt; — WhatsApp cold message\n"
        f"/send — Batch cold messages\n"
        f"/cold — All leads cold outreach\n"
        f"/templates — View message templates\n"
        f"/blast — Cold blast to all leads\n"
        f"/help — Show this help\n\n"
        f"<b>Auto Features:</b>\n"
        f"• New leads are auto-sent here\n"
        f"• Daily follow-up reminders\n"
        f"• Conversion tracking"
    ))


def handle_help(chat_id):
    handle_start(chat_id)


def handle_stats(chat_id):
    s = get_db_stats()
    stage_lines = "\n".join(f"  • {k.replace('_',' ').title()}: {v}" for k, v in sorted(s["stages"].items()))
    send_msg(chat_id, (
        f"📊 <b>LeadFlow Dashboard</b>\n\n"
        f"📌 Total leads: <b>{s['total']}</b>\n"
        f"📱 With phone: <b>{s['with_phone']}</b>\n"
        f"🆕 Last 24h: <b>{s['recent_24h']}</b>\n\n"
        f"<b>Pipeline:</b>\n{stage_lines}\n\n"
        f"🕐 {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    ))


def handle_leads(chat_id):
    leads = search_leads_local("", limit=10)
    if not leads:
        send_msg(chat_id, "📭 No leads found.")
        return
    lines = []
    for lead in leads:
        name = (lead.get("business_name") or "Unknown")[:35]
        phone = (lead.get("phone") or "").replace(" ", "")
        stage = lead.get("stage", "new")
        lid = lead.get("id", "?")
        lines.append(f"<b>{lid}.</b> {name}\n    📱 +91{phone} | 📊 {stage.title()}")
    send_msg(chat_id, f"📋 <b>Recent Leads ({len(leads)})</b>\n\n" + "\n\n".join(lines))


def handle_search(chat_id, query):
    if not query:
        send_msg(chat_id, "Usage: /search <name, phone, or city>")
        return
    leads = search_leads_local(query, limit=10)
    if not leads:
        send_msg(chat_id, f"🔍 No leads found for '<b>{query}</b>'")
        return
    lines = []
    for lead in leads:
        name = (lead.get("business_name") or "Unknown")[:35]
        phone = (lead.get("phone") or "").replace(" ", "")
        city = lead.get("city") or ""
        lid = lead.get("id", "?")
        lines.append(f"<b>{lid}.</b> {name}\n    📱 +91{phone} | 📍 {city}")
    send_msg(chat_id, f"🔍 <b>Search: '{query}' ({len(leads)})</b>\n\n" + "\n\n".join(lines))


def handle_lead_detail(chat_id, phone):
    if not phone:
        send_msg(chat_id, "Usage: /lead <phone number>")
        return
    lead = find_lead_by_phone(phone)
    if not lead:
        send_msg(chat_id, f"❌ No lead found for phone: {phone}")
        return
    name = lead.get("business_name") or "Unknown"
    p = (lead.get("phone") or "").replace(" ", "")
    city = lead.get("city") or ""
    address = lead.get("address") or ""
    source = lead.get("source") or ""
    stage = lead.get("stage") or "new"
    website = lead.get("website") or ""
    rating = lead.get("rating") or ""
    priority = lead.get("priority") or 0
    lid = lead.get("id", "?")
    last_contacted = lead.get("last_contacted") or "Never"
    scraped = lead.get("scraped_at") or ""

    # Get recent activities
    conn = get_conn()
    activities = conn.execute(
        "SELECT action, details, created_at FROM activities WHERE lead_id=? ORDER BY id DESC LIMIT 5",
        (lid,)
    ).fetchall()
    conn.close()

    act_lines = ""
    for act in activities:
        act_lines += f"  • [{act['created_at'][:10]}] <b>{act['action']}</b>: {act['details'][:80]}\n"

    priority_emoji = ["⬜", "🔵", "🟢", "🟡", "🟠", "🔴"][min(priority, 5)]
    msg = (
        f"👤 <b>{name}</b> (ID: {lid})\n\n"
        f"📱 +91{p}\n"
        f"📍 {city}\n"
    )
    if address:
        msg += f"🏠 {address[:120]}\n"
    if website:
        msg += f"🌐 {website}\n"
    if rating:
        msg += f"⭐ {rating}\n"
    msg += (
        f"\n📊 Stage: <b>{stage.replace('_',' ').title()}</b>\n"
        f"{priority_emoji} Priority: {priority}/5\n"
        f"🔍 Source: {source}\n"
        f"📅 Scraped: {scraped[:10] if scraped else 'N/A'}\n"
        f"📞 Last contacted: {last_contacted[:10] if last_contacted != 'Never' else 'Never'}\n"
    )
    if act_lines:
        msg += f"\n📝 <b>Activity:</b>\n{act_lines}"
    wa_link = build_wa_link(p, "default", lead)
    if wa_link:
        msg += f"\n💬 <a href='{wa_link}'>WhatsApp Yashas</a>"

    # Inline buttons
    kb = {
        "inline_keyboard": [
            [
                {"text": "✅ Qualified", "callback_data": f"stage_{lid}_qualified"},
                {"text": "📨 Proposal", "callback_data": f"stage_{lid}_proposal"},
            ],
            [
                {"text": "🤝 Negotiation", "callback_data": f"stage_{lid}_negotiation"},
                {"text": "🏆 Won", "callback_data": f"stage_{lid}_closed_won"},
            ],
            [
                {"text": "❌ Lost", "callback_data": f"stage_{lid}_closed_lost"},
                {"text": "🗑 Junk", "callback_data": f"stage_{lid}_junk"},
            ],
            [
                {"text": "📱 Send Cold WA", "callback_data": f"cwa_{lid}_default"},
                {"text": "🤝 Intro WA", "callback_data": f"cwa_{lid}_intro"},
            ],
            [
                {"text": "⭐ Priority 3", "callback_data": f"priority_{lid}_3"},
                {"text": "🔴 Priority 5", "callback_data": f"priority_{lid}_5"},
            ],
        ]
    }
    send_msg(chat_id, msg, reply_markup=kb)


def handle_stage(chat_id, args):
    parts = args.strip().split(None, 1)
    if len(parts) < 2:
        send_msg(chat_id, "Usage: /stage <lead_id> <new_stage>\nStages: new, contacted, qualified, proposal, negotiation, closed_won, closed_lost, junk")
        return
    lead_id, stage = int(parts[0]), parts[1].lower()
    if update_lead_stage(lead_id, stage):
        send_msg(chat_id, f"✅ Lead #{lead_id} moved to <b>{stage.replace('_',' ').title()}</b>")
    else:
        send_msg(chat_id, f"❌ Invalid stage: {stage}")


def handle_priority(chat_id, args):
    parts = args.strip().split()
    if len(parts) < 2:
        send_msg(chat_id, "Usage: /priority <lead_id> <1-5>")
        return
    lead_id, pri = int(parts[0]), min(int(parts[1]), 5)
    update_lead_priority(lead_id, pri)
    send_msg(chat_id, f"✅ Lead #{lead_id} priority set to {pri}/5")


def handle_followups(chat_id):
    leads = get_leads_needing_followup(FOLLOWUP_INTERVAL_HOURS)
    if not leads:
        send_msg(chat_id, "✅ No leads need follow-up right now!")
        return
    lines = []
    for lead in leads:
        name = (lead.get("business_name") or "Unknown")[:30]
        phone = (lead.get("phone") or "").replace(" ", "")
        lid = lead.get("id", "?")
        stage = lead.get("stage", "new")
        last = lead.get("last_contacted") or "Never"
        lines.append(f"<b>{lid}.</b> {name}\n    📱 +91{phone} | {stage.title()} | Last: {last[:10]}")
    send_msg(chat_id, f"📞 <b>Follow-ups Needed ({len(leads)})</b>\n\n" + "\n\n".join(lines))


def handle_convert(chat_id, lead_id_str):
    try:
        lead_id = int(lead_id_str)
    except (ValueError, TypeError):
        send_msg(chat_id, "Usage: /convert <lead_id>")
        return
    if update_lead_stage(lead_id, "closed_won"):
        send_msg(chat_id, f"🏆 Lead #{lead_id} marked as <b>CONVERTED (Closed Won)</b>!")
        # Notify celebration
        send_msg(chat_id, "🎉 Congratulations on the conversion! Keep it up! 💪")
    else:
        send_msg(chat_id, f"❌ Could not update lead #{lead_id}")


def handle_lost(chat_id, lead_id_str):
    try:
        lead_id = int(lead_id_str)
    except (ValueError, TypeError):
        send_msg(chat_id, "Usage: /lost <lead_id>")
        return
    if update_lead_stage(lead_id, "closed_lost"):
        send_msg(chat_id, f"❌ Lead #{lead_id} marked as <b>Lost</b>.")
    else:
        send_msg(chat_id, f"❌ Could not update lead #{lead_id}")


def handle_note(chat_id, args):
    parts = args.strip().split(None, 1)
    if len(parts) < 2:
        send_msg(chat_id, "Usage: /note <lead_id> <text>")
        return
    lead_id, note_text = int(parts[0]), parts[1]
    add_note(lead_id, note_text)
    send_msg(chat_id, f"📝 Note added to lead #{lead_id}")


def handle_sources(chat_id):
    conn = get_conn()
    rows = conn.execute(
        "SELECT source, COUNT(*) as cnt FROM leads WHERE phone != '' GROUP BY source ORDER BY cnt DESC"
    ).fetchall()
    conn.close()
    if not rows:
        send_msg(chat_id, "📭 No source data found.")
        return
    lines = [f"  • <b>{r['source'] or 'unknown'}</b>: {r['cnt']}" for r in rows]
    send_msg(chat_id, "🔍 <b>Leads by Source:</b>\n\n" + "\n".join(lines))


def handle_stages(chat_id):
    s = get_db_stats()
    if not s["stages"]:
        send_msg(chat_id, "📭 No stage data found.")
        return
    emoji_map = {
        "new": "🆕", "contacted": "📞", "qualified": "✅",
        "proposal": "📨", "negotiation": "🤝", "closed_won": "🏆",
        "closed_lost": "❌", "junk": "🗑",
    }
    lines = [f"  {emoji_map.get(k,'•')} <b>{k.replace('_',' ').title()}</b>: {v}" for k, v in sorted(s["stages"].items())]
    send_msg(chat_id, "📊 <b>Pipeline Stages:</b>\n\n" + "\n".join(lines))


# ─── CALLBACK HANDLER ─────────────────────────────────────────

def handle_callback(query):
    chat_id = query["message"]["chat"]["id"]
    data = query["data"]
    cb_id = query["id"]

    if data.startswith("stage_"):
        parts = data.split("_", 2)
        lead_id, new_stage = int(parts[1]), parts[2]
        if update_lead_stage(lead_id, new_stage):
            api_call("answerCallbackQuery", {"callback_query_id": cb_id, "text": f"Stage → {new_stage.replace('_',' ').title()}"})
            send_msg(chat_id, f"✅ Lead #{lead_id} moved to <b>{new_stage.replace('_',' ').title()}</b>")
        else:
            api_call("answerCallbackQuery", {"callback_query_id": cb_id, "text": "Invalid stage"})

    elif data.startswith("cwa_"):
        parts = data.split("_", 2)
        lead_id, tmpl = int(parts[1]), parts[2]
        conn = get_conn()
        lead_row = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
        conn.close()
        if lead_row:
            send_cold_whatsapp(chat_id, dict(lead_row), tmpl)
        else:
            send_msg(chat_id, f"❌ Lead #{lead_id} not found")
    elif data.startswith("priority_"):
        parts = data.split("_", 2)
        lead_id, pri = int(parts[1]), int(parts[2])
        update_lead_priority(lead_id, pri)
        api_call("answerCallbackQuery", {"callback_query_id": cb_id, "text": f"Priority → {pri}/5"})
        send_msg(chat_id, f"⭐ Lead #{lead_id} priority set to {pri}/5")


# ─── AUTO FOLLOW-UP SYSTEM ───────────────────────────────────

def send_followup_reminders(chat_id):
    """Check and send daily follow-up reminders."""
    leads = get_leads_needing_followup(FOLLOWUP_INTERVAL_HOURS)
    if not leads:
        return
    header = f"📋 <b>Daily Follow-up Reminder</b>\n{len(leads)} leads need attention:\n\n"
    lines = []
    for lead in leads[:5]:
        name = (lead.get("business_name") or "Unknown")[:30]
        phone = (lead.get("phone") or "").replace(" ", "")
        lid = lead.get("id", "?")
        stage = lead.get("stage", "new")
        lines.append(f"• <b>{name}</b> (#{lid})\n  +91{phone} | {stage.title()}")
    send_msg(chat_id, header + "\n".join(lines))
    if len(leads) > 5:
        send_msg(chat_id, f"... and {len(leads) - 5} more. Use /followups to see all.")


# ─── MAIN BOT LOOP ───────────────────────────────────────────

def load_bot_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"offset": 0, "last_followup_check": None}


def save_bot_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


def process_message(msg):
    chat_id = msg["chat"]["id"]
    text = msg.get("text", "").strip()

    if not text:
        return

    parts = text.split(None, 1)
    cmd = parts[0].lower().lstrip("/")
    args = parts[1] if len(parts) > 1 else ""

    if cmd in ("start", "help"):
        handle_start(chat_id)
    elif cmd == "stats":
        handle_stats(chat_id)
    elif cmd == "leads":
        handle_leads(chat_id)
    elif cmd == "search":
        handle_search(chat_id, args)
    elif cmd == "lead":
        handle_lead_detail(chat_id, args)
    elif cmd == "stage":
        handle_stage(chat_id, args)
    elif cmd == "priority":
        handle_priority(chat_id, args)
    elif cmd == "followups":
        handle_followups(chat_id)
    elif cmd == "convert":
        handle_convert(chat_id, args)
    elif cmd == "lost":
        handle_lost(chat_id, args)
    elif cmd == "note":
        handle_note(chat_id, args)
    elif cmd == "sources":
        handle_sources(chat_id)
    elif cmd == "stages":
        handle_stages(chat_id)
    elif cmd in ("send", "cold", "wa"):
        template_key = args.strip() if args.strip() in COLD_TEMPLATES else "default"
        phone_or_all = args.strip().split()[0] if args.strip() else ""
        if phone_or_all and phone_or_all not in COLD_TEMPLATES:
            lead = find_lead_by_phone(phone_or_all)
            if lead:
                send_cold_whatsapp(chat_id, lead, template_key)
            else:
                send_msg(chat_id, f"❌ No lead found for: {phone_or_all}")
        else:
            handle_wa_batch(chat_id, template_key)
    elif cmd == "templates":
        lines = [f"  • <b>{k}</b>: {v[:60]}..." for k, v in COLD_TEMPLATES.items()]
        send_msg(chat_id, "📝 <b>Cold Message Templates:</b>\n\n" + "\n".join(lines) + "\n\nUse: /send <phone> <template>\nOr: /send for batch mode")
    elif cmd == "blast":
        # Send cold messages to ALL leads with phone
        send_msg(chat_id, "🚀 Starting cold message blast...")
        conn = get_conn()
        leads = conn.execute("SELECT * FROM leads WHERE phone != '' AND stage NOT IN ('closed_won','closed_lost','junk') ORDER BY priority DESC LIMIT 20").fetchall()
        conn.close()
        leads = [dict(r) for r in leads]
        count = 0
        for lead in leads:
            send_cold_whatsapp(chat_id, lead, "default")
            count += 1
            time.sleep(0.5)
        send_msg(chat_id, f"✅ Blast complete! Sent {count} WhatsApp links.")
    else:
        # Free text — try to find a lead by the text
        leads = search_leads_local(text, limit=5)
        if leads:
            lead = leads[0]
            name = (lead.get("business_name") or "Unknown")[:40]
            phone = (lead.get("phone") or "").replace(" ", "")
            lid = lead.get("id", "?")
            send_msg(chat_id,
                f"🔍 Found: <b>{name}</b> (#{lid})\n"
                f"📱 +91{phone}\n"
                f"Use /lead {phone} for full details"
            )
        else:
            send_msg(chat_id,
                "🤔 I don't understand that command.\n\n"
                "Type /help to see available commands."
            )


def run_bot():
    state = load_bot_state()
    offset = state.get("offset", 0)
    last_followup = state.get("last_followup_check")

    log("Bot started!")
    log(f"Offset: {offset} | Polling every {POLL_INTERVAL}s")

    send_msg(TELEGRAM_CHAT_ID, (
        f"🤖 <b>{BOT_NAME} Online!</b>\n\n"
        f"Type /help for commands.\n"
        f"Auto follow-up reminders: every {FOLLOWUP_INTERVAL_HOURS}h"
    ))

    while True:
        try:
            # Poll for updates
            params = {"offset": offset, "timeout": 5}
            result = api_call("getUpdates", params, timeout=10)

            if result.get("ok") and result.get("result"):
                for update in result["result"]:
                    offset = update["update_id"] + 1

                    if "message" in update:
                        process_message(update["message"])
                    elif "callback_query" in update:
                        handle_callback(update["callback_query"])

                state["offset"] = offset

            # Daily follow-up check (once per hour)
            now = datetime.now()
            if not last_followup or (now - datetime.fromisoformat(last_followup)).total_seconds() > 3600:
                send_followup_reminders(TELEGRAM_CHAT_ID)
                last_followup = now.isoformat()
                state["last_followup_check"] = last_followup

            save_bot_state(state)
            time.sleep(POLL_INTERVAL)

        except KeyboardInterrupt:
            log("Bot stopped by user")
            break
        except Exception as e:
            log(f"Bot error: {str(e)[:150]}")
            time.sleep(5)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="LeadFlow Telegram Bot")
    parser.add_argument("--test", action="store_true", help="Test message and exit")
    parser.add_argument("--followups", action="store_true", help="Send follow-up reminders now")
    args = parser.parse_args()

    if args.test:
        log("Testing bot...")
        ok = send_msg(TELEGRAM_CHAT_ID, "🧪 <b>Bot Test</b>\n\nTelegram bot is functional!")
        print(f"Test: {'SUCCESS' if ok else 'FAILED'}")
    elif args.followups:
        send_followup_reminders(TELEGRAM_CHAT_ID)
        print("Follow-up reminders sent!")
    else:
        run_bot()
