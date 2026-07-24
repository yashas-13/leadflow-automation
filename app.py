"""
⚡ LeadFlow v4.0 — Professional Lead Management Dashboard
Modern UI with Plotly charts, glass morphism, Kanban pipeline, dark theme
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import time, os, sys, json, re
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lead_db import (
    add_lead, bulk_add_leads, get_lead, update_lead, delete_lead,
    search_leads, count_leads, get_stats, add_tag, remove_tag,
    get_all_tags, log_activity, get_activities, save_reverse_lookup,
    get_reverse_lookups, create_scrape_job, export_leads_csv,
    log_whatsapp_send, get_whatsapp_history, get_whatsapp_stats,
    save_template, get_templates, delete_template, increment_template_use,
    init_db, STAGES, TAG_COLORS,
)
from phone_extractor import is_valid_mobile
from config import DEFAULT_CITY

st.set_page_config(page_title="LeadFlow", page_icon="⚡", layout="wide", initial_sidebar_state="expanded")

# ═══════════════════════════════════════════════════════════════
#  MODERN CSS — Professional Dark Theme with Glass Morphism
# ═══════════════════════════════════════════════════════════════
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500&display=swap');

/* ─── GLOBAL ─── */
:root {
    --bg-primary: #0a0a0f;
    --bg-secondary: #111118;
    --bg-card: rgba(255,255,255,0.03);
    --bg-card-hover: rgba(255,255,255,0.06);
    --border: rgba(255,255,255,0.06);
    --border-hover: rgba(255,255,255,0.12);
    --text-primary: #f0f0f5;
    --text-secondary: #8888a0;
    --text-muted: #55556a;
    --accent: #6366f1;
    --accent-glow: rgba(99,102,241,0.3);
    --success: #22c55e;
    --warning: #f59e0b;
    --danger: #ef4444;
    --whatsapp: #25D366;
    --whatsapp-glow: rgba(37,211,102,0.3);
    --gradient-1: linear-gradient(135deg, #6366f1 0%, #8b5cf6 50%, #a78bfa 100%);
    --gradient-2: linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%);
    --gradient-3: linear-gradient(135deg, #f59e0b 0%, #ef4444 100%);
    --radius: 16px;
    --radius-sm: 10px;
    --radius-xs: 6px;
}

* { font-family: 'Inter', -apple-system, sans-serif !important; }

/* ─── SIDEBAR ─── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0d0d14 0%, #12121e 50%, #0d0d14 100%) !important;
    border-right: 1px solid var(--border) !important;
}
section[data-testid="stSidebar"] .stMarkdown h1 {
    background: var(--gradient-1); -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    font-size: 1.6rem !important; font-weight: 800 !important; letter-spacing: -0.5px;
}
section[data-testid="stSidebar"] .stRadio > div { gap: 4px !important; }
section[data-testid="stSidebar"] .stRadio > div > label {
    background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius-sm);
    padding: 10px 14px !important; transition: all 0.2s ease;
}
section[data-testid="stSidebar"] .stRadio > div > label:hover {
    background: var(--bg-card-hover); border-color: var(--border-hover);
}
section[data-testid="stSidebar"] .stRadio > div > label[data-checked="true"] {
    background: rgba(99,102,241,0.12) !important; border-color: var(--accent) !important;
}

/* ─── MAIN CONTENT ─── */
.stApp { background: var(--bg-primary) !important; }
.main .block-container { padding-top: 1.5rem !important; max-width: 100% !important; }

/* ─── HEADINGS ─── */
h1, h2, h3 { color: var(--text-primary) !important; font-weight: 700 !important; letter-spacing: -0.3px; }
h1 { font-size: 2rem !important; background: linear-gradient(135deg, #f0f0f5 0%, #a78bfa 100%);
     -webkit-background-clip: text; -webkit-text-fill-color: transparent; }

/* ─── METRICS (glass cards) ─── */
[data-testid="stMetric"] {
    background: var(--bg-card) !important; border: 1px solid var(--border);
    border-radius: var(--radius) !important; padding: 20px 24px !important;
    backdrop-filter: blur(20px); transition: all 0.3s ease;
}
[data-testid="stMetric"]:hover { border-color: var(--border-hover); transform: translateY(-2px);
    box-shadow: 0 8px 32px rgba(0,0,0,0.3); }
[data-testid="stMetricValue"] { font-size: 2rem !important; font-weight: 800 !important;
    background: var(--gradient-1); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
[data-testid="stMetricLabel"] { color: var(--text-secondary) !important; font-size: 0.8rem !important;
    text-transform: uppercase; letter-spacing: 1px; font-weight: 500; }

/* ─── TABS ─── */
.stTabs [data-baseweb="tab-list"] { gap: 4px !important; background: var(--bg-secondary) !important;
    border-radius: var(--radius-sm) !important; padding: 4px !important; border: 1px solid var(--border) !important; }
.stTabs [data-baseweb="tab"] { border-radius: 8px !important; color: var(--text-secondary) !important;
    font-weight: 500 !important; font-size: 0.85rem !important; padding: 8px 16px !important; }
.stTabs [aria-selected="true"] { background: rgba(99,102,241,0.15) !important; color: var(--text-primary) !important; }
.stTabs [data-baseweb="tab-highlight"] { background-color: var(--accent) !important; }

/* ─── BUTTONS ─── */
.stButton > button[kind="primary"], .stButton > button[data-testid="stBaseButton-primary"] {
    background: var(--gradient-1) !important; border: none !important;
    border-radius: var(--radius-sm) !important; font-weight: 600 !important;
    padding: 10px 28px !important; box-shadow: 0 4px 20px var(--accent-glow) !important;
    transition: all 0.3s ease !important; color: white !important;
}
.stButton > button[kind="primary"]:hover { transform: translateY(-1px) !important;
    box-shadow: 0 6px 28px var(--accent-glow) !important; }
.stButton > button { background: var(--bg-card) !important; border: 1px solid var(--border) !important;
    border-radius: var(--radius-sm) !important; color: var(--text-primary) !important;
    transition: all 0.2s ease; }
.stButton > button:hover { border-color: var(--border-hover) !important;
    background: var(--bg-card-hover) !important; }

/* ─── INPUTS ─── */
.stTextInput > div > div > input, .stTextArea > div > div > textarea,
.stSelectbox > div > div, .stMultiSelect > div > div {
    background: var(--bg-card) !important; border: 1px solid var(--border) !important;
    border-radius: var(--radius-sm) !important; color: var(--text-primary) !important;
    transition: border-color 0.2s ease !important;
}
.stTextInput > div > div > input:focus, .stTextArea > div > div > textarea:focus {
    border-color: var(--accent) !important; box-shadow: 0 0 0 2px var(--accent-glow) !important;
}
.stTextInput label, .stTextArea label, .stSelectbox label, .stMultiSelect label,
.stSlider label, .stCheckbox label, .stRadio label, .stFileUploader label {
    color: var(--text-secondary) !important; font-size: 0.8rem !important;
    text-transform: uppercase; letter-spacing: 0.5px; font-weight: 500 !important;
}

/* ─── EXPANDERS ─── */
details { background: var(--bg-card) !important; border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important; }
details summary { color: var(--text-primary) !important; font-weight: 600 !important; }
details[open] { border-color: var(--border-hover) !important; }

/* ─── CONTAINERS ─── */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--bg-card) !important; border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important; transition: all 0.3s ease;
}
[data-testid="stVerticalBlockBorderWrapper"]:hover { border-color: var(--border-hover) !important;
    box-shadow: 0 4px 20px rgba(0,0,0,0.2); }

/* ─── DATAFRAME ─── */
[data-testid="stDataFrame"] { border-radius: var(--radius) !important; overflow: hidden;
    border: 1px solid var(--border) !important; }
[data-testid="stDataFrame"] th { background: var(--bg-secondary) !important;
    color: var(--text-secondary) !important; text-transform: uppercase !important;
    font-size: 0.75rem !important; letter-spacing: 0.5px !important; }
[data-testid="stDataFrame"] td { border-bottom: 1px solid var(--border) !important;
    color: var(--text-primary) !important; }

/* ─── DIVIDERS ─── */
hr { border-color: var(--border) !important; opacity: 0.5; }

/* ─── STAGE BADGES ─── */
.stage-badge { display:inline-block; padding:4px 12px; border-radius:20px; font-size:0.75rem;
    font-weight:600; color:white; letter-spacing:0.3px; }
.stage-new { background: linear-gradient(135deg, #3b82f6, #60a5fa); }
.stage-contacted { background: linear-gradient(135deg, #f59e0b, #fbbf24); color:#000; }
.stage-qualified { background: linear-gradient(135deg, #22c55e, #4ade80); }
.stage-proposal { background: linear-gradient(135deg, #a855f7, #c084fc); }
.stage-negotiation { background: linear-gradient(135deg, #f97316, #fb923c); }
.stage-closed_won { background: linear-gradient(135deg, #10b981, #34d399); }
.stage-closed_lost { background: linear-gradient(135deg, #ef4444, #f87171); }
.stage-junk { background: linear-gradient(135deg, #6b7280, #9ca3af); }

/* ─── WHATSAPP BUTTON ─── */
.wa-btn { display:inline-flex; align-items:center; gap:6px; padding:8px 18px; border-radius:10px;
    background: linear-gradient(135deg, #25D366, #128C7E); color:white; text-decoration:none;
    font-weight:600; font-size:0.85rem; transition:all 0.3s ease; box-shadow:0 2px 12px rgba(37,211,102,0.25); }
.wa-btn:hover { transform:translateY(-1px); box-shadow:0 4px 20px rgba(37,211,102,0.4); }
.wa-btn-bulk { padding:12px 28px; font-size:1rem; border-radius:12px; }

/* ─── DASHBOARD CARDS ─── */
.dash-card { background: var(--bg-card); border:1px solid var(--border); border-radius:var(--radius);
    padding:24px; backdrop-filter:blur(20px); transition:all 0.3s ease; height:100%; }
.dash-card:hover { transform:translateY(-2px); border-color:var(--border-hover);
    box-shadow:0 8px 32px rgba(0,0,0,0.3); }
.dash-card .icon { font-size:2rem; margin-bottom:12px; }
.dash-card .value { font-size:2.2rem; font-weight:800; line-height:1; }
.dash-card .label { color:var(--text-secondary); font-size:0.75rem; text-transform:uppercase; letter-spacing:1px; margin-top:4px; font-weight:500; }
.dash-card .trend { font-size:0.8rem; margin-top:8px; font-weight:600; }
.trend-up { color: var(--success); }
.trend-down { color: var(--danger); }

/* ─── PIPELINE KANBAN ─── */
.kanban-col { background: var(--bg-secondary); border:1px solid var(--border); border-radius:var(--radius);
    padding:12px; min-height:200px; }
.kanban-header { display:flex; align-items:center; gap:8px; margin-bottom:12px; padding-bottom:8px;
    border-bottom:2px solid var(--accent); }
.kanban-count { background:rgba(99,102,241,0.15); color:var(--accent); padding:2px 8px; border-radius:12px;
    font-size:0.75rem; font-weight:700; }
.kanban-card { background:var(--bg-card); border:1px solid var(--border); border-radius:12px;
    padding:12px; margin-bottom:8px; transition:all 0.2s ease; cursor:pointer; }
.kanban-card:hover { border-color:var(--border-hover); transform:translateY(-1px);
    box-shadow:0 4px 16px rgba(0,0,0,0.2); }

/* ─── SCROLLBAR ─── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: var(--bg-secondary); }
::-webkit-scrollbar-thumb { background: var(--border-hover); border-radius: 3px; }

/* ─── FORMS ─── */
.stForm { background: var(--bg-card); border: 1px solid var(--border);
    border-radius: var(--radius) !important; padding: 24px; }

/* ─── TAGS ─── */
.tag-chip { display:inline-block; padding:2px 8px; border-radius:12px; font-size:0.7rem;
    font-weight:500; color:white; margin:1px; }

/* ─── ANIMATIONS ─── */
@keyframes fadeIn { from { opacity:0; transform:translateY(10px); }
    to { opacity:1; transform:translateY(0); } }
@keyframes pulse { 0%,100% { opacity:1; } 50% { opacity:0.7; } }
@keyframes shimmer { 0% { background-position:-200% 0; } 100% { background-position:200% 0; } }
.fade-in { animation: fadeIn 0.5s ease; }
.pulse { animation: pulse 2s ease-in-out infinite; }

/* ─── HIDE STREAMLIT DEFAULTS ─── */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
header { visibility: hidden; }
</style>
""", unsafe_allow_html=True)

