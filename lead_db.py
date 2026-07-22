"""Lead Management Database — SQLite-backed CRUD with pipeline, tags, notes."""
import sqlite3
import os
import json
import time
from datetime import datetime
from typing import List, Dict, Optional
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "leads.db")

STAGES = ["new", "contacted", "qualified", "proposal", "negotiation", "closed_won", "closed_lost", "junk"]
TAG_COLORS = {
    "hot": "#ff4444", "warm": "#ff8800", "cold": "#4488ff",
    "verified": "#44bb44", "duplicate": "#888888", "spam": "#ff0000",
    "vip": "#bb44ff", "callback": "#ffcc00",
}


def init_db():
    """Initialize the database schema."""
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_name TEXT NOT NULL DEFAULT '',
            phone TEXT NOT NULL DEFAULT '',
            phone_2 TEXT DEFAULT '',
            email TEXT DEFAULT '',
            website TEXT DEFAULT '',
            address TEXT DEFAULT '',
            city TEXT DEFAULT '',
            state TEXT DEFAULT '',
            rating TEXT DEFAULT '',
            source TEXT DEFAULT '',
            source_url TEXT DEFAULT '',
            stage TEXT DEFAULT 'new',
            priority INTEGER DEFAULT 0,
            notes TEXT DEFAULT '',
            last_contacted TEXT DEFAULT '',
            next_followup TEXT DEFAULT '',
            scraped_at TEXT DEFAULT '',
            updated_at TEXT DEFAULT '',
            extra_json TEXT DEFAULT '{}',
            UNIQUE(phone)
        );

        CREATE TABLE IF NOT EXISTS tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            tag TEXT NOT NULL,
            created_at TEXT DEFAULT '',
            FOREIGN KEY (lead_id) REFERENCES leads(id) ON DELETE CASCADE,
            UNIQUE(lead_id, tag)
        );

        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            action TEXT NOT NULL DEFAULT '',
            details TEXT DEFAULT '',
            created_at TEXT DEFAULT '',
            FOREIGN KEY (lead_id) REFERENCES leads(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS reverse_lookups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT NOT NULL,
            lookup_type TEXT DEFAULT '',
            result_json TEXT DEFAULT '{}',
            created_at TEXT DEFAULT '',
            UNIQUE(phone, lookup_type)
        );

        CREATE TABLE IF NOT EXISTS scrape_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT DEFAULT '',
            city TEXT DEFAULT '',
            sources TEXT DEFAULT '',
            status TEXT DEFAULT 'pending',
            total_found INTEGER DEFAULT 0,
            started_at TEXT DEFAULT '',
            finished_at TEXT DEFAULT '',
            log TEXT DEFAULT ''
        );

        CREATE INDEX IF NOT EXISTS idx_leads_phone ON leads(phone);
        CREATE INDEX IF NOT EXISTS idx_leads_stage ON leads(stage);
        CREATE INDEX IF NOT EXISTS idx_leads_source ON leads(source);
        CREATE INDEX IF NOT EXISTS idx_leads_city ON leads(city);
        
        CREATE TABLE IF NOT EXISTS whatsapp_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            phone TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'sent',
            sent_at TEXT DEFAULT '',
            read_at TEXT DEFAULT '',
            replied_at TEXT DEFAULT '',
            FOREIGN KEY (lead_id) REFERENCES leads(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS message_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            message TEXT NOT NULL,
            category TEXT DEFAULT 'cold',
            created_at TEXT DEFAULT '',
            use_count INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_tags_lead ON tags(lead_id);
        CREATE INDEX IF NOT EXISTS idx_tags_tag ON tags(tag);
        """)


@contextmanager
def get_conn():
    """Context manager for database connections."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def dict_row(row) -> Optional[Dict]:
    if row is None:
        return None
    return dict(row)


def dict_rows(rows) -> List[Dict]:
    return [dict(r) for r in rows]


# ─── LEADS CRUD ──────────────────────────────────────────────

def add_lead(data: Dict) -> int:
    """Insert a lead. Returns lead id. Skips duplicates by phone."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data.setdefault("scraped_at", now)
    data.setdefault("updated_at", now)
    data.setdefault("stage", "new")
    data.setdefault("extra_json", "{}")
    with get_conn() as conn:
        cur = conn.execute("""
            INSERT OR IGNORE INTO leads 
            (business_name, phone, phone_2, email, website, address, city, state,
             rating, source, source_url, stage, priority, notes, last_contacted,
             next_followup, scraped_at, updated_at, extra_json)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            data.get("business_name", ""), data.get("phone", ""),
            data.get("phone_2", ""), data.get("email", ""),
            data.get("website", ""), data.get("address", ""),
            data.get("city", ""), data.get("state", ""),
            data.get("rating", ""), data.get("source", ""),
            data.get("source_url", ""), data.get("stage", "new"),
            data.get("priority", 0), data.get("notes", ""),
            data.get("last_contacted", ""), data.get("next_followup", ""),
            data.get("scraped_at", now), data.get("updated_at", now),
            data.get("extra_json", "{}"),
        ))
        return cur.lastrowid


