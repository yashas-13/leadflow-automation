"""
Auto Bypass Engine — anti-detection, proxy rotation, fingerprint randomization,
CAPTCHA detection, rate limit evasion.
"""
import random
import time
import hashlib
import json
import os
import threading
from typing import Optional, Dict, List, Tuple
from datetime import datetime, timedelta

# ─── USER AGENT ROTATION ─────────────────────────────────────

DESKTOP_UAS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
]

MOBILE_UAS = [
    "Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; Pixel 8 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; Redmi Note 13 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Linux; Android 13; SM-A546B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; vivo V30) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
]

ALL_UAS = DESKTOP_UAS + MOBILE_UAS

# ─── VIEWPORT SIZES ──────────────────────────────────────────

VIEWPORTS = [
    {"width": 1920, "height": 1080}, {"width": 1366, "height": 768},
    {"width": 1536, "height": 864}, {"width": 1440, "height": 900},
    {"width": 1280, "height": 720}, {"width": 2560, "height": 1440},
    {"width": 360, "height": 800},  {"width": 393, "height": 873},
    {"width": 412, "height": 915},  {"width": 375, "height": 812},
]

# ─── LOCATIONS (Indian cities with lat/lng) ──────────────────

INDIAN_CITIES = [
    ("Delhi", 28.6139, 77.2090), ("Mumbai", 19.0760, 72.8777),
    ("Bangalore", 12.9716, 77.5946), ("Chennai", 13.0827, 80.2707),
    ("Kolkata", 22.5726, 88.3639), ("Hyderabad", 17.3850, 78.4867),
    ("Pune", 18.5204, 73.8567), ("Ahmedabad", 23.0225, 72.5714),
    ("Jaipur", 26.9124, 75.7873), ("Lucknow", 26.8467, 80.9462),
    ("Chandigarh", 30.7333, 76.7794), ("Kochi", 9.9312, 76.2673),
    ("Indore", 22.7196, 75.8577), ("Bhopal", 23.2599, 77.4126),
]

# ─── BROWSER FINGERPRINTS ────────────────────────────────────

FINGERPRINTS = [
    {"platform": "Win32", "languages": ["en-US", "en"], "vendor": "Google Inc."},
    {"platform": "MacIntel", "languages": ["en-US", "en"], "vendor": "Google Inc."},
    {"platform": "Linux x86_64", "languages": ["en-US", "en"], "vendor": "Google Inc."},
    {"platform": "Linux armv81", "languages": ["en-IN", "en-US", "en"], "vendor": "Google Inc."},
    {"platform": "iPhone", "languages": ["en-IN", "en"], "vendor": "Apple Computer, Inc."},
]


# ─── PROXY MANAGER ───────────────────────────────────────────

class ProxyManager:
    """Thread-safe proxy manager with health tracking and rotation."""

    def __init__(self, proxy_file: str = "proxies.txt"):
        self.proxy_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), proxy_file)
        self.proxies: List[str] = []
        self.health: Dict[str, Dict] = {}  # proxy -> {failures, last_ok, last_fail}
        self.lock = threading.Lock()
        self.load_proxies()

    def load_proxies(self):
        try:
            with open(self.proxy_file) as f:
                self.proxies = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        except FileNotFoundError:
            self.proxies = []

    def get_proxy(self, mode: str = "direct_first") -> Optional[str]:
        """Get next proxy. Modes: direct_first, rotate, random."""
        with self.lock:
            if mode == "direct_first":
                return None  # First call is always direct
            healthy = [p for p in self.proxies
                       if self.health.get(p, {}).get("failures", 0) < 5]
            if healthy:
                # Weighted selection: prefer recently successful proxies
                weights = []
                for p in healthy:
                    h = self.health.get(p, {})
                    last_ok = h.get("last_ok")
                    if last_ok:
                        age = (datetime.now() - datetime.fromisoformat(last_ok)).seconds
                        weights.append(max(1, 100 - age))
                    else:
                        weights.append(50)
                return random.choices(healthy, weights=weights, k=1)[0]
            return None

    def report_success(self, proxy: Optional[str]):
        if proxy:
            with self.lock:
                self.health.setdefault(proxy, {})["failures"] = 0
                self.health[proxy]["last_ok"] = datetime.now().isoformat()

    def report_failure(self, proxy: Optional[str]):
        if proxy:
            with self.lock:
                h = self.health.setdefault(proxy, {})
                h["failures"] = h.get("failures", 0) + 1
                h["last_fail"] = datetime.now().isoformat()

    def report_captcha(self, proxy: Optional[str]):
        if proxy:
            with self.lock:
                h = self.health.setdefault(proxy, {})
                h["failures"] = h.get("failures", 0) + 10  # Heavy penalty
                h["last_fail"] = datetime.now().isoformat()

    def get_status(self) -> Dict:
        with self.lock:
            healthy = sum(1 for p in self.proxies
                         if self.health.get(p, {}).get("failures", 0) < 5)
            return {"total": len(self.proxies), "healthy": healthy,
                    "unhealthy": len(self.proxies) - healthy}