init_db()

# ─── SEED DATA ───────────────────────────────────────────────
DEFAULT_TEMPLATES = [
    ("Cold Introduction", "Hi {name}, this is Yashas. I came across your business and wanted to connect. We help businesses like yours grow faster. Would you be open to a quick 5-min chat?", "cold"),
    ("Follow Up", "Hi {name}, Yashas here. Just following up on my previous message. Would love to discuss how we can add value to your business. When works for you?", "followup"),
    ("Referral", "Hi {name}, Yashas here. A mutual connection suggested I reach out. We specialize in helping businesses scale. Can I share a quick 2-min overview?", "referral"),
    ("Offer", "Hi {name}, Yashas here. We have a special introductory offer for businesses in your industry — no commitment needed. Interested in hearing more?", "cold"),
    ("Thank You", "Hi {name}, Yashas here. Thank you for taking the time to chat earlier. As promised, here is the info I mentioned. Looking forward to working together!", "followup"),
    ("Check-in", "Hi {name}, Yashas here. Just checking in — hope business is going well! If you ever need help scaling, I am just a message away.", "followup"),
]

def seed_templates():
    existing = get_templates()
    if len(existing) < 2:
        for name, msg, cat in DEFAULT_TEMPLATES:
            save_template(name, msg, cat)