def bulk_add_leads(leads: List[Dict]) -> int:
    """Bulk insert leads. Returns count of new leads added."""
    count = 0
    for lead in leads:
        lid = add_lead(lead)
        if lid and lid > 0:
            count += 1
            for tag in lead.get("tags", []):
                add_tag(lid, tag)
    return count


def get_lead(lead_id: int) -> Optional[Dict]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
        d = dict_row(row)
        if d:
            d["tags"] = [r["tag"] for r in conn.execute(
                "SELECT tag FROM tags WHERE lead_id=?", (lead_id,)).fetchall()]
        return d


def update_lead(lead_id: int, data: Dict):
    """Update lead fields."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data["updated_at"] = now
    fields = []
    values = []
    allowed = ["business_name", "phone", "phone_2", "email", "website", "address",
               "city", "state", "rating", "source", "source_url", "stage",
               "priority", "notes", "last_contacted", "next_followup", "updated_at", "extra_json"]
    for k in allowed:
        if k in data:
            fields.append(f"{k}=?")
            values.append(data[k])
    if fields:
        values.append(lead_id)
        with get_conn() as conn:
            conn.execute(f"UPDATE leads SET {', '.join(fields)} WHERE id=?", values)


def delete_lead(lead_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM leads WHERE id=?", (lead_id,))


def search_leads(query: str = "", stage: str = "", source: str = "",
                 city: str = "", tag: str = "", phone: str = "",
                 has_phone: bool = False, limit: int = 500, offset: int = 0) -> List[Dict]:
    """Search and filter leads."""
    where = []
    params = []
    if query:
        where.append("(business_name LIKE ? OR phone LIKE ? OR email LIKE ?)")
        q = f"%{query}%"
        params.extend([q, q, q])
    if stage:
        where.append("stage=?")
        params.append(stage)
    if source:
        where.append("source=?")
        params.append(source)
    if city:
        where.append("city LIKE ?")
        params.append(f"%{city}%")
    if phone:
        where.append("phone LIKE ?")
        params.append(f"%{phone}%")
    if has_phone:
        where.append("phone != '' AND phone IS NOT NULL")

    join = ""
    if tag:
        join = "INNER JOIN tags ON leads.id = tags.lead_id"
        where.append("tags.tag=?")
        params.append(tag)

    where_clause = " AND ".join(where) if where else "1=1"
    sql = f"SELECT leads.* FROM leads {join} WHERE {where_clause} ORDER BY priority DESC, updated_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
        results = dict_rows(rows)
        for r in results:
            r["tags"] = [t["tag"] for t in conn.execute(
                "SELECT tag FROM tags WHERE lead_id=?", (r["id"],)).fetchall()]
        return results


def count_leads(stage: str = "", source: str = "", city: str = "", has_phone: bool = False) -> int:
    where = []
    params = []
    if stage:
        where.append("stage=?"); params.append(stage)
    if source:
        where.append("source=?"); params.append(source)
    if city:
        where.append("city LIKE ?"); params.append(f"%{city}%")
    if has_phone:
        where.append("phone != '' AND phone IS NOT NULL")
    wc = " AND ".join(where) if where else "1=1"
    with get_conn() as conn:
        return conn.execute(f"SELECT COUNT(*) FROM leads WHERE {wc}", params).fetchone()[0]


def get_stats() -> Dict:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
        with_phone = conn.execute("SELECT COUNT(*) FROM leads WHERE phone!='' AND phone IS NOT NULL").fetchone()[0]
        stages = {r["stage"]: r["cnt"] for r in conn.execute(
            "SELECT stage, COUNT(*) as cnt FROM leads GROUP BY stage").fetchall()}
        sources = {r["source"]: r["cnt"] for r in conn.execute(
            "SELECT source, COUNT(*) as cnt FROM leads GROUP BY source").fetchall()}
        cities = {r["city"]: r["cnt"] for r in conn.execute(
            "SELECT city, COUNT(*) as cnt FROM leads WHERE city!='' GROUP BY city ORDER BY cnt DESC LIMIT 20").fetchall()}
        return {"total": total, "with_phone": with_phone, "stages": stages,
                "sources": sources, "cities": cities}


# ─── TAGS ────────────────────────────────────────────────────

def add_tag(lead_id: int, tag: str):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        conn.execute("INSERT OR IGNORE INTO tags (lead_id, tag, created_at) VALUES (?,?,?)",
                     (lead_id, tag.lower().strip(), now))


def remove_tag(lead_id: int, tag: str):
    with get_conn() as conn:
        conn.execute("DELETE FROM tags WHERE lead_id=? AND tag=?", (lead_id, tag.lower().strip()))


def get_all_tags() -> List[str]:
    with get_conn() as conn:
        return [r["tag"] for r in conn.execute("SELECT DISTINCT tag FROM tags ORDER BY tag").fetchall()]


# ─── ACTIVITIES ──────────────────────────────────────────────

def log_activity(lead_id: int, action: str, details: str = ""):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        conn.execute("INSERT INTO activities (lead_id, action, details, created_at) VALUES (?,?,?,?)",
                     (lead_id, action, details, now))


def get_activities(lead_id: int) -> List[Dict]:
    with get_conn() as conn:
        return dict_rows(conn.execute(
            "SELECT * FROM activities WHERE lead_id=? ORDER BY created_at DESC LIMIT 50",
            (lead_id,)).fetchall())


# ─── REVERSE LOOKUPS ────────────────────────────────────────

def save_reverse_lookup(phone: str, lookup_type: str, result: Dict):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO reverse_lookups (phone, lookup_type, result_json, created_at)
            VALUES (?,?,?,?)
        """, (phone, lookup_type, json.dumps(result, ensure_ascii=False), now))