proxy_manager = ProxyManager()


# ─── RATE LIMITER ────────────────────────────────────────────

class RateLimiter:
    """Per-domain rate limiter with jitter."""

    def __init__(self):
        self.last_request: Dict[str, float] = {}
        self.lock = threading.Lock()

    def wait(self, domain: str, min_delay: float = 2.0, max_delay: float = 5.0):
        """Wait appropriate time before next request to domain."""
        jitter = random.uniform(min_delay, max_delay)
        with self.lock:
            last = self.last_request.get(domain, 0)
            elapsed = time.time() - last
            if elapsed < jitter:
                time.sleep(jitter - elapsed)
            self.last_request[domain] = time.time()

    def get_stats(self) -> Dict:
        with self.lock:
            return {d: time.time() - t for d, t in self.last_request.items()}


rate_limiter = RateLimiter()


# ─── FINGERPRINT BUILDER ─────────────────────────────────────

def get_random_fingerprint() -> Dict:
    """Get a randomized browser fingerprint."""
    ua = random.choice(ALL_UAS)
    is_mobile = any(m in ua for m in ["Android", "iPhone", "Mobile"])
    viewport = random.choice(VIEWPORTS) if not is_mobile else {"width": 360, "height": 800}
    fp = random.choice(FINGERPRINTS)
    city = random.choice(INDIAN_CITIES)

    return {
        "user_agent": ua,
        "viewport": viewport,
        "platform": fp["platform"],
        "languages": fp["languages"],
        "vendor": fp["vendor"],
        "geolocation": {"latitude": city[1], "longitude": city[2]},
        "city": city[0],
        "timezone": "Asia/Kolkata",
    }


def get_browser_args() -> List[str]:
    """Get randomized Chromium launch args."""
    args = [
        "--no-sandbox",
        "--disable-setuid-sandbox",
        "--disable-dev-shm-usage",
        "--disable-blink-features=AutomationControlled",
        "--disable-infobars",
        "--window-size=1920,1080",
        "--disable-background-timer-throttling",
        "--disable-backgrounding-occluded-windows",
        "--disable-renderer-backgrounding",
    ]
    # Randomly add some extra flags
    extras = [
        "--disable-extensions",
        "--disable-gpu",
        "--disable-software-rasterizer",
        "--lang=en-IN",
    ]
    args.extend(random.sample(extras, k=random.randint(1, len(extras))))
    return args


# ─── CAPTCHA DETECTOR ────────────────────────────────────────

CAPTCHA_SIGNATURES = [
    "unusual traffic", "captcha", "verify you are human",
    "are you a robot", "security check", "access denied",
    "please complete the security check", "challenge-platform",
    "recaptcha", "hcaptcha", "cf-challenge",
]


def detect_captcha(text: str) -> bool:
    """Check if page text contains CAPTCHA/block signatures."""
    lower = text.lower()
    return any(sig in lower for sig in CAPTCHA_SIGNATURES)


# ─── STEALTH LAUNCHER ────────────────────────────────────────

def create_stealth_context(playwright, proxy: Optional[str] = None,
                           headless: bool = True) -> Tuple:
    """
    Create a fully randomized, anti-detection browser context.
    Returns (browser, context, page, fingerprint).
    """
    from playwright_stealth import Stealth

    fp = get_random_fingerprint()
    stealth = Stealth()

    launch_args = {
        "headless": headless,
        "args": get_browser_args(),
    }
    if proxy:
        launch_args["proxy"] = {"server": f"http://{proxy}"}

    browser = playwright.chromium.launch(**launch_args)
    context = browser.new_context(
        user_agent=fp["user_agent"],
        viewport=fp["viewport"],
        locale="en-IN",
        timezone_id=fp["timezone"],
        geolocation=fp["geolocation"],
        permissions=["geolocation"],
        extra_http_headers={
            "Accept-Language": ",".join(fp["languages"]) + ",en;q=0.9",
        },
    )
    page = context.new_page()
    stealth.apply_stealth_sync(page)

    # Override navigator properties
    js_code = (
        "Object.defineProperty(navigator, 'platform', {get: () => '" + fp["platform"] + "'});\n"
        "Object.defineProperty(navigator, 'vendor', {get: () => '" + fp["vendor"] + "'});\n"
        "Object.defineProperty(navigator, 'languages', {get: () => " + json.dumps(fp["languages"]) + "});\n"
        "Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});\n"
        "window.chrome = { runtime: {} };"
    )
    page.add_init_script(js_code)

    return browser, context, page, fp