seed_templates()

# ─── SESSION STATE ────────────────────────────────────────────
if "selected_lead" not in st.session_state: st.session_state.selected_lead = None
if "page" not in st.session_state: st.session_state.page = "🏠 Dashboard"

# ─── SIDEBAR ──────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚡ LeadFlow")
    st.markdown("<p style='color:#55556a;font-size:0.75rem;margin-top:-10px;'>Modern Lead Management</p>", unsafe_allow_html=True)
    st.markdown("---")
    page = st.radio("Navigate", [
        "🏠 Dashboard", "📋 Leads", "🔍 Scraper", "🔎 Reverse Lookup",
        "📊 Pipeline", "💬 WhatsApp", "⚙️ Bypass", "📥 Import/Export"
    ], label_visibility="collapsed")
    st.markdown("---")
    stats = get_stats()
    wa = get_whatsapp_stats()
    st.markdown(f"""
    <div style='text-align:center;'>
        <div style='font-size:2.5rem;font-weight:800;background:var(--gradient-1);-webkit-background-clip:text;-webkit-text-fill-color:transparent;'>{stats['total']}</div>
        <div style='color:var(--text-muted);font-size:0.75rem;text-transform:uppercase;letter-spacing:1px;'>Total Leads</div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown(f"""
    <div style='text-align:center;margin-top:12px;'>
        <div style='font-size:1.8rem;font-weight:700;color:var(--whatsapp);'>{wa['total']}</div>
        <div style='color:var(--text-muted);font-size:0.7rem;text-transform:uppercase;letter-spacing:1px;'>Messages Sent</div>
    </div>
    """, unsafe_allow_html=True)
    st.markdown("---")
    st.markdown("<p style='color:var(--text-muted);font-size:0.65rem;text-align:center;'>Built with Streamlit | Yashas</p>", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
#  HELPER: Plotly dark theme config
# ═══════════════════════════════════════════════════════════════
CHART_LAYOUT = dict(
    paper_bgcolor='rgba(0,0,0,0)',
    plot_bgcolor='rgba(0,0,0,0)',
    font=dict(color='#f0f0f5', family='Inter, sans-serif', size=12),
    margin=dict(l=20, r=20, t=40, b=20),
    hoverlabel=dict(bgcolor='#1a1a2e', font_size=12, font_color='#f0f0f5'),
)
COLORS = ['#6366f1', '#8b5cf6', '#06b6d4', '#22c55e', '#f59e0b', '#ef4444', '#ec4899', '#14b8a6']

# ═══════════════════════════════════════════════════════════════
#  🏠 DASHBOARD — Professional Overview
# ═══════════════════════════════════════════════════════════════
if page == "🏠 Dashboard":
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)

    s = get_stats()
    wa = get_whatsapp_stats()

    # ── HERO HEADER ──
    st.markdown("""
    <div style="margin-bottom:24px;">
        <h1 style="font-size:2.2rem;margin:0;">⚡ LeadFlow Dashboard</h1>
        <p style="color:#55556a;margin:4px 0 0 0;font-size:0.9rem;">Real-time overview of your lead pipeline & performance</p>
    </div>
    """, unsafe_allow_html=True)

    # ── TOP METRIC CARDS ──
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="dash-card">
            <div class="icon">📊</div>
            <div class="value" style="background:linear-gradient(135deg,#6366f1,#a78bfa);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">{s['total']}</div>
            <div class="label">Total Leads</div>
            <div class="trend trend-up">↑ All sources</div>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="dash-card">
            <div class="icon">📞</div>
            <div class="value" style="background:linear-gradient(135deg,#06b6d4,#3b82f6);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">{s['with_phone']}</div>
            <div class="label">With Phone</div>
            <div class="trend trend-up">↑ {round(s['with_phone']/max(s['total'],1)*100)}% coverage</div>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="dash-card">
            <div class="icon">🎯</div>
            <div class="value" style="background:linear-gradient(135deg,#22c55e,#4ade80);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">{s['stages'].get('new', 0)}</div>
            <div class="label">New Leads</div>
            <div class="trend trend-up">↑ Awaiting outreach</div>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="dash-card">
            <div class="icon">💰</div>
            <div class="value" style="background:linear-gradient(135deg,#f59e0b,#ef4444);-webkit-background-clip:text;-webkit-text-fill-color:transparent;">{s['stages'].get('closed_won', 0)}</div>
            <div class="label">Closed Won</div>
            <div class="trend trend-up">✓ Conversions</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    # ── SECOND ROW ──
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(f"""
        <div class="dash-card">
            <div class="icon">💬</div>
            <div class="value" style="color:#25D366;">{wa['total']}</div>
            <div class="label">WhatsApp Sent</div>
        </div>
        """, unsafe_allow_html=True)
    with c2:
        contacted = s['stages'].get('contacted', 0)
        st.markdown(f"""
        <div class="dash-card">
            <div class="icon">📞</div>
            <div class="value" style="color:#f59e0b;">{contacted}</div>
            <div class="label">Contacted</div>
        </div>
        """, unsafe_allow_html=True)
    with c3:
        qualified = s['stages'].get('qualified', 0) + s['stages'].get('proposal', 0) + s['stages'].get('negotiation', 0)
        st.markdown(f"""
        <div class="dash-card">
            <div class="icon">✅</div>
            <div class="value" style="color:#a855f7;">{qualified}</div>
            <div class="label">In Pipeline</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    # ── CHARTS ROW ──
    chart_c1, chart_c2 = st.columns(2)

    with chart_c1:
        st.markdown("#### 📍 Leads by City")
        leads_all = search_leads(limit=10000)
        if leads_all:
            city_data = {}
            for ld in leads_all:
                c = ld.get("city", "Unknown") or "Unknown"
                city_data[c] = city_data.get(c, 0) + 1
            city_df = pd.DataFrame(list(city_data.items()), columns=["City", "Leads"]).sort_values("Leads", ascending=False)
            fig_city = px.bar(
                city_df, x="Leads", y="City", orientation="h",
                color="Leads", color_continuous_scale=["#6366f1", "#a78bfa"],
                text="Leads"
            )
            fig_city.update_layout(**CHART_LAYOUT, showlegend=False, height=350,
                xaxis=dict(showgrid=False, zeroline=False), yaxis=dict(showgrid=False, autorange="reversed"))
            fig_city.update_traces(textposition="outside", textfont=dict(size=11, color="#f0f0f5"))
            st.plotly_chart(fig_city, use_container_width=True)
        else:
            st.info("No leads data yet")

    with chart_c2:
        st.markdown("#### 🏢 Leads by Source")
        if leads_all:
            source_data = {}
            for ld in leads_all:
                src = ld.get("source", "unknown") or "unknown"
                source_data[src.title()] = source_data.get(src.title(), 0) + 1
            src_df = pd.DataFrame(list(source_data.items()), columns=["Source", "Leads"])
            fig_src = px.pie(
                src_df, names="Source", values="Leads",
                color_discrete_sequence=COLORS, hole=0.55
            )
            fig_src.update_layout(**CHART_LAYOUT, height=350,
                legend=dict(orientation="h", yanchor="bottom", y=-0.15, xanchor="center", x=0.5))
            fig_src.update_traces(textposition="inside", textinfo="percent+label",
                textfont=dict(size=11, color="white"))
            st.plotly_chart(fig_src, use_container_width=True)
        else:
            st.info("No leads data yet")

    # ── PIPELINE FUNNEL ──
    st.markdown("#### 📊 Pipeline Funnel")
    if leads_all:
        funnel_data = []
        for stage in STAGES:
            cnt = s["stages"].get(stage, 0)
            if cnt > 0:
                funnel_data.append({"Stage": stage.replace("_", " ").title(), "Count": cnt})
        if funnel_data:
            funnel_df = pd.DataFrame(funnel_data)
            fig_funnel = go.Figure(go.Funnel(
                y=funnel_df["Stage"], x=funnel_df["Count"],
                textinfo="value+percent initial",
                marker=dict(color=COLORS[:len(funnel_df)]),
                connector=dict(line=dict(color="rgba(255,255,255,0.1)", width=1))
            ))
            fig_funnel.update_layout(**CHART_LAYOUT, height=350)
            st.plotly_chart(fig_funnel, use_container_width=True)

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    # ── RECENT LEADS ──
    st.markdown("#### 📋 Recent Leads")
    recent = search_leads(limit=10)
    if recent:
        for lead in recent:
            nm = lead.get("business_name", "") or "Unknown"
            pc = (lead.get("phone", "") or "").replace(" ", "")
            ct = lead.get("city", "") or ""
            stage = lead.get("stage", "new")
            src = lead.get("source", "") or ""
            tags_raw = lead.get("tags", "")
            if isinstance(tags_raw, list):
                tags = [t for t in tags_raw if t]
            else:
                tags = [t.strip() for t in tags_raw.split(",") if t.strip()] if tags_raw else []


            tag_html = ""
            for t in tags[:3]:
                color = TAG_COLORS.get(t.lower(), "#6366f1")
                tag_html += f'<span class="tag-chip" style="background:{color};">{t}</span> '

            st.markdown(f"""
            <div style="display:flex;align-items:center;justify-content:space-between;padding:14px 18px;background:var(--bg-card);border:1px solid var(--border);border-radius:12px;margin-bottom:6px;transition:all 0.2s;">
                <div style="flex:1;">
                    <div style="font-weight:600;color:var(--text-primary);font-size:0.95rem;">{nm[:40]}</div>
                    <div style="color:var(--text-secondary);font-size:0.8rem;margin-top:2px;">📱 {pc[:5]} {pc[5:] if len(pc)>5 else pc} &nbsp;·&nbsp; 📍 {ct} &nbsp;·&nbsp; 🔗 {src.title()}</div>
                    <div style="margin-top:4px;">{tag_html}</div>
                </div>
                <div style="margin-left:12px;">
                    <span class="stage-badge stage-{stage}">{stage.replace('_',' ').title()}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

        # Quick WhatsApp action
        phones = [((ld.get("business_name", "") or "there").split()[0], (ld.get("phone", "") or "").replace(" ", ""))]
        valid_phones = [(nm, ph) for nm, ph in phones if ph and is_valid_mobile(ph)]
        if valid_phones:
            nm, ph = valid_phones[0]
            st.markdown(f"""
            <div style="text-align:center;margin-top:16px;">
                <a href="https://wa.me/91{ph}?text=Hi {nm}, this is Yashas. I came across your business and wanted to connect." target="_blank" class="wa-btn wa-btn-bulk">
                    💬 Quick WhatsApp to Latest Lead
                </a>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.info("No leads yet. Start scraping to populate the dashboard!")

    st.markdown('</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
#  📋 LEADS — Modern Table View
# ═══════════════════════════════════════════════════════════════
elif page == "📋 Leads":
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)
    st.markdown("# 📋 Leads Management")

    # Filters
    fc1, fc2, fc3, fc4 = st.columns(4)
    fs = fc1.text_input("🔍 Search", placeholder="Name, phone, city...")
    fst = fc2.selectbox("Stage", ["All"] + STAGES)
    fsrc = fc3.selectbox("Source", ["All", "google_maps", "indiamart", "manual", "website", "imported"])
    fp = fc4.checkbox("📞 Has Phone Only", value=True)

    leads = search_leads(
        query=fs if fs else "",
        stage=fst if fst != "All" else "",
        source=fsrc if fsrc != "All" else "",
        has_phone=fp,
        limit=200
    )

    st.markdown(f"<p style='color:var(--text-muted);margin:8px 0;'>Showing <strong style='color:var(--text-primary);'>{len(leads)}</strong> leads</p>", unsafe_allow_html=True)

    if leads:
        for lead in leads:
            nm = lead.get("business_name", "") or "Unknown"
            pc = (lead.get("phone", "") or "").replace(" ", "")
            ct = lead.get("city", "") or ""
            stage = lead.get("stage", "new")
            src = lead.get("source", "") or ""

            lc1, lc2, lc3, lc4 = st.columns([4, 2, 1.5, 1.5])
            with lc1:
                st.markdown(f"**{nm[:45]}**")
                st.caption(f"📱 {pc[:5]} {pc[5:] if len(pc)>5 else ''} · 📍 {ct} · 🔗 {src.title()}")
            with lc2:
                st.markdown(f"<span class='stage-badge stage-{stage}'>{stage.replace('_',' ').title()}</span>", unsafe_allow_html=True)
            with lc3:
                if pc and is_valid_mobile(pc):
                    msg = f"Hi {nm.split()[0] if nm else 'there'}, this is Yashas. I came across your business and wanted to connect."
                    st.markdown(f'<a href="https://wa.me/91{pc}?text={msg}" target="_blank" class="wa-btn">📱 WhatsApp</a>', unsafe_allow_html=True)
            with lc4:
                if st.button("👁️ View", key=f"v_{lead['id']}"):
                    st.session_state.selected_lead = lead["id"]; st.rerun()
            st.markdown("<hr style='margin:4px 0;border-color:rgba(255,255,255,0.04);'>", unsafe_allow_html=True)

    # Lead Detail Panel
    if st.session_state.selected_lead:
        st.markdown("---")
        lead = get_lead(st.session_state.selected_lead)
        if lead:
            st.markdown(f"### ✏️ {lead.get('business_name','')} — Lead #{lead['id']}")
            if st.button("✕ Close"): st.session_state.selected_lead = None; st.rerun()
            d1, d2, d3 = st.columns(3)
            with d1:
                en = st.text_input("Name", value=lead.get("business_name",""), key="en")
                ep = st.text_input("Phone", value=lead.get("phone",""), key="ep")
                ee = st.text_input("Email", value=lead.get("email",""), key="ee")
            with d2:
                ew = st.text_input("Website", value=lead.get("website",""), key="ew")
                ea = st.text_area("Address", value=lead.get("address",""), key="ea", height=86)
                ec = st.text_input("City", value=lead.get("city",""), key="ec")
            with d3:
                es = st.selectbox("Stage", STAGES, index=STAGES.index(lead.get("stage","new")), key="es2")
                en2 = st.text_area("Notes", value=lead.get("notes",""), key="en2", height=86)
                nt = st.text_input("Add Tag", key="et")

            bc1, bc2, bc3 = st.columns([1,1,2])
            with bc1:
                if st.button("💾 Save", type="primary"):
                    update_lead(lead["id"], {"business_name":en,"phone":ep,"email":ee,"website":ew,"address":ea,"city":ec,"stage":es,"notes":en2})
                    if nt:
                        for t in nt.split(","):
                            if t.strip(): add_tag(lead["id"], t.strip())
                    st.success("Saved!"); st.rerun()
            with bc2:
                pc2 = (lead.get("phone","") or "").replace(" ","")
                if pc2 and is_valid_mobile(pc2):
                    msg = f"Hi {en.split()[0] if en else 'there'}, this is Yashas. I came across your business and wanted to connect. Would you be open to a quick 5-min chat?"
                    st.markdown(f'<a href="https://wa.me/91{pc2}?text={msg}" target="_blank" class="wa-btn wa-btn-bulk">📱 WhatsApp Send</a>', unsafe_allow_html=True)
            with bc3:
                if st.button("🗑️ Delete Lead"): delete_lead(lead["id"]); st.session_state.selected_lead=None; st.rerun()

            wh = get_whatsapp_history(lead["id"])
            if wh:
                st.markdown("#### 📜 WhatsApp History")
                for m in wh[:5]:
                    st.caption(f"**{m['status']}** — {m['sent_at']}")
                    st.code(m["message"])
    st.markdown('</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
#  🔍 SCRAPER
# ═══════════════════════════════════════════════════════════════
elif page == "🔍 Scraper":
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)
    st.markdown("# 🔍 Scraper")
    s1, s2 = st.columns(2)
    sq = s1.text_input("Query", value="ayurvedic manufacturers")
    sc = s1.text_input("City", value=DEFAULT_CITY)
    ss = s2.multiselect("Sources", ["maps","indiamart","justdial","tradeindia","website"], default=["maps","indiamart"])
    sm = s2.slider("Max per Source", 10, 500, 50)
    sp = s1.text_input("Proxy")
    at = s2.text_input("Auto-tag")
    auto_save = s1.checkbox("Auto-save to DB", value=True)

    if st.button("🚀 Start Scraping", type="primary", use_container_width=True):
        if not ss: st.error("Select a source!")
        else:
            create_scrape_job(sq, sc, ",".join(ss))
            all_results = []; logs = []
            prog = st.progress(0); stat = st.empty(); log_area = st.empty()
            for idx, src in enumerate(ss):
                prog.progress(idx/len(ss)); stat.text(f"⏳ Scraping {src.upper()}..."); logs.append(f"⏳ {src.upper()}...")
                log_area.code("\n".join(logs), language=None)
                try:
                    from scrapers import scrape_maps, scrape_justdial, scrape_indiamart, scrape_tradeindia
                    from scrapers.website_scraper import scrape_websites
                    if src=="maps": r = scrape_maps(sq, sc, sm, True, sp)
                    elif src=="justdial": r = scrape_justdial(sq, sc, sm, True, sp)
                    elif src=="indiamart": r = scrape_indiamart(sq, sc, sm, True, sp)
                    elif src=="tradeindia": r = scrape_tradeindia(sq, sc, sm, True, sp)
                    elif src=="website": w=[x for x in all_results if x.get("website")]; r = scrape_websites(w,20) if w else []
                    else: r=[]
                    all_results.extend(r)
                    logs.append(f"✅ {src.upper()}: {sum(1 for x in r if x.get('phone'))} phones found")
                except Exception as e: logs.append(f"❌ {src}: {str(e)[:60]}")
                log_area.code("\n".join(logs), language=None)
            prog.progress(1.0)
            from exporter import deduplicate_results
            deduped = deduplicate_results(all_results)
            if auto_save and deduped:
                tags = [t.strip() for t in at.split(",") if t.strip()]
                saved = 0
                for ld in deduped:
                    if ld.get("phone"):
                        lid = add_lead({"business_name":ld.get("business_name",""),"phone":ld.get("phone",""),"address":ld.get("address",""),"city":ld.get("city",sc),"source":ld.get("source",""),"website":ld.get("website","")})
                        if lid: saved += 1
                        for t in tags:
                            if lid: add_tag(lid, t)
                st.success(f"🎉 Found {len(deduped)}, saved {saved} to DB!")
            if deduped:
                df = pd.DataFrame(deduped)
                st.dataframe(df[["business_name","phone","address","source","website"]], use_container_width=True, hide_index=True)
                st.download_button("📥 Download CSV", df.to_csv(index=False), file_name=f"leads_{int(time.time())}.csv", mime="text/csv")
    st.markdown('</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
#  🔎 REVERSE LOOKUP
# ═══════════════════════════════════════════════════════════════
elif page == "🔎 Reverse Lookup":
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)
    st.markdown("# 🔎 Reverse Phone Lookup")
    r1, r2 = st.columns([2,1])
    lp = r1.text_input("Phone Number", placeholder="98765 43210")
    if r2.button("🔍 Lookup", type="primary"):
        pc = re.sub(r'[^\d]','',lp)
        if pc.startswith('91') and len(pc)==12: pc=pc[2:]
        if pc.startswith('0') and len(pc)==11: pc=pc[1:]
        if not pc or not is_valid_mobile(pc): st.error("Invalid phone!")
        else:
            with st.spinner("Searching..."):
                results = {}
                try:
                    from playwright.sync_api import sync_playwright
                    from bypass import create_stealth_context
                    with sync_playwright() as p:
                        browser, ctx, pg, fp = create_stealth_context(p)
                        pg.goto(f'https://www.google.com/search?q=%22{pc}%22+contact', wait_until="commit", timeout=30000)
                        pg.wait_for_timeout(4000)
                        body = pg.inner_text("body"); html = pg.content()
                        results["google"] = [l.strip() for l in body.split("\n") if pc in l and len(l.strip())>20][:10]
                        results["social"] = list(set(re.findall(r'href="(https?://(?:www\.)?(?:facebook|linkedin|instagram|twitter)[^"]*)"', html)))[:5]
                        results["emails"] = list(set(re.findall(r'[\w.-]+@[\w.-]+\.\w+', html)))[:5]
                        time.sleep(2)
                        pg.goto(f"https://wa.me/91{pc}", wait_until="commit", timeout=20000)
                        pg.wait_for_timeout(4000)
                        wb = pg.inner_text("body").lower()
                        results["whatsapp"] = "✅ Active" if "chat on whatsapp" in wb or "open whatsapp" in wb else "❌ Not found"
                        browser.close()
                except Exception as e: results["error"] = str(e)[:80]
                save_reverse_lookup(pc, "lookup", results)

            st.markdown(f"### Results for {pc[:5]} {pc[5:]}")
            if results.get("whatsapp"): st.markdown(f"**WhatsApp:** {results['whatsapp']}")
            if results.get("emails"): st.markdown("**📧 Emails:** " + ", ".join(results["emails"]))
            if results.get("social"): st.markdown("**📱 Social:** " + ", ".join([f"[{l}]({l})" for l in results["social"]]))
            if results.get("google"):
                st.markdown("**🔍 Mentions:**")
                for m in results["google"]: st.markdown(f"- {m[:120]}")
    st.markdown('</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
#  📊 PIPELINE — Kanban Board
# ═══════════════════════════════════════════════════════════════
elif page == "📊 Pipeline":
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)
    st.markdown("# 📊 Pipeline")

    s = get_stats()
    active_stages = [stg for stg in STAGES if s["stages"].get(stg, 0) > 0] or STAGES[:4]

    # Kanban-style horizontal view
    num_cols = min(len(active_stages), 4)
    for row_start in range(0, len(active_stages), num_cols):
        row_stages = active_stages[row_start:row_start + num_cols]
        cols = st.columns(len(row_stages))
        for i, stage in enumerate(row_stages):
            with cols[i]:
                cnt = s["stages"].get(stage, 0)
                leads_in_stage = search_leads(stage=stage, limit=50)
                st.markdown(f"""
                <div class="kanban-col">
                    <div class="kanban-header">
                        <span class="stage-badge stage-{stage}" style="font-size:0.7rem;">{stage.replace('_',' ').title()}</span>
                        <span class="kanban-count">{cnt}</span>
                    </div>
                """, unsafe_allow_html=True)
                for ld in leads_in_stage[:8]:
                    nm = (ld.get("business_name", "?") or "?")[:30]
                    pc = (ld.get("phone", "") or "")[:12]
                    st.markdown(f"""
                    <div class="kanban-card">
                        <div style="font-weight:600;color:var(--text-primary);font-size:0.82rem;">{nm}</div>
                        <div style="color:var(--text-muted);font-size:0.72rem;margin-top:2px;">📱 {pc}</div>
                    </div>
                    """, unsafe_allow_html=True)
                    ns = st.selectbox("→", STAGES, index=STAGES.index(stage), key=f"pp_{ld['id']}", label_visibility="collapsed")
                    if ns != stage:
                        update_lead(ld["id"], {"stage": ns})
                        log_activity(ld["id"], "stage_change", f"{stage}→{ns}")
                        st.rerun()
                if cnt > 8:
                    st.markdown(f"<p style='color:var(--text-muted);font-size:0.75rem;text-align:center;'>+{cnt-8} more</p>", unsafe_allow_html=True)
                st.markdown("</div>", unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
#  💬 WHATSAPP — Cold Outreach
# ═══════════════════════════════════════════════════════════════
elif page == "💬 WhatsApp":
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)
    st.markdown("# 💬 WhatsApp Cold Outreach")

    templates = get_templates()
    ws1, ws2 = st.columns([2,1])

    with ws1:
        st.markdown("#### 📝 Templates")
        if templates:
            for tpl in templates:
                st.markdown(f"""
                <div style="background:var(--bg-card);border:1px solid var(--border);border-radius:12px;padding:14px;margin-bottom:8px;">
                    <div style="font-weight:600;color:var(--text-primary);">{tpl['name']}</div>
                    <div style="color:var(--text-secondary);font-size:0.82rem;margin-top:4px;">{tpl['message'][:120]}...</div>
                </div>
                """, unsafe_allow_html=True)
        with st.form("new_template"):
            tn = st.text_input("Template Name")
            tm = st.text_area("Message (use {name} for personalization)")
            tc = st.selectbox("Category", ["cold", "followup", "referral"])
            if st.form_submit_button("💾 Save Template"):
                save_template(tn, tm, tc)
                st.success("Template saved!"); st.rerun()

    with ws2:
        st.markdown("#### 📊 Stats")
        wa = get_whatsapp_stats()
        st.metric("Total Sent", wa["total"])
        st.metric("Sent Today", wa.get("today", 0))

        st.markdown("#### 🚀 Bulk Send")
        st.markdown("""
        <div style="background:var(--bg-card);border:1px solid var(--border);border-radius:12px;padding:16px;">
            <p style="color:var(--text-secondary);font-size:0.85rem;">Select leads and template to send personalized WhatsApp messages in bulk.</p>
        </div>
        """, unsafe_allow_html=True)

        leads_with_phone = search_leads(has_phone=True, stage="new", limit=50)
        if leads_with_phone:
            selected = st.multiselect(
                "Select Leads",
                options=[(l["id"], f"{l.get('business_name','?')[:30]} — {l.get('phone','')[:12]}") for l in leads_with_phone],
                format_func=lambda x: x[1]
            )
            template_names = [t["name"] for t in templates] if templates else ["Cold Introduction"]
            chosen_tpl = st.selectbox("Template", template_names)

            if st.button("🚀 Send WhatsApp Messages", type="primary", use_container_width=True):
                tpl_msg = next((t["message"] for t in templates if t["name"] == chosen_tpl), "")
                sent = 0
                for lid, label in selected:
                    lead = get_lead(lid)
                    if lead and lead.get("phone"):
                        phone = (lead["phone"] or "").replace(" ", "")
                        name = (lead.get("business_name", "there") or "there").split()[0]
                        msg = tpl_msg.replace("{name}", name)
                        wa_url = f"https://wa.me/91{phone}?text={msg}"
                        log_whatsapp_send(lid, phone, msg, "sent")
                        st.markdown(f'<a href="{wa_url}" target="_blank" class="wa-btn">📱 {lead.get("business_name","")[:25]}</a><br>', unsafe_allow_html=True)
                        sent += 1
                        time.sleep(0.5)
                st.success(f"✅ Ready to send {sent} messages!")
        else:
            st.info("No new leads with phone numbers available")
    st.markdown('</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
#  ⚙️ BYPASS
# ═══════════════════════════════════════════════════════════════
elif page == "⚙️ Bypass":
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)
    st.markdown("# ⚙️ Auto Bypass Engine")
    from bypass import get_bypass_stats
    bp = get_bypass_stats()
    bc1, bc2, bc3, bc4 = st.columns(4)
    bc1.metric("User Agents", bp["user_agents"])
    bc2.metric("Fingerprints", bp["fingerprints"])
    bc3.metric("Cities", bp["cities"])
    bc4.metric("Rate-Limited", bp["rate_limiter_domains"])

    st.markdown("---")
    st.markdown("#### 🛡️ Anti-Detection Features")
    features = [
        ("UA Rotation", "14 desktop + mobile user agents"),
        ("Fingerprinting", "Random viewport, platform, languages"),
        ("Stealth", "Playwright-stealth integration"),
        ("Proxy Pool", "Health-tracked rotation"),
        ("Rate Limiting", "Per-domain jitter & backoff"),
        ("CAPTCHA Detection", "Auto backoff on challenge"),
        ("Retry", "Exponential backoff strategy"),
        ("Geo Spoofing", "14 Indian cities"),
    ]
    feat_cols = st.columns(4)
    for i, (name, desc) in enumerate(features):
        with feat_cols[i % 4]:
            st.markdown(f"""
            <div style="background:var(--bg-card);border:1px solid var(--border);border-radius:12px;padding:16px;margin-bottom:8px;">
                <div style="font-size:1.2rem;">✅</div>
                <div style="font-weight:600;color:var(--text-primary);font-size:0.9rem;margin-top:4px;">{name}</div>
                <div style="color:var(--text-secondary);font-size:0.78rem;margin-top:2px;">{desc}</div>
            </div>
            """, unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════
#  📥 IMPORT/EXPORT
# ═══════════════════════════════════════════════════════════════
elif page == "📥 Import/Export":
    st.markdown('<div class="fade-in">', unsafe_allow_html=True)
    st.markdown("# 📥 Import & Export")
    ic1, ic2 = st.columns(2)
    with ic1:
        st.markdown("#### 📥 Import CSV")
        up = st.file_uploader("Upload CSV file", type=["csv"])
        imp_src = st.text_input("Source Label", value="imported")
        if up and st.button("📥 Import", type="primary"):
            df = pd.read_csv(up)
            leads = []
            for _, row in df.iterrows():
                ph = re.sub(r'[^\d]','',str(row.get("phone",row.get("Phone",""))))
                if ph.startswith('91') and len(ph)==12: ph=ph[2:]
                if ph.startswith('0') and len(ph)==11: ph=ph[1:]
                if ph and is_valid_mobile(ph):
                    leads.append({"business_name":str(row.get("business_name",row.get("Business Name",""))),"phone":f"{ph[:5]} {ph[5:]}","email":str(row.get("email","")),"website":str(row.get("website","")),"address":str(row.get("address","")),"city":str(row.get("city","")),"source":imp_src})
            n = bulk_add_leads(leads)
            st.success(f"✅ Imported {n} leads from {len(df)} rows!")
    with ic2:
        st.markdown("#### 📤 Export Data")
        es = st.selectbox("Stage Filter", ["All"]+STAGES, key="ees")
        ex = st.selectbox("Source Filter", ["All","google_maps","indiamart","manual"], key="exs")
        if st.button("📤 Export", type="primary"):
            leads = search_leads(stage=es if es!="All" else "", source=ex if ex!="All" else "", has_phone=True, limit=10000)
            if leads:
                csv = pd.DataFrame(leads).to_csv(index=False)
                st.download_button(f"📥 Download {len(leads)} leads", csv, file_name=f"leads_{datetime.now().strftime('%Y%m%d')}.csv", mime="text/csv")
            else:
                st.info("No leads match the filters")
    st.markdown('</div>', unsafe_allow_html=True)

# ─── FOOTER ──
st.markdown("<div style='text-align:center;padding:24px 0 12px 0;color:var(--text-muted);font-size:0.7rem;'>⚡ LeadFlow v4.0 — Built with Streamlit · Plotly · Playwright Stealth · Yashas</div>", unsafe_allow_html=True)