def get_reverse_lookups(phone: str) -> List[Dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM reverse_lookups WHERE phone=? ORDER BY created_at DESC", (phone,)).fetchall()
        results = []
        for r in dict_rows(rows):
            r["result"] = json.loads(r["result_json"])
            del r["result_json"]
            results.append(r)
        return results


# ─── SCRAPE JOBS ─────────────────────────────────────────────

def create_scrape_job(query: str, city: str, sources: str) -> int:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO scrape_jobs (query, city, sources, status, started_at) VALUES (?,?,?,?,?)",
            (query, city, sources, "running", now))
        return cur.lastrowid


def update_scrape_job(job_id: int, **kwargs):
    fields = []
    values = []
    for k, v in kwargs.items():
        fields.append(f"{k}=?")
        values.append(v)
    if fields:
        values.append(job_id)
        with get_conn() as conn:
            conn.execute(f"UPDATE scrape_jobs SET {', '.join(fields)} WHERE id=?", values)


def get_scrape_jobs() -> List[Dict]:
    with get_conn() as conn:
        return dict_rows(conn.execute("SELECT * FROM scrape_jobs ORDER BY id DESC LIMIT 50").fetchall())


# ─── EXPORT ──────────────────────────────────────────────────

def export_leads_csv(leads: List[Dict], filepath: str) -> str:
    import csv
    if not leads:
        return ""
    fieldnames = ["id", "business_name", "phone", "phone_2", "email", "website",
                  "address", "city", "rating", "source", "stage", "tags",
                  "priority", "notes", "last_contacted", "next_followup", "scraped_at"]
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for lead in leads:
            lead["tags"] = ",".join(lead.get("tags", []))
            writer.writerow({k: lead.get(k, "") for k in fieldnames})
    return filepath


# Initialize on import
init_db()


# ─── WHATSAPP MESSAGES ───────────────────────────────────────

def log_whatsapp_send(lead_id: int, phone: str, message: str):
    """Log a WhatsApp message sent."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO whatsapp_messages (lead_id, phone, message, status, sent_at) VALUES (?,?,?,?,?)",
            (lead_id, phone, message, "sent", now))
        conn.execute("UPDATE leads SET last_contacted=? WHERE id=?", (now, lead_id))


def get_whatsapp_history(lead_id: int) -> List[Dict]:
    with get_conn() as conn:
        return dict_rows(conn.execute(
            "SELECT * FROM whatsapp_messages WHERE lead_id=? ORDER BY sent_at DESC", (lead_id,)).fetchall())


def get_whatsapp_stats() -> Dict:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM whatsapp_messages").fetchone()[0]
        today = conn.execute(
            "SELECT COUNT(*) FROM whatsapp_messages WHERE date(sent_at)=date('now')").fetchone()[0]
        by_status = {r["status"]: r["cnt"] for r in conn.execute(
            "SELECT status, COUNT(*) as cnt FROM whatsapp_messages GROUP BY status").fetchall()}
        return {"total": total, "today": today, "by_status": by_status}


def save_template(name: str, message: str, category: str = "cold"):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO message_templates (name, message, category, created_at) VALUES (?,?,?,?)",
            (name, message, category, now))


def get_templates(category: str = "") -> List[Dict]:
    with get_conn() as conn:
        if category:
            return dict_rows(conn.execute(
                "SELECT * FROM message_templates WHERE category=? ORDER BY use_count DESC", (category,)).fetchall())
        return dict_rows(conn.execute("SELECT * FROM message_templates ORDER BY use_count DESC").fetchall())


def delete_template(template_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM message_templates WHERE id=?", (template_id,))


def increment_template_use(template_id: int):
    with get_conn() as conn:
        conn.execute("UPDATE message_templates SET use_count = use_count + 1 WHERE id=?", (template_id,))