# ─── SMART REQUEST HANDLER ───────────────────────────────────

def smart_goto(page, url: str, max_retries: int = 3,
               proxy_mgr: Optional[ProxyManager] = None,
               rate_limiter_inst: Optional[RateLimiter] = None) -> bool:
    """
    Navigate to URL with auto-retry, CAPTCHA detection, and rate limiting.
    Returns True if page loaded successfully.
    """
    from urllib.parse import urlparse
    domain = urlparse(url).netloc

    for attempt in range(max_retries):
        # Rate limit
        if rate_limiter_inst:
            rate_limiter_inst.wait(domain, min_delay=1.5, max_delay=4.0)

        try:
            page.goto(url, wait_until="commit", timeout=45000)
            page.wait_for_timeout(random.randint(4000, 8000))

            body = page.inner_text("body")
            if detect_captcha(body):
                print(f"[Bypass] CAPTCHA detected on {domain} (attempt {attempt+1})")
                if proxy_mgr:
                    proxy_mgr.report_captcha(None)
                time.sleep(random.uniform(10, 20))
                continue

            if proxy_mgr:
                proxy_mgr.report_success(None)
            return True

        except Exception as e:
            print(f"[Bypass] Navigation error on {domain}: {str(e)[:60]}")
            time.sleep(random.uniform(3, 7))

    return False


def extract_phones_smart(page) -> List[str]:
    """Extract phone numbers from a page using multiple strategies."""
    from phone_extractor import is_valid_mobile
    import re

    phones = set()

    # Strategy 1: tel: links
    tel_links = page.eval_on_selector_all(
        'a[href^="tel:"]',
        'els => els.map(e => e.href.replace("tel:", ""))'
    )
    for raw in tel_links:
        digits = re.sub(r'[^\d]', '', raw)
        if digits.startswith('91') and len(digits) == 12:
            digits = digits[2:]
        if len(digits) == 10 and is_valid_mobile(digits):
            phones.add(digits)

    # Strategy 2: data-contact attributes
    try:
        data_contacts = page.eval_on_selector_all(
            '[data-contact]',
            'els => els.map(e => e.getAttribute("data-contact"))'
        )
        for raw in data_contacts:
            if raw:
                digits = re.sub(r'[^\d]', '', raw)
                if digits.startswith('91') and len(digits) == 12:
                    digits = digits[2:]
                if len(digits) == 10 and is_valid_mobile(digits):
                    phones.add(digits)
    except Exception:
        pass

    # Strategy 3: visible text pattern matching
    text = page.inner_text("body")
    # Maps format: "73035 06095"
    for m in re.finditer(r'(\d{5})\s(\d{5})', text):
        candidate = m.group(1) + m.group(2)
        if candidate[0] in '6789' and len(set(candidate)) > 2 and candidate[:5] != candidate[5:]:
            phones.add(candidate)

    # Direct 10-digit
    for m in re.finditer(r'(?<!\d)([6-9]\d{9})(?!\d)', text):
        if is_valid_mobile(m.group(1)):
            phones.add(m.group(1))

    # Strategy 4: JSON-LD structured data
    try:
        scripts = page.eval_on_selector_all(
            'script[type="application/ld+json"]',
            'els => els.map(e => e.textContent)'
        )
        for script in scripts:
            if script and "telephone" in script.lower():
                for m in re.finditer(r'"telephone"\s*:\s*"([^"]+)"', script):
                    digits = re.sub(r'[^\d]', '', m.group(1))
                    if digits.startswith('91') and len(digits) == 12:
                        digits = digits[2:]
                    if len(digits) == 10 and is_valid_mobile(digits):
                        phones.add(digits)
    except Exception:
        pass

    return sorted(phones)


# ─── BYPASS STATS ────────────────────────────────────────────

def get_bypass_stats() -> Dict:
    return {
        "proxy_status": proxy_manager.get_status(),
        "rate_limiter_domains": len(rate_limiter.last_request),
        "user_agents": len(ALL_UAS),
        "fingerprints": len(FINGERPRINTS),
        "cities": len(INDIAN_CITIES),
    }
