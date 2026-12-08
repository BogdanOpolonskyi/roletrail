#!/usr/bin/env python3
"""PM Job Hunt tracker: local-only server (stdlib + SQLite, no dependencies).

Run:  python3 server.py        ->  http://127.0.0.1:8788
"""
import csv
import html
import io
import json
import os
import re
import shutil
import sqlite3
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timedelta
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
DB_PATH = os.path.join(DATA, "tracker.db")
SNAP_DIR = os.path.join(DATA, "snapshots")
LOGO_DIR = os.path.join(DATA, "logos")
BACKUP_DIR = os.path.join(ROOT, "backups")
STATIC = os.path.join(ROOT, "static")
HOST = "127.0.0.1"
PORT = int(os.environ.get("PORT", "8788"))
# Demo build: fictional data only, no outbound network, no background fetching.
DEMO = True
TZ = ZoneInfo("Europe/Prague")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36"

for d in (DATA, SNAP_DIR, LOGO_DIR, BACKUP_DIR):
    os.makedirs(d, exist_ok=True)


def load_env():
    p = os.path.join(ROOT, ".env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()


def now_iso():
    return datetime.now(TZ).isoformat(timespec="seconds")


def today():
    return datetime.now(TZ).date().isoformat()


# ---------------------------------------------------------------- database

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS opportunities (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  company TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL DEFAULT '',
  team TEXT DEFAULT '',
  job_url TEXT DEFAULT '',
  source_urls TEXT DEFAULT '[]',
  req_id TEXT DEFAULT '',
  company_website TEXT DEFAULT '',
  logo TEXT DEFAULT '',
  role_family TEXT DEFAULT '',
  classification TEXT NOT NULL DEFAULT 'catalogue',
  prev_classification TEXT DEFAULT '',
  posting_status TEXT DEFAULT 'unknown',
  location_text TEXT DEFAULT '',
  work_mode TEXT DEFAULT 'unclear',
  geo_eligibility TEXT DEFAULT 'unknown',
  geo_evidence TEXT DEFAULT '',
  verify_question TEXT DEFAULT '',
  unsuitable_reason TEXT DEFAULT '',
  archive_reason TEXT DEFAULT '',
  priority_score INTEGER,
  priority_explanation TEXT DEFAULT '',
  research_confidence TEXT DEFAULT 'low',
  comp_min REAL,
  comp_max REAL,
  comp_currency TEXT DEFAULT '',
  comp_period TEXT DEFAULT 'month',
  comp_basis TEXT DEFAULT 'unknown',
  comp_note TEXT DEFAULT '',
  app_status TEXT NOT NULL DEFAULT 'not_started',
  app_date TEXT DEFAULT '',
  app_origin TEXT DEFAULT '',
  contact TEXT DEFAULT '',
  channel TEXT DEFAULT '',
  next_step TEXT DEFAULT '',
  next_step_date TEXT DEFAULT '',
  interview_details TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  date_added TEXT,
  published_at TEXT DEFAULT '',
  last_verified TEXT DEFAULT '',
  archived_at TEXT DEFAULT '',
  research TEXT DEFAULT '{}',
  is_sample INTEGER DEFAULT 0,
  created_at TEXT,
  updated_at TEXT
);

CREATE TABLE IF NOT EXISTS activities (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  opp_id INTEGER NOT NULL REFERENCES opportunities(id) ON DELETE CASCADE,
  date TEXT NOT NULL,
  kind TEXT DEFAULT 'note',
  text TEXT NOT NULL,
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  opp_id INTEGER NOT NULL REFERENCES opportunities(id) ON DELETE CASCADE,
  url TEXT DEFAULT '',
  captured_at TEXT,
  status TEXT,
  reason TEXT DEFAULT '',
  method TEXT DEFAULT '',
  title TEXT DEFAULT '',
  text TEXT DEFAULT '',
  raw_file TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS import_rows (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  opp_id INTEGER REFERENCES opportunities(id) ON DELETE CASCADE,
  filename TEXT,
  row_json TEXT,
  unmapped_json TEXT,
  imported_at TEXT
);

CREATE TABLE IF NOT EXISTS feed_sources (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  kind TEXT NOT NULL,
  config TEXT DEFAULT '{}',
  website TEXT DEFAULT '',
  enabled INTEGER DEFAULT 1,
  last_run TEXT DEFAULT '',
  last_status TEXT DEFAULT '',
  last_message TEXT DEFAULT '',
  created_at TEXT
);

CREATE TABLE IF NOT EXISTS leads (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id INTEGER REFERENCES feed_sources(id) ON DELETE SET NULL,
  ext_id TEXT NOT NULL,
  company TEXT DEFAULT '',
  title TEXT DEFAULT '',
  location TEXT DEFAULT '',
  work_mode TEXT DEFAULT '',
  url TEXT DEFAULT '',
  posted_at TEXT DEFAULT '',
  description TEXT DEFAULT '',
  comp_text TEXT DEFAULT '',
  geo_hint TEXT DEFAULT 'unclear',
  geo_hint_reason TEXT DEFAULT '',
  first_seen TEXT,
  last_seen TEXT,
  status TEXT DEFAULT 'new',
  opp_id INTEGER,
  still_listed INTEGER DEFAULT 1,
  UNIQUE(source_id, ext_id)
);

CREATE TABLE IF NOT EXISTS audits (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT,
  kind TEXT,
  title TEXT,
  summary TEXT,
  items TEXT DEFAULT '[]'
);
"""

OPP_FIELDS = [
    "company", "title", "team", "job_url", "source_urls", "req_id", "company_website", "logo", "role_family",
    "classification", "posting_status", "location_text", "work_mode", "geo_eligibility", "geo_evidence",
    "verify_question", "unsuitable_reason", "archive_reason", "priority_score", "priority_explanation",
    "research_confidence", "comp_min", "comp_max", "comp_currency", "comp_period", "comp_basis", "comp_note",
    "app_status", "app_date", "app_origin", "contact", "channel", "next_step", "next_step_date",
    "interview_details", "notes", "date_added", "published_at", "last_verified", "archived_at", "research",
    "is_sample",
]
JSON_FIELDS = {"source_urls", "research"}
CLASSIFICATIONS = ["catalogue", "verify", "unsuitable", "archive"]
APP_STATUSES = ["not_started", "interested", "applied", "no_answer", "recruiter", "interview", "offer", "declined",
                "rejected", "withdrawn"]
APP_LABEL = {"not_started": "Not started", "interested": "Interested", "applied": "Applied",
             "recruiter": "Recruiter conversation", "interview": "Interview", "offer": "Offer",
             "rejected": "Rejected", "withdrawn": "Withdrawn", "no_answer": "No answer", "declined": "Declined offer"}
CLASS_LABEL = {"catalogue": "Catalogue", "verify": "To Verify", "unsuitable": "Unsuitable", "archive": "Archive"}

DEFAULT_SETTINGS = {
    "profile": {
        "name": "Alex Novak",
        "location": "Prague, Czech Republic",
        "residency": "Czech permanent resident (no sponsorship needed for CZ employment)",
        "work_arrangements": "Remote from Czech Republic; EU / EMEA remote that includes CZ; hybrid in Prague with limited office days.",
        "summary": "Senior PM, ~7 years in product at two fictional companies. Turns unowned areas into products with strategy, metrics and an experimentation practice. Pricing and monetisation, self-serve funnels, A/B testing, marketplace dynamics. Not an engineer. (Demo persona, all data is fictional.)",
        "strengths": "Self-serve funnels and activation, experimentation, pricing and monetisation, marketplaces, stakeholder alignment, data-driven decisions.",
        "gaps": "No formal people management of PMs; limited deep infrastructure background; Head-of-Product scope not yet demonstrated.",
        "languages": "English, Czech",
    },
    "targets": {
        "primary": ["Product Manager", "Senior Product Manager", "Product Owner", "Senior Product Owner"],
        "stretch": ["Lead Product Manager", "Product Lead", "Group Product Manager"],
        "adjacent": ["Product Strategy", "Product Operations", "Technical Project Manager", "Project Manager (product/tech)", "Growth Product Manager"],
        "domains": ["SaaS / PLG", "Automation & no-code", "AI products", "Marketplaces", "E-commerce & travel", "Pricing & monetisation", "Fintech"],
        "compensation_min_monthly": None,
        "compensation_currency": "CZK",
        "compensation_note": "",
        "employment": "Full-time employment preferred; contract (ICO) considered.",
    },
    "insights": {"no_answer_days": 21},
    "display": {"date_format": "dd.mm.yyyy", "timezone": "Europe/Prague", "language": "en"},
    "fx_to_czk": {"CZK": 1, "EUR": 25.0, "USD": 23.0, "GBP": 29.5, "PLN": 5.8, "CHF": 26.0},
    "feeds": {
        "include_keywords": ["product manager", "product owner", "product lead", "group product", "head of product",
                             "product strategy", "product operations", "product ops", "technical project manager",
                             "digital project manager", "software project manager", "it project manager", "technical program manager",
                             "product program manager"],
        "exclude_keywords": ["product marketing", "product designer", "engineer", "intern", "recruit", "hr ", "compensation", "events",
                             "construction", "facility", "clinical", "director", "vice president", "vp ", "associate", "junior",
                             "volunteer", "unpaid", "fluent in german", "german speaking", "french speaking", "oncology", "pharma",
                             "laboratory", "game", "hardware", "erp", "sap", "jde"],
        "auto_fetch_hours": 24,
    },
}


def db():
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


DB_LOCK = threading.RLock()


def init_db():
    with DB_LOCK, db() as c:
        c.executescript(SCHEMA)
        for k, v in DEFAULT_SETTINGS.items():
            c.execute("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (k, json.dumps(v)))
        c.execute("INSERT OR IGNORE INTO settings(key, value) VALUES ('meta', ?)", (json.dumps({"last_auto_fetch": ""}),))
        cols = {r["name"] for r in c.execute("PRAGMA table_info(leads)")}
        for col, ddl in (("contract", "INTEGER DEFAULT 0"), ("employment", "TEXT DEFAULT ''"), ("norm_key", "TEXT DEFAULT ''")):
            if col not in cols:
                c.execute("ALTER TABLE leads ADD COLUMN %s %s" % (col, ddl))


def get_settings(c):
    out = {}
    for r in c.execute("SELECT key, value FROM settings"):
        out[r["key"]] = json.loads(r["value"])
    return out


def row_to_opp(r):
    d = dict(r)
    for f in JSON_FIELDS:
        try:
            d[f] = json.loads(d.get(f) or ("[]" if f == "source_urls" else "{}"))
        except Exception:
            d[f] = [] if f == "source_urls" else {}
    return d


def monthly_czk(o, fx):
    lo, hi = o.get("comp_min"), o.get("comp_max")
    if lo is None and hi is None:
        return None
    vals = [v for v in (lo, hi) if v is not None]
    mid = sum(vals) / len(vals)
    period = o.get("comp_period") or "month"
    factor = {"month": 1, "year": 1 / 12, "day": 21, "hour": 168}.get(period, 1)
    rate = fx.get((o.get("comp_currency") or "CZK").upper())
    if rate is None:
        return None
    return round(mid * factor * rate)


def log_activity(c, opp_id, text, kind="system", date=None):
    c.execute("INSERT INTO activities(opp_id, date, kind, text, created_at) VALUES (?,?,?,?,?)",
              (opp_id, date or today(), kind, text, now_iso()))


# ---------------------------------------------------------------- HTML -> text

class TextExtractor(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section",
             "article", "header", "footer", "table", "blockquote", "pre", "hr"}
    SKIP = {"script", "style", "noscript", "svg", "nav", "iframe", "template", "head", "form", "button"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        if tag in self.SKIP:
            self.skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "li" and not self.skip:
            self.parts.append("• ")
        if tag in ("h1", "h2", "h3", "h4") and not self.skip:
            self.parts.append("\n## " if tag in ("h1", "h2") else "\n### ")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if not self.skip:
            self.parts.append(data)

    def text(self):
        t = "".join(self.parts)
        t = re.sub(r"[ \t\r\f\v]+", " ", t)
        t = re.sub(r" *\n *", "\n", t)
        t = re.sub(r"\n{3,}", "\n\n", t)
        return t.strip()


def html_to_text(h):
    p = TextExtractor()
    try:
        p.feed(h or "")
        p.close()
    except Exception:
        pass
    return p.text(), p.title.strip()


# ---------------------------------------------------------------- HTTP helpers

def http_get(url, timeout=25, accept="*/*", data=None, headers=None):
    if DEMO:
        raise RuntimeError("Network access is disabled in the demo build")
    hdrs = {"User-Agent": UA, "Accept": accept, "Accept-Language": "en,cs;q=0.8"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs, data=data)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read()
        ctype = resp.headers.get("Content-Type", "")
        final = resp.geturl()
        charset = "utf-8"
        m = re.search(r"charset=([\w-]+)", ctype)
        if m:
            charset = m.group(1)
        return resp.status, body, ctype, final, charset


def http_json(url, timeout=30, data=None, headers=None):
    status, body, _, _, charset = http_get(url, timeout=timeout, accept="application/json", data=data, headers=headers)
    return json.loads(body.decode(charset, "replace"))


# ---------------------------------------------------------------- ATS adapters

def ashby_jobs(board):
    d = http_json("https://api.ashbyhq.com/posting-api/job-board/%s?includeCompensation=true" % urllib.parse.quote(board))
    out = []
    for j in d.get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location") or ""] + [s.get("location", "") for s in (j.get("secondaryLocations") or []) if isinstance(s, dict)]
        comp = j.get("compensation") or {}
        out.append({
            "ext_id": j.get("id"), "title": j.get("title", ""), "location": " · ".join([l for l in locs if l]),
            "work_mode": (j.get("workplaceType") or "") + (" (remote allowed)" if j.get("isRemote") and (j.get("workplaceType") or "").lower() != "remote" else ""),
            "url": j.get("jobUrl", ""), "posted_at": (j.get("publishedAt") or "")[:10],
            "description": j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml", ""))[0],
            "comp_text": comp.get("compensationTierSummary") or comp.get("scrapeableCompensationSalarySummary") or "",
            "team": " / ".join([x for x in (j.get("department"), j.get("team")) if x]),
            "employment": j.get("employmentType") or "",
        })
    return out


def greenhouse_jobs(board):
    d = http_json("https://boards-api.greenhouse.io/v1/boards/%s/jobs?content=true" % urllib.parse.quote(board))
    out = []
    for j in d.get("jobs", []):
        content = html.unescape(j.get("content") or "")
        out.append({
            "ext_id": str(j.get("id")), "title": j.get("title", ""), "location": (j.get("location") or {}).get("name", ""),
            "work_mode": "", "url": j.get("absolute_url", ""),
            "posted_at": (j.get("first_published") or j.get("updated_at") or "")[:10],
            "description": html_to_text(content)[0], "comp_text": "", "req_id": j.get("requisition_id") or "",
            "team": ", ".join(x.get("name", "") for x in (j.get("departments") or [])),
        })
    return out


def lever_jobs(company):
    d = http_json("https://api.lever.co/v0/postings/%s?mode=json" % urllib.parse.quote(company))
    out = []
    for j in d:
        cat = j.get("categories") or {}
        locs = cat.get("allLocations") or [cat.get("location") or ""]
        desc = j.get("descriptionPlain") or ""
        for l in j.get("lists") or []:
            desc += "\n\n## " + l.get("text", "") + "\n" + html_to_text(l.get("content", ""))[0]
        desc += "\n\n" + (j.get("additionalPlain") or "")
        sr = j.get("salaryRange") or {}
        comp = ""
        if sr:
            comp = "%s %s–%s per %s" % (sr.get("currency", ""), sr.get("min", ""), sr.get("max", ""), sr.get("interval", ""))
        ts = j.get("createdAt")
        out.append({
            "ext_id": j.get("id"), "title": j.get("text", ""), "location": " · ".join(locs),
            "work_mode": j.get("workplaceType", ""), "url": j.get("hostedUrl", ""),
            "posted_at": datetime.fromtimestamp(ts / 1000, TZ).date().isoformat() if ts else "",
            "description": desc.strip(), "comp_text": comp, "team": cat.get("team", ""), "employment": cat.get("commitment", ""),
        })
    return out


FETCH_NOTES = {}  # kind -> note about an incomplete fetch, appended to the run summary


def _wanted(title, feeds):
    return not feeds or title_matches(title, feeds)


def linkedin_jobs(cfg, feeds=None):
    """LinkedIn public guest search (no login). Politely paced; stops and keeps what it has if LinkedIn pushes back.
    Descriptions are fetched only for titles that pass the feed filters."""
    days = int(cfg.get("days", 30))
    pages = int(cfg.get("pages", 3))
    queries = cfg.get("queries") or [{"keywords": "product manager", "location": "Czechia"}]
    found, order = {}, []
    problem = ""
    for q in queries:
        for page in range(pages):
            params = {"keywords": q["keywords"], "location": q["location"], "f_TPR": "r%d" % (days * 86400), "start": page * 10}
            if q.get("remote"):
                params["f_WT"] = "2"
            url = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?" + urllib.parse.urlencode(params)
            try:
                _, body, _, _, charset = http_get(url, timeout=25, accept="text/html")
            except urllib.error.HTTPError as e:
                problem = "LinkedIn returned HTTP %s (it may be rate-limiting this connection)" % e.code
                break
            cards = body.decode(charset, "replace").split("<li>")[1:]
            if not cards:
                break
            for card in cards:
                m = re.search(r'data-entity-urn="urn:li:jobPosting:(\d+)"', card)
                if not m or m.group(1) in found:
                    continue
                g = lambda pat: html.unescape(re.sub(r"\s+", " ", (re.search(pat, card, re.S) or [None, ""])[1])).strip()
                title = g(r'base-search-card__title[^>]*>\s*(.*?)\s*<')
                found[m.group(1)] = {
                    "ext_id": m.group(1), "title": title, "company": g(r'base-search-card__subtitle.*?<a[^>]*>\s*(.*?)\s*</a>'),
                    "location": g(r'job-search-card__location[^>]*>\s*(.*?)\s*<'), "work_mode": "Remote" if q.get("remote") else "",
                    "url": "https://www.linkedin.com/jobs/view/" + m.group(1), "posted_at": g(r'<time[^>]*datetime="([^"]+)"')[:10],
                    "description": "", "comp_text": "",
                }
                order.append(m.group(1))
            time.sleep(1.5)
        if problem:
            break
    out = [found[i] for i in order]
    detailed = 0
    for j in out:
        if detailed >= 12 or problem or not _wanted(j["title"], feeds):
            continue
        try:
            _, body, _, _, charset = http_get("https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/" + j["ext_id"], timeout=25, accept="text/html")
            m = re.search(r'show-more-less-html__markup[^>]*>(.*?)</div>', body.decode(charset, "replace"), re.S)
            if m:
                j["description"] = html_to_text(m.group(1))[0]
            detailed += 1
        except urllib.error.HTTPError as e:
            problem = "LinkedIn returned HTTP %s while reading a posting; remaining descriptions skipped" % e.code
        time.sleep(3.0)
    if problem and not out:
        raise RuntimeError(problem)
    FETCH_NOTES["linkedin"] = ("PARTIAL: " + problem + ". ") if problem else ""
    return out


def myproductjobs_jobs(cfg, feeds=None):
    """My Product Jobs (WordPress Job Manager): the site's own public listing endpoint, newest first."""
    max_age = int(cfg.get("max_age_days", 90))
    out, page = [], 1
    while True:
        body = urllib.parse.urlencode({"per_page": 100, "page": page, "search_keywords": "", "search_location": "", "show_pagination": "false"}).encode()
        d = http_json("https://www.myproductjobs.com/jm-ajax/get_listings/", data=body,
                      headers={"Content-Type": "application/x-www-form-urlencoded"})
        for chunk in (d.get("html") or "").split("<li  data-")[1:]:
            at = lambda k: html.unescape((re.search(r'%s="([^"]*)"' % k, chunk) or [None, ""])[1]).strip()
            link = re.search(r'href="(https://www\.myproductjobs\.com/job/[^"]+)"', chunk)
            dt = (re.search(r'<time datetime="([^"]+)"', chunk) or [None, ""])[1]
            if not link:
                continue
            age = (datetime.now(TZ).date() - datetime.fromisoformat(dt).date()).days if dt else 0
            if age > max_age:
                continue
            out.append({"ext_id": at("job_id"), "title": at("title"), "company": at("company"), "location": at("address"),
                        "work_mode": "", "url": link.group(1), "posted_at": dt, "description": "", "comp_text": at("salary")})
        if page >= int(d.get("max_num_pages") or 1) or page >= 5:
            break
        page += 1
        time.sleep(0.8)
    for j in out[:40]:
        if not _wanted(j["title"], feeds):
            continue
        try:
            _, body, _, _, charset = http_get(j["url"], timeout=25, accept="text/html")
            m = re.search(r'<script type="application/ld\+json">(.*?)</script>', body.decode(charset, "replace"), re.S)
            if m:
                ld = json.loads(m.group(1))
                j["description"] = html_to_text(html.unescape(ld.get("description", "")))[0]
        except Exception:
            pass
        time.sleep(0.5)
    return out


def rss_jobs(url):
    status, body, _, _, charset = http_get(url, accept="application/rss+xml, application/xml")
    import xml.etree.ElementTree as ET
    root = ET.fromstring(body)
    out = []
    for it in root.iter("item"):
        g = lambda t: (it.findtext(t) or "").strip()
        title = g("title")
        company, _, role = title.partition(":") if ":" in title else ("", "", title)
        out.append({"ext_id": g("guid") or g("link"), "title": role.strip() or title, "company": company.strip(),
                    "location": g("region") or "", "work_mode": "Remote", "url": g("link"), "posted_at": "",
                    "description": html_to_text(g("description"))[0], "comp_text": ""})
    return out


def himalayas_jobs(cfg):
    """Himalayas remote board: search per query, filtered to jobs open to residents of cfg['country'] (default CZ)."""
    out = []
    country = cfg.get("country", "CZ")
    for q in cfg.get("queries") or ["product manager"]:
        for page in range(1, int(cfg.get("pages", 5)) + 1):
            d = http_json("https://himalayas.app/jobs/api/search?q=%s&country=%s&page=%d" % (urllib.parse.quote(q), country, page),
                          headers={"User-Agent": "PMJobHunt-local/1.0"})
            jobs = d.get("jobs") or []
            for j in jobs:
                allowed = j.get("locationRestrictions") or []
                sal = ""
                if j.get("minSalary"):
                    sal = "%s %s-%s per %s" % (j.get("currency", ""), j.get("minSalary"), j.get("maxSalary"), j.get("salaryPeriod", ""))
                loc = "Remote, worldwide" if not allowed else "Remote: " + (", ".join(allowed) if len(allowed) <= 6 else "%d countries incl. Czechia" % len(allowed))
                pub = j.get("pubDate")
                out.append({"ext_id": j.get("guid") or j.get("applicationLink"), "title": j.get("title", ""),
                            "company": j.get("companyName", ""), "location": loc, "allowed": allowed, "work_mode": "Remote",
                            "url": j.get("applicationLink") or j.get("guid"), "employment": j.get("employmentType", ""),
                            "posted_at": datetime.fromtimestamp(int(pub), TZ).date().isoformat() if str(pub or "").isdigit() else "",
                            "description": html_to_text(j.get("description", ""))[0], "comp_text": sal})
            if len(jobs) < 20:
                break
            time.sleep(0.6)
    return out


def jobicy_jobs(cfg):
    """Jobicy remote board filtered by geo (default czechia: jobs open to CZ, incl. Anywhere / EMEA / Europe)."""
    d = http_json("https://jobicy.com/api/v2/remote-jobs?count=%d&geo=%s" % (int(cfg.get("count", 100)), cfg.get("geo", "czechia")),
                  headers={"User-Agent": "PMJobHunt-local/1.0"})
    out = []
    for j in d.get("jobs") or []:
        geo = j.get("jobGeo") or ""
        sal = ""
        if j.get("salaryMin"):
            sal = "%s %s-%s %s" % (j.get("salaryCurrency", ""), j.get("salaryMin"), j.get("salaryMax"), j.get("salaryPeriod", ""))
        out.append({"ext_id": str(j.get("id")), "title": html.unescape(j.get("jobTitle", "")), "company": j.get("companyName", ""),
                    "location": "Remote: " + geo, "work_mode": "Remote", "url": j.get("url", ""),
                    "employment": ", ".join(j.get("jobType") or []) if isinstance(j.get("jobType"), list) else str(j.get("jobType") or ""),
                    "posted_at": (j.get("pubDate") or "")[:10], "description": html_to_text(j.get("jobDescription", ""))[0], "comp_text": sal})
    return out


def fetch_source(src, feeds=None):
    cfg = json.loads(src["config"] or "{}")
    if DEMO:  # fixture jobs stored in the source config; "demo_pending" only show up on the next scan
        return [dict(j) for j in cfg.get("demo_jobs", []) + cfg.get("demo_pending", [])]
    kind = src["kind"]
    if kind == "ashby":
        return ashby_jobs(cfg["board"])
    if kind == "greenhouse":
        return greenhouse_jobs(cfg["board"])
    if kind == "lever":
        return lever_jobs(cfg["board"])
    if kind == "linkedin":
        return linkedin_jobs(cfg, feeds)
    if kind == "myproductjobs":
        return myproductjobs_jobs(cfg, feeds)
    if kind == "rss":
        return rss_jobs(cfg["url"])
    if kind == "himalayas":
        return himalayas_jobs(cfg)
    if kind == "jobicy":
        return jobicy_jobs(cfg)
    raise RuntimeError("Unknown source kind " + kind)


SOURCE_KINDS = ("ashby", "greenhouse", "lever", "linkedin", "myproductjobs", "rss", "himalayas", "jobicy")


def detect_ats(slug):
    found = []
    tests = [
        ("ashby", lambda: ashby_jobs(slug)), ("greenhouse", lambda: greenhouse_jobs(slug)), ("lever", lambda: lever_jobs(slug)),
    ]
    for kind, fn in tests:
        try:
            jobs = fn()
            found.append({"kind": kind, "board": slug, "jobs": len(jobs)})
        except Exception:
            pass
    return found


# ---------------------------------------------------------------- matching: location tiers

CZ_WORDS = ["czech", "czechia", "prague", "praha", "ostrava", "plzen", "pilsen", "olomouc"]
WIDE_WORDS = ["europe", "emea", "(eu)", "eu-", "eu ", " eu", "european", "worldwide", "anywhere", "global", "cet", "cest"]
REMOTE_DESC = ["fully remote", "remote-first", "remote first", "work from anywhere", "remote within europe", "remote in europe",
               "anywhere in europe", "remote across europe", "remote from europe", "remote (emea)", "remote, emea", "remote-friendly"]
CONTRACT_RE = re.compile(r"\b(contractor|contract role|contract position|contract basis|freelanc\w*|b2b contract|b2b cooperation|"
                         r"independent contractor|employer of record|\beor\b|via deel|through deel|on a contract|ičo|zivnost|živnost)", re.I)
TIER_ORDER = ["cz", "remote", "contract", "check", "out"]
WORD_ENDINGS = r"(?:s|es|ing|ings|ship|ships|ment|ments|ed|er|ers|ceuticals?)?"


def title_matches(title, feeds):
    t = (title or "").lower()

    def hit(kws):  # whole words plus common endings: "intern" matches "Internship" but not "International"; "erp" not "Enterprise"
        return any(re.search(r"(?<![a-z0-9])" + re.escape(k.strip().lower()) + WORD_ENDINGS + r"(?![a-z0-9])", t) for k in kws if k.strip())
    if hit(feeds.get("exclude_keywords", [])):
        return False
    return hit(feeds.get("include_keywords", []))


def classify_location(j):
    """Return (tier, reason, contract_possible).
    cz = Czech location; remote = remote and open to CZ (listed, EU/EMEA-wide or worldwide);
    contract = not open to CZ employment but a contractor arrangement is mentioned; check = unclear; out = not workable."""
    full = j.get("location") or ""
    l = full.lower()
    loc = full if len(full) <= 60 else full[:57].rsplit(" ", 1)[0] + "…"
    m = (j.get("work_mode") or "").lower()
    d = (j.get("description") or "").lower()[:8000]
    emp = (j.get("employment") or "").lower()
    allowed = j.get("allowed")  # list of allowed countries from remote boards; [] = worldwide
    contract = bool(CONTRACT_RE.search(d) or "contract" in emp or "freelance" in emp)
    remote = "remote" in l or "remote" in m or allowed is not None
    if allowed is not None:
        if not allowed:
            return "remote", "Remote, no country restriction listed", contract
        if any("czech" in a.lower() for a in allowed):
            n = len(allowed)
            return "remote", "Remote; Czech Republic in allowed countries (%d listed)" % n if n > 1 else "Remote; Czech Republic only", contract
    if any(w in l for w in CZ_WORDS):
        places = [x for x in re.split(r"\s*[·,;|/]\s*", l) if x.strip() and x.strip() != "remote"]
        abroad = [x for x in places if not any(w in x for w in CZ_WORDS)]
        if remote and len(abroad) >= 3:
            return "remote", "Remote across %d locations, Czech Republic included" % len(places), contract
        if remote:
            return "cz", "Czech location with remote allowed (%s)" % loc, contract
        if "prague" in l:
            return "cz", "Office in Prague", contract
        return "cz", "Czech office (%s); check office days and commute from home" % loc, contract
    if remote and any(w in l or w in m for w in WIDE_WORDS):
        return "remote", "Remote across a region that includes CZ (%s); confirm on posting" % loc, contract
    mentions_cz = any(w in d for w in CZ_WORDS)
    desc_remote = any(w in d for w in REMOTE_DESC)
    scope = re.sub(r"\bremote\b[\s,:;-]*", "", l).strip(" ,;-·()")
    if remote and not scope:
        if mentions_cz:
            return "check", "Remote; description mentions Czech Republic", contract
        return ("contract", "Remote with no country stated; contractor arrangement mentioned", True) if contract else \
               ("check", "Remote, but the country scope is not stated", contract)
    if mentions_cz:
        return "check", "Listed as %s, but the description mentions Czech Republic" % (loc or "no location"), contract
    if contract:
        return "contract", "Listed as %s; contractor arrangement mentioned, ask if CZ-based contractors are possible" % (loc or "no location"), True
    if desc_remote:
        return "check", "Listed as %s, but the description says remote-first / remote in Europe" % (loc or "no location"), contract
    if not l.strip():
        return "check", "Location not stated", contract
    if remote:
        return "out", "Remote only in %s; Czech Republic not listed" % loc, contract
    return "out", "Office in %s; not remote, Czech Republic not listed" % loc, contract


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def run_source(src_id, triggered="manual"):
    with DB_LOCK, db() as c:
        src = c.execute("SELECT * FROM feed_sources WHERE id=?", (src_id,)).fetchone()
        feeds = get_settings(c).get("feeds", {})
    if not src:
        return {"error": "source not found"}
    started = now_iso()
    items_audit = []
    try:
        jobs = fetch_source(src, feeds)
    except Exception as e:
        msg = "%s: %s" % (type(e).__name__, e)
        with DB_LOCK, db() as c:
            c.execute("UPDATE feed_sources SET last_run=?, last_status='error', last_message=? WHERE id=?", (started, msg, src_id))
            c.execute("INSERT INTO audits(created_at, kind, title, summary, items) VALUES (?,?,?,?,?)",
                      (started, "feed", "Feed: " + src["name"], "FAILED: " + msg + " (not proof that roles are closed)", "[]"))
        return {"source": src["name"], "status": "error", "message": msg}

    on_board = {str(j.get("ext_id") or j.get("url")) for j in jobs}
    new = seen = filtered = dups = 0
    tiers = {t: 0 for t in TIER_ORDER}
    matched = []
    for j in jobs:
        if not title_matches(j.get("title"), feeds):
            filtered += 1
            continue
        j["_class"] = classify_location(j)
        matched.append(j)
    matched.sort(key=lambda j: TIER_ORDER.index(j["_class"][0]))  # best location first, so multi-city postings keep it
    with DB_LOCK, db() as c:
        listed_ids = set()
        keys_seen = set()
        opp_urls = {r["job_url"]: r["id"] for r in c.execute("SELECT id, job_url FROM opportunities WHERE job_url != ''")}
        for j in matched:
            company = (j.get("company") or src["name"]).strip()
            ext = str(j.get("ext_id") or j.get("url"))
            if ext in listed_ids:
                continue
            listed_ids.add(ext)
            tier, reason, contract = j["_class"]
            nkey = norm(company) + "|" + norm(j.get("title"))
            same_source_dup = nkey in keys_seen
            keys_seen.add(nkey)
            if not same_source_dup:
                tiers[tier] += 1
            emp = j.get("employment") or ""
            ex = c.execute("SELECT id, status FROM leads WHERE source_id=? AND ext_id=?", (src_id, ext)).fetchone()
            if ex:
                seen += 1
                c.execute("""UPDATE leads SET title=?, company=?, location=?, work_mode=?, url=?, description=?, comp_text=?,
                             geo_hint=?, geo_hint_reason=?, contract=?, employment=?, norm_key=?, last_seen=?, still_listed=1 WHERE id=?""",
                          (j.get("title"), company, j.get("location"), j.get("work_mode"), j.get("url"), j.get("description"),
                           j.get("comp_text"), tier, reason, int(contract), emp, nkey, started, ex["id"]))
                if same_source_dup and ex["status"] == "new":
                    c.execute("UPDATE leads SET status='duplicate' WHERE id=?", (ex["id"],))
                items_audit.append({"title": j.get("title"), "company": company, "url": j.get("url"), "geo_hint": tier,
                                    "outcome": "already in Market (" + ex["status"] + ")"})
                continue
            new += 1
            opp_id = opp_urls.get(j.get("url"))
            status, outcome = ("tracked", "already tracked as role #%s" % opp_id) if opp_id else ("new", "added to Market")
            if not opp_id and same_source_dup:
                status, outcome = "duplicate", "same role at another location of this employer"
                dups += 1
            elif not opp_id:
                dup = c.execute("""SELECT l.id, l.opp_id, s.name FROM leads l LEFT JOIN feed_sources s ON s.id=l.source_id
                                   WHERE l.source_id != ? AND l.norm_key=? AND l.status != 'duplicate' LIMIT 1""",
                                (src_id, norm(company) + "|" + norm(j.get("title")))).fetchone()
                if dup:
                    status, outcome, opp_id = "duplicate", "same role already in Market from %s" % dup["name"], dup["opp_id"]
                    dups += 1
            c.execute("""INSERT INTO leads(source_id, ext_id, company, title, location, work_mode, url, posted_at, description,
                         comp_text, geo_hint, geo_hint_reason, contract, employment, norm_key, first_seen, last_seen, status, opp_id, still_listed)
                         VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)""",
                      (src_id, ext, company, j.get("title"), j.get("location"), j.get("work_mode"), j.get("url"),
                       j.get("posted_at"), j.get("description"), j.get("comp_text"), tier, reason, int(contract), emp,
                       norm(company) + "|" + norm(j.get("title")), started, started, status, opp_id))
            items_audit.append({"title": j.get("title"), "company": company, "url": j.get("url"), "outcome": outcome, "geo_hint": tier})
        gone = 0
        if jobs and src["kind"] != "linkedin":  # an empty response is not proof that every role closed; LinkedIn only shows a recent window
            for r in c.execute("SELECT id, ext_id FROM leads WHERE source_id=? AND still_listed=1", (src_id,)).fetchall():
                if r["ext_id"] not in on_board:
                    gone += 1
                    c.execute("UPDATE leads SET still_listed=0 WHERE id=?", (r["id"],))
            # a lead hidden by a title filter is still on the board
            c.executemany("UPDATE leads SET still_listed=1 WHERE source_id=? AND ext_id=? AND still_listed=0",
                          [(src_id, e) for e in on_board])
        msg = FETCH_NOTES.pop(src["kind"], "") + ("0 jobs returned; listing status left unchanged. " if not jobs else "") + ("%d jobs fetched, %d matched titles (%d new, %d already seen, %d duplicates of other sources), %d filtered by title, "
               "%d no longer listed. Location: %d Czech, %d remote-friendly, %d contract, %d to check, %d not workable (hidden)") % (
            len(jobs), new + seen, new, seen, dups, filtered, gone, tiers["cz"], tiers["remote"], tiers["contract"], tiers["check"], tiers["out"])
        c.execute("UPDATE feed_sources SET last_run=?, last_status='ok', last_message=? WHERE id=?", (started, msg, src_id))
        c.execute("INSERT INTO audits(created_at, kind, title, summary, items) VALUES (?,?,?,?,?)",
                  (started, "feed", "Feed: " + src["name"] + " (" + triggered + ")", msg, json.dumps(items_audit)))
    return {"source": src["name"], "status": "ok", "message": msg, "new": new, "tiers": tiers}


def run_all_sources(triggered="manual"):
    with DB_LOCK, db() as c:
        ids = [r["id"] for r in c.execute("SELECT id FROM feed_sources WHERE enabled=1")]
    results = [run_source(i, triggered) for i in ids]
    with DB_LOCK, db() as c:
        meta = get_settings(c).get("meta", {})
        meta["last_auto_fetch"] = now_iso()
        c.execute("UPDATE settings SET value=? WHERE key='meta'", (json.dumps(meta),))
    return results


def scheduler():
    time.sleep(5)
    while True:
        try:
            with DB_LOCK, db() as c:
                s = get_settings(c)
            hours = float(s.get("feeds", {}).get("auto_fetch_hours") or 0)
            last = s.get("meta", {}).get("last_auto_fetch") or ""
            due = hours > 0 and (not last or datetime.now(TZ) - datetime.fromisoformat(last) >= timedelta(hours=hours))
            if due:
                print("[auto-fetch] running enabled feed sources", flush=True)
                run_all_sources("auto")
        except Exception:
            traceback.print_exc()
        time.sleep(600)


# ---------------------------------------------------------------- snapshots

JS_WALL = ["enable javascript", "you need to enable javascript", "please enable js", "checking your browser",
           "just a moment", "access denied", "captcha"]


def api_snapshot_for(url):
    """Use employer ATS APIs for JS-rendered job pages. Returns (title, text, raw, method) or None."""
    m = re.match(r"https?://jobs\.ashbyhq\.com/([^/?#]+)/([0-9a-f-]{36})", url)
    if m:
        board, jid = m.groups()
        d = http_json("https://api.ashbyhq.com/posting-api/job-board/%s?includeCompensation=true" % board)
        for j in d.get("jobs", []):
            if j.get("id") == jid:
                text = "\n".join(filter(None, [
                    "Location: " + (j.get("location") or ""),
                    "Workplace: " + (j.get("workplaceType") or "") + (" · remote allowed" if j.get("isRemote") else ""),
                    "Secondary locations: " + ", ".join(s.get("location", "") for s in j.get("secondaryLocations") or []) if j.get("secondaryLocations") else "",
                    "Employment: " + (j.get("employmentType") or ""),
                    "Published: " + (j.get("publishedAt") or "")[:10],
                    "Compensation: " + ((j.get("compensation") or {}).get("compensationTierSummary") or "not published"),
                    "", j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml", ""))[0]]))
                return j.get("title", ""), text, json.dumps(j, ensure_ascii=False, indent=1), "Ashby posting API"
        raise LookupError("Job id not found on the Ashby board (may be unlisted or removed)")
    m = re.match(r"https?://(?:job-)?boards(?:\.eu)?\.greenhouse\.io/([^/?#]+)/jobs/(\d+)", url)
    if m:
        board, jid = m.groups()
        j = http_json("https://boards-api.greenhouse.io/v1/boards/%s/jobs/%s" % (board, jid))
        body = html_to_text(html.unescape(j.get("content") or ""))[0]
        text = "Location: %s\nUpdated: %s\n\n%s" % ((j.get("location") or {}).get("name", ""), j.get("updated_at", ""), body)
        return j.get("title", ""), text, json.dumps(j, ensure_ascii=False, indent=1), "Greenhouse job API"
    m = re.match(r"https?://jobs\.(?:eu\.)?lever\.co/([^/?#]+)/([0-9a-f-]{36})", url)
    if m:
        co, jid = m.groups()
        j = http_json("https://api.lever.co/v0/postings/%s/%s" % (co, jid))
        desc = j.get("descriptionPlain") or ""
        for l in j.get("lists") or []:
            desc += "\n\n## " + l.get("text", "") + "\n" + html_to_text(l.get("content", ""))[0]
        desc += "\n\n" + (j.get("additionalPlain") or "")
        cat = j.get("categories") or {}
        text = "Location: %s\nWorkplace: %s\n\n%s" % (cat.get("location", ""), j.get("workplaceType", ""), desc)
        return j.get("text", ""), text, json.dumps(j, ensure_ascii=False, indent=1), "Lever posting API"
    return None


def capture_snapshot(opp_id, url):
    captured = now_iso()
    status, reason, title, text, raw, method = "failed", "", "", "", "", "HTTP fetch"
    try:
        r = api_snapshot_for(url)
        if r:
            title, text, raw, method = r
            status = "ok"
        else:
            code, body, ctype, final, charset = http_get(url, accept="text/html,application/xhtml+xml")
            raw = body.decode(charset, "replace")
            if "html" in ctype or raw.lstrip().startswith("<"):
                text, title = html_to_text(raw)
            else:
                text = raw
            low = text.lower()
            if len(text) < 500:
                status, reason = "failed", "Page returned only %d characters of text (likely a JavaScript-rendered page or loading screen). Not proof the role is closed." % len(text)
            elif any(w in low[:2000] for w in JS_WALL) and len(text) < 3000:
                status, reason = "failed", "Page shows a JavaScript / bot-protection wall instead of the job description."
            elif final.rstrip("/") != url.rstrip("/") and len(urllib.parse.urlparse(final).path) < 3:
                status, reason = "partial", "Redirected to %s (possibly a generic careers page). Check whether the role still exists." % final
            else:
                status = "ok"
                if final != url:
                    reason = "Redirected to " + final
    except urllib.error.HTTPError as e:
        reason = "HTTP %s %s. %s" % (e.code, e.reason, "A 404/410 can mean the posting was removed; confirm before archiving." if e.code in (404, 410) else "Temporary errors are not proof the role is closed.")
    except Exception as e:
        reason = "%s: %s (not proof the role is closed)" % (type(e).__name__, e)
    raw_file = ""
    with DB_LOCK, db() as c:
        cur = c.execute("""INSERT INTO snapshots(opp_id, url, captured_at, status, reason, method, title, text, raw_file)
                           VALUES (?,?,?,?,?,?,?,?,?)""", (opp_id, url, captured, status, reason, method, title, text, ""))
        sid = cur.lastrowid
        if raw:
            d = os.path.join(SNAP_DIR, str(opp_id))
            os.makedirs(d, exist_ok=True)
            raw_file = "%s/%d-%s.txt" % (opp_id, sid, captured[:10])
            with open(os.path.join(SNAP_DIR, raw_file), "w", encoding="utf-8") as f:
                f.write("SOURCE: %s\nCAPTURED: %s\nMETHOD: %s\n\n%s" % (url, captured, method, raw))
            c.execute("UPDATE snapshots SET raw_file=? WHERE id=?", (raw_file, sid))
        log_activity(c, opp_id, "Snapshot %s: %s%s" % (status, url, (" (" + reason + ")") if reason else ""), "snapshot")
        if status == "ok":
            c.execute("UPDATE opportunities SET last_verified=?, updated_at=? WHERE id=?", (today(), now_iso(), opp_id))
    return {"id": sid, "status": status, "reason": reason}


def save_text_snapshot(c, opp_id, text, url="", method="Supplied text", title=""):
    cur = c.execute("""INSERT INTO snapshots(opp_id, url, captured_at, status, reason, method, title, text, raw_file)
                       VALUES (?,?,?,?,?,?,?,?,'')""", (opp_id, url, now_iso(), "supplied" if method == "Supplied text" else "ok", "", method, title, text))
    return cur.lastrowid


# ---------------------------------------------------------------- logos

def fetch_logo(domain):
    domain = re.sub(r"^https?://", "", (domain or "").strip()).split("/")[0].lower()
    if domain.startswith("www."):
        domain = domain[4:]
    if not domain or "." not in domain:
        return ""
    fname = re.sub(r"[^a-z0-9.-]", "", domain) + ".png"
    path = os.path.join(LOGO_DIR, fname)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return fname
    for u in ("https://www.google.com/s2/favicons?domain=%s&sz=128" % domain,
              "https://icons.duckduckgo.com/ip3/%s.ico" % domain):
        try:
            code, body, ctype, final, _ = http_get(u, timeout=10, accept="image/*")
            if code == 200 and len(body) > 900 and "image" in ctype:
                with open(path, "wb") as f:
                    f.write(body)
                return fname
        except Exception:
            continue
    return ""


# ---------------------------------------------------------------- CSV import

CSV_MAP = {
    "company": ["company", "employer", "organisation", "organization", "firma", "company name"],
    "title": ["title", "role", "position", "job title", "pozice", "job"],
    "job_url": ["url", "link", "job url", "job link", "posting", "odkaz"],
    "location_text": ["location", "place", "city", "remote", "lokalita"],
    "app_status": ["status", "stage", "application status"],
    "app_date": ["applied", "applied on", "application date", "date applied"],
    "date_added": ["added", "date added", "first added", "created", "saved"],
    "next_step": ["next step", "next"],
    "next_step_date": ["next step date", "follow up", "follow-up"],
    "contact": ["contact", "recruiter", "hiring manager"],
    "channel": ["channel", "source", "via"],
    "notes": ["notes", "note", "comments", "poznámky"],
    "comp_note": ["salary", "compensation", "pay"],
    "priority_score": ["priority", "score"],
}
STATUS_WORDS = [("offer", "offer"), ("interview", "interview"), ("recruit", "recruiter"), ("screen", "recruiter"),
                ("reject", "rejected"), ("declin", "rejected"), ("withdr", "withdrawn"), ("applied", "applied"),
                ("sent", "applied"), ("interest", "interested"), ("wish", "interested"), ("saved", "interested")]


def parse_date(v):
    v = (v or "").strip()
    if not v:
        return ""
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d. %m. %Y", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d", "%d.%m.%y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(v[:19], fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def import_csv(text, filename):
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except Exception:
        dialect = csv.excel
    rows = list(csv.DictReader(io.StringIO(text), dialect=dialect))
    audit = []
    created = 0
    with DB_LOCK, db() as c:
        for i, row in enumerate(rows, 1):
            row = {(k or "").strip(): (v or "").strip() for k, v in row.items() if k is not None}
            if not any(row.values()):
                continue
            mapped, used = {}, set()
            for field, names in CSV_MAP.items():
                for k in row:
                    if k.lower() in names and row[k] and k not in used:
                        mapped[field] = row[k]
                        used.add(k)
                        break
            unmapped = {k: v for k, v in row.items() if k not in used and v}
            notes_extra = []
            if "app_status" in mapped:
                raw = mapped["app_status"].lower()
                st = next((s for w, s in STATUS_WORDS if w in raw), None)
                if not st:
                    notes_extra.append("Original status: " + mapped["app_status"])
                mapped["app_status"] = st or "interested"
            for df in ("app_date", "date_added", "next_step_date"):
                if df in mapped:
                    p = parse_date(mapped[df])
                    if not p:
                        notes_extra.append("Original %s: %s" % (df, mapped[df]))
                    mapped[df] = p
            if "priority_score" in mapped:
                try:
                    mapped["priority_score"] = max(0, min(100, int(float(mapped["priority_score"]))))
                except ValueError:
                    notes_extra.append("Original priority: " + mapped.pop("priority_score"))
            if notes_extra:
                mapped["notes"] = (mapped.get("notes", "") + "\n" + "\n".join(notes_extra)).strip()
            mapped.setdefault("date_added", None)  # unknown historical first-added date stays unknown
            if not mapped.get("date_added"):
                mapped["date_added"] = None
            ts = now_iso()
            cols = list(mapped.keys()) + ["created_at", "updated_at"]
            vals = list(mapped.values()) + [ts, ts]
            cur = c.execute("INSERT INTO opportunities(%s) VALUES (%s)" % (",".join(cols), ",".join("?" * len(cols))), vals)
            oid = cur.lastrowid
            c.execute("INSERT INTO import_rows(opp_id, filename, row_json, unmapped_json, imported_at) VALUES (?,?,?,?,?)",
                      (oid, filename, json.dumps(row, ensure_ascii=False), json.dumps(unmapped, ensure_ascii=False), ts))
            log_activity(c, oid, "Imported from %s (row %d)" % (filename, i), "import")
            created += 1
            audit.append({"title": mapped.get("title", ""), "company": mapped.get("company", ""), "url": mapped.get("job_url", ""),
                          "outcome": "added as role #%d" % oid, "unmapped": ", ".join(unmapped.keys())})
        summary = "%d rows read, %d roles created from %s" % (len(rows), created, filename)
        c.execute("INSERT INTO audits(created_at, kind, title, summary, items) VALUES (?,?,?,?,?)",
                  (now_iso(), "import", "CSV import: " + filename, summary, json.dumps(audit, ensure_ascii=False)))
    return {"summary": summary, "created": created}


# ---------------------------------------------------------------- backup

def make_backup():
    stamp = datetime.now(TZ).strftime("%Y-%m-%d_%H%M%S")
    name = "pm-job-hunt-backup-%s.zip" % stamp
    path = os.path.join(BACKUP_DIR, name)
    tmpdb = os.path.join(BACKUP_DIR, "tracker-%s.db" % stamp)
    with DB_LOCK:
        src = db()
        dst = sqlite3.connect(tmpdb)
        src.backup(dst)
        dst.close()
        src.close()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(tmpdb, "tracker.db")
        for base, sub in ((SNAP_DIR, "snapshots"), (LOGO_DIR, "logos")):
            for dirpath, _, files in os.walk(base):
                for fn in files:
                    full = os.path.join(dirpath, fn)
                    z.write(full, os.path.join(sub, os.path.relpath(full, base)))
        z.writestr("export.json", json.dumps(export_all(), ensure_ascii=False, indent=1))
        z.writestr("README.txt", "PM Job Hunt backup %s\nRestore: stop the server, unzip, copy tracker.db to data/tracker.db and the snapshots/ and logos/ folders into data/.\n" % stamp)
    os.remove(tmpdb)
    return name


def export_all():
    with DB_LOCK, db() as c:
        out = {"exported_at": now_iso(), "settings": get_settings(c)}
        for t in ("opportunities", "activities", "snapshots", "import_rows", "feed_sources", "audits"):
            out[t] = [dict(r) for r in c.execute("SELECT * FROM %s" % t)]
        out["leads"] = [dict(r) for r in c.execute("SELECT * FROM leads WHERE status != 'dismissed' OR opp_id IS NOT NULL")]
    return out


# ---------------------------------------------------------------- API

# ---------------------------------------------------------------- insights
STAGE_RANK = {"applied": 0, "recruiter": 1, "interview": 2, "offer": 3}
LABEL_TO_KEY = {v: k for k, v in APP_LABEL.items()}
AFTER_APPLY = ("applied", "no_answer", "recruiter", "interview", "offer", "declined", "rejected", "withdrawn")


def build_insights(c, as_of=None):
    """Application history for the Insights tab. Built from current stage plus the logged stage changes."""
    as_of = as_of or today()
    days_limit = int((get_settings(c).get("insights") or {}).get("no_answer_days") or 21)
    trans = {}
    for r in c.execute("SELECT opp_id, date, text FROM activities WHERE kind='stage' ORDER BY id"):
        m = re.match(r"Stage: (.+) → (.+)$", r["text"])
        if m and m.group(1) in LABEL_TO_KEY and m.group(2) in LABEL_TO_KEY:
            trans.setdefault(r["opp_id"], []).append((r["date"], LABEL_TO_KEY[m.group(1)], LABEL_TO_KEY[m.group(2)]))
    apps = []
    for r in c.execute("SELECT * FROM opportunities WHERE is_sample=0 ORDER BY id"):
        o = row_to_opp(r)
        tr = trans.get(o["id"], [])
        if o["app_status"] not in AFTER_APPLY and not any(t[2] == "applied" for t in tr):
            continue
        reached = -1
        for k in [o["app_status"]] + [t[2] for t in tr] + [t[1] for t in tr]:
            if k in STAGE_RANK:
                reached = max(reached, STAGE_RANK[k])
        reached = max(reached, 0)
        first_applied = next((t[0] for t in tr if t[2] == "applied"), "")
        applied = o["app_date"] or first_applied or o["date_added"] or ""
        status = o["app_status"]
        out_date = next((t[0] for t in reversed(tr) if t[2] == status), "")
        age = (datetime.fromisoformat(as_of) - datetime.fromisoformat(applied)).days if applied else None
        if status in ("rejected", "withdrawn", "declined", "offer", "no_answer"):
            outcome = status
        elif status == "applied" and reached == 0:
            outcome = "no_answer" if (age is not None and age >= days_limit) else "waiting"
        else:
            outcome = "active"
        apps.append({"id": o["id"], "company": o["company"], "title": o["title"], "applied": applied, "reached": reached,
                     "status": status, "outcome": outcome, "outcome_date": out_date,
                     "outcome_date_known": bool(out_date) or outcome in ("waiting", "active"),
                     "auto_no_answer": outcome == "no_answer" and status == "applied", "age_days": age})
    apps.sort(key=lambda a: (a["applied"] or "", a["id"]), reverse=True)
    names = ["applied", "recruiter", "interview", "offer"]
    flow = []
    for i, nm in enumerate(names):
        flow.append({"stage": nm, "reached": sum(1 for a in apps if a["reached"] >= i),
                     "stopped": {k: sum(1 for a in apps if a["reached"] == i and a["outcome"] == k)
                                 for k in ("waiting", "active", "no_answer", "rejected", "withdrawn", "declined", "offer")}})
    weeks = {}
    for a in apps:
        if a["applied"]:
            d = datetime.fromisoformat(a["applied"]).date()
            wk = (d - timedelta(days=d.weekday())).isoformat()
            w = weeks.setdefault(wk, {"week": wk, "total": 0})
            w["total"] += 1
            w[a["outcome"]] = w.get(a["outcome"], 0) + 1
    companies = {a["company"].strip().lower() for a in apps}
    return {"as_of": as_of, "no_answer_days": days_limit, "applications": apps, "flow": flow,
            "weeks": [weeks[k] for k in sorted(weeks)],
            "totals": {"applications": len(apps), "companies": len(companies),
                       "replied": sum(1 for a in apps if a["reached"] >= 1), "interviews": sum(1 for a in apps if a["reached"] >= 2),
                       "offers": sum(1 for a in apps if a["reached"] >= 3), "rejected": sum(1 for a in apps if a["outcome"] == "rejected"),
                       "no_answer": sum(1 for a in apps if a["outcome"] == "no_answer"),
                       "open": sum(1 for a in apps if a["outcome"] in ("waiting", "active")),
                       "undated": sum(1 for a in apps if not a["outcome_date_known"])}}


def list_opps(c):
    fx = get_settings(c).get("fx_to_czk", {})
    out = []
    snap_counts = {r["opp_id"]: (r["n"], r["ok"]) for r in c.execute(
        "SELECT opp_id, COUNT(*) n, SUM(status IN ('ok','supplied')) ok FROM snapshots GROUP BY opp_id")}
    for r in c.execute("SELECT * FROM opportunities ORDER BY id DESC"):
        o = row_to_opp(r)
        o["comp_monthly_czk"] = monthly_czk(o, fx)
        n, ok = snap_counts.get(o["id"], (0, 0))
        o["snapshot_count"], o["snapshot_ok"] = n, ok or 0
        o.pop("research", None)
        out.append(o)
    return out


def get_opp(c, oid):
    r = c.execute("SELECT * FROM opportunities WHERE id=?", (oid,)).fetchone()
    if not r:
        return None
    o = row_to_opp(r)
    o["comp_monthly_czk"] = monthly_czk(o, get_settings(c).get("fx_to_czk", {}))
    o["activities"] = [dict(x) for x in c.execute("SELECT * FROM activities WHERE opp_id=? ORDER BY date DESC, id DESC", (oid,))]
    o["snapshots"] = [dict(x) for x in c.execute("SELECT id, url, captured_at, status, reason, method, title, length(text) chars, raw_file FROM snapshots WHERE opp_id=? ORDER BY id DESC", (oid,))]
    o["import_rows"] = [dict(x) for x in c.execute("SELECT * FROM import_rows WHERE opp_id=?", (oid,))]
    o["leads"] = [dict(x) for x in c.execute("SELECT id, title, url, first_seen, still_listed FROM leads WHERE opp_id=?", (oid,))]
    return o


def clean_opp_input(body, creating=False):
    vals = {}
    for k in OPP_FIELDS:
        if k in body:
            v = body[k]
            if k in JSON_FIELDS:
                v = json.dumps(v if v is not None else ([] if k == "source_urls" else {}), ensure_ascii=False)
            elif k in ("priority_score",):
                v = None if v in ("", None) else max(0, min(100, int(float(v))))
            elif k in ("comp_min", "comp_max"):
                v = None if v in ("", None) else float(v)
            elif k == "date_added":
                v = v or None
            elif k == "classification" and v not in CLASSIFICATIONS:
                raise ValueError("bad classification")
            elif k == "app_status" and v not in APP_STATUSES:
                raise ValueError("bad app_status")
            vals[k] = v
    return vals


def create_opp(c, body):
    vals = clean_opp_input(body, True)
    if "date_added" not in body:
        vals["date_added"] = today()
    ts = now_iso()
    vals["created_at"] = vals["updated_at"] = ts
    if vals.get("classification") == "archive":
        vals.setdefault("archived_at", today())
    cols = list(vals.keys())
    cur = c.execute("INSERT INTO opportunities(%s) VALUES (%s)" % (",".join(cols), ",".join("?" * len(cols))), [vals[k] for k in cols])
    oid = cur.lastrowid
    log_activity(c, oid, "Role added to tracker", "system")
    if body.get("source_text"):
        save_text_snapshot(c, oid, body["source_text"], body.get("job_url", ""))
    return oid


def update_opp(c, oid, body):
    old = c.execute("SELECT * FROM opportunities WHERE id=?", (oid,)).fetchone()
    if not old:
        return False
    vals = clean_opp_input(body)
    if not vals:
        return True
    if "app_status" in vals and vals["app_status"] != old["app_status"]:
        log_activity(c, oid, "Stage: %s → %s" % (APP_LABEL.get(old["app_status"]), APP_LABEL.get(vals["app_status"])), "stage")
        if vals["app_status"] == "applied" and not (vals.get("app_date") or old["app_date"]):
            vals["app_date"] = today()
    if "classification" in vals and vals["classification"] != old["classification"]:
        newc = vals["classification"]
        log_activity(c, oid, "Moved: %s → %s" % (CLASS_LABEL.get(old["classification"]), CLASS_LABEL.get(newc)), "classification")
        if newc == "archive":
            vals.setdefault("archived_at", today())
            vals["prev_classification"] = old["classification"]
        elif old["classification"] == "archive":
            vals["archived_at"] = ""
    if "next_step" in vals and vals["next_step"] and vals["next_step"] != old["next_step"]:
        nd = body.get("next_step_date") or ""
        nd_fmt = ".".join(reversed(nd.split("-"))) if re.match(r"^\d{4}-\d{2}-\d{2}$", nd) else nd
        log_activity(c, oid, "Next step set: %s%s" % (vals["next_step"], (" (" + nd_fmt + ")") if nd_fmt else ""), "next_step")
    vals["updated_at"] = now_iso()
    sets = ",".join("%s=?" % k for k in vals)
    c.execute("UPDATE opportunities SET %s WHERE id=?" % sets, list(vals.values()) + [oid])
    return True


def promote_lead(c, lid, link_to=None, force=False):
    l = c.execute("SELECT l.*, s.website, s.name src_name FROM leads l LEFT JOIN feed_sources s ON s.id=l.source_id WHERE l.id=?", (lid,)).fetchone()
    if not l:
        return {"error": "lead not found"}
    if link_to:
        o = c.execute("SELECT source_urls, job_url FROM opportunities WHERE id=?", (link_to,)).fetchone()
        if not o:
            return {"error": "role #%s no longer exists" % link_to}
        urls = json.loads(o["source_urls"] or "[]")
        if l["url"] and l["url"] not in urls and l["url"] != o["job_url"]:
            urls.append(l["url"])
        c.execute("UPDATE opportunities SET source_urls=?, updated_at=? WHERE id=?", (json.dumps(urls), now_iso(), link_to))
        save_text_snapshot(c, link_to, l["description"], l["url"], "Employer job board feed (%s)" % l["src_name"], l["title"])
        log_activity(c, link_to, "Linked republished / duplicate posting: %s" % l["url"], "source")
        c.execute("UPDATE leads SET status='tracked', opp_id=? WHERE id=?", (link_to, lid))
        return {"id": link_to, "linked": True}
    if not force:
        cands = [dict(r) for r in c.execute("SELECT id, title, company, classification FROM opportunities WHERE lower(company)=lower(?)", (l["company"],))]
        words = set(re.findall(r"\w+", (l["title"] or "").lower())) - {"of", "the", "and", "manager", "product"}
        dups = [x for x in cands if words & set(re.findall(r"\w+", x["title"].lower())) or x["title"].lower() == (l["title"] or "").lower()]
        if dups:
            return {"duplicates": dups}
    hint = l["geo_hint"]
    cls = "verify"
    question = {
        "cz": "Czech location per feed (%s). Confirm office days and whether the office works.",
        "remote": "Remote per feed (%s). Confirm on the employer posting that Czech Republic is included and the contract type.",
        "contract": "Contract arrangement mentioned (%s). Ask whether a CZ-based contractor (ICO / B2B) is possible.",
        "check": "Location unclear (%s). Find out whether the role can be done from CZ.",
        "out": "Feed says not workable from CZ (%s). Confirm before moving to Unsuitable.",
    }.get(hint, "Confirm the role can be done from CZ (%s).") % l["geo_hint_reason"]
    body = {"company": l["company"], "title": l["title"], "job_url": l["url"], "location_text": l["location"],
            "company_website": l["website"] or "", "classification": cls, "verify_question": question,
            "posting_status": "active" if l["still_listed"] else "unknown", "published_at": l["posted_at"] or "",
            "app_status": "not_started", "last_verified": today(), "geo_evidence": "Feed location field: %s; workplace: %s" % (l["location"], l["work_mode"] or "n/a"),
            "comp_note": ("Employer feed: " + l["comp_text"]) if l["comp_text"] else "", "comp_basis": "published" if l["comp_text"] else "unknown"}
    mode = (l["work_mode"] or "").lower()
    body["work_mode"] = "hybrid" if "hybrid" in mode else "onsite" if "on" in mode and "site" in mode else "remote_unclear" if "remote" in mode else "unclear"
    oid = create_opp(c, body)
    save_text_snapshot(c, oid, l["description"], l["url"], "Employer job board feed (%s)" % l["src_name"], l["title"])
    log_activity(c, oid, "Promoted from Market (feed: %s)" % l["src_name"], "source")
    c.execute("UPDATE leads SET status='tracked', opp_id=? WHERE id=?", (oid, lid))
    return {"id": oid, "website": l["website"] or ""}


def attach_logo(oid, site):
    """Fetch a logo without holding DB_LOCK (network can take seconds), then store it."""
    logo = fetch_logo(site) if site else ""
    if logo:
        with DB_LOCK, db() as c:
            c.execute("UPDATE opportunities SET logo=? WHERE id=?", (logo, oid))
    return logo


class Handler(BaseHTTPRequestHandler):
    server_version = "PMJobHunt/1.0"

    def log_message(self, fmt, *args):
        if "/api/" in (args[0] if args else ""):
            sys.stderr.write("%s %s\n" % (datetime.now(TZ).strftime("%H:%M:%S"), fmt % args))

    # -- helpers
    def send_json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def send_file(self, path, ctype=None, download=None):
        if not os.path.isfile(path):
            return self.send_json({"error": "not found"}, 404)
        if not ctype:
            ext = os.path.splitext(path)[1].lower()
            ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
                     ".png": "image/png", ".ico": "image/x-icon", ".svg": "image/svg+xml", ".zip": "application/zip",
                     ".txt": "text/plain; charset=utf-8", ".json": "application/json"}.get(ext, "application/octet-stream")
        with open(path, "rb") as f:
            b = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-cache")  # always revalidate, so app updates show without a hard reload
        if download:
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % download)
        self.end_headers()
        self.wfile.write(b)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def safe_join(self, base, rel):
        p = os.path.normpath(os.path.join(base, urllib.parse.unquote(rel)))
        if not p.startswith(os.path.normpath(base) + os.sep):
            return None
        return p

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PATCH(self):
        self.route("PATCH")

    def do_PUT(self):
        self.route("PUT")

    def do_DELETE(self):
        self.route("DELETE")

    def request_refused(self, method, path):
        """Block other websites open in the browser: wrong Host (DNS rebinding), foreign Origin, or a write
        without the app's custom header (a header forces a CORS preflight, which this server never approves)."""
        local = {"127.0.0.1:%d" % PORT, "localhost:%d" % PORT}
        if (self.headers.get("Host") or "").lower() not in local:
            return "unexpected Host header"
        origin = self.headers.get("Origin")
        if origin and origin.lower() not in {"http://" + h for h in local}:
            return "cross-origin request"
        if path.startswith("/api/") and method != "GET" and self.headers.get("X-PMJH") != "1":
            return "missing X-PMJH: 1 header (required for API writes)"
        return ""

    def route(self, method):
        try:
            u = urllib.parse.urlparse(self.path)
            path, q = u.path, urllib.parse.parse_qs(u.query)
            why = self.request_refused(method, path)
            if why:
                return self.send_json({"error": "refused: " + why}, 403)
            if not path.startswith("/api/"):
                if method != "GET":
                    return self.send_json({"error": "method"}, 405)
                if path in ("/", "/index.html"):
                    return self.send_file(os.path.join(STATIC, "index.html"))
                if path.startswith("/static/"):
                    p = self.safe_join(STATIC, path[len("/static/"):])
                    return self.send_file(p) if p else self.send_json({"error": "bad path"}, 400)
                if path.startswith("/logos/"):
                    p = self.safe_join(LOGO_DIR, path[len("/logos/"):])
                    return self.send_file(p) if p else self.send_json({"error": "bad path"}, 400)
                if path.startswith("/raw/"):
                    p = self.safe_join(SNAP_DIR, path[len("/raw/"):])
                    return self.send_file(p, "text/plain; charset=utf-8") if p else self.send_json({"error": "bad path"}, 400)
                if path.startswith("/backups/"):
                    name = os.path.basename(path)
                    return self.send_file(os.path.join(BACKUP_DIR, name), download=name)
                return self.send_json({"error": "not found"}, 404)
            return self.api(method, path[5:].strip("/").split("/"), q)
        except ValueError as e:
            self.send_json({"error": str(e)}, 400)
        except Exception as e:
            traceback.print_exc()
            self.send_json({"error": "%s: %s" % (type(e).__name__, e)}, 500)

    def api(self, method, parts, q):
        p0 = parts[0]
        p1 = parts[1] if len(parts) > 1 else None
        p2 = parts[2] if len(parts) > 2 else None

        if p0 == "bootstrap" and method == "GET":
            with DB_LOCK, db() as c:
                s = get_settings(c)
                counts = {r["status"]: r["n"] for r in c.execute("SELECT status, COUNT(*) n FROM leads WHERE geo_hint NOT IN ('out', 'unlikely') AND still_listed=1 GROUP BY status")}
                return self.send_json({"settings": s, "opportunities": list_opps(c), "lead_counts": counts,
                                       "today": today(), "app_statuses": APP_STATUSES, "classifications": CLASSIFICATIONS})

        if p0 == "insights" and method == "GET":
            with DB_LOCK, db() as c:
                return self.send_json(build_insights(c))

        if p0 == "settings" and method == "PUT":
            b = self.body()
            with DB_LOCK, db() as c:
                for k, v in b.items():
                    if k in DEFAULT_SETTINGS:
                        c.execute("INSERT OR REPLACE INTO settings(key, value) VALUES (?,?)", (k, json.dumps(v, ensure_ascii=False)))
                return self.send_json(get_settings(c))

        if p0 == "opportunities":
            with DB_LOCK, db() as c:
                if method == "GET" and not p1:
                    return self.send_json(list_opps(c))
                if method == "POST" and not p1:
                    b = self.body()
                    oid = create_opp(c, b)
                    if b.get("company_website") and not b.get("logo"):
                        c.commit()
                        threading.Thread(target=attach_logo, args=(oid, b["company_website"]), daemon=True).start()
                    return self.send_json(get_opp(c, oid), 201)
                oid = int(p1)
                if method == "GET" and not p2:
                    o = get_opp(c, oid)
                    return self.send_json(o) if o else self.send_json({"error": "not found"}, 404)
                if method == "PATCH" and not p2:
                    if not update_opp(c, oid, self.body()):
                        return self.send_json({"error": "not found"}, 404)
                    return self.send_json(get_opp(c, oid))
                if method == "DELETE" and not p2:
                    c.execute("DELETE FROM opportunities WHERE id=?", (oid,))
                    c.execute("UPDATE leads SET status='new', opp_id=NULL WHERE opp_id=?", (oid,))
                    shutil.rmtree(os.path.join(SNAP_DIR, str(oid)), ignore_errors=True)
                    return self.send_json({"ok": True})
                if method == "POST" and p2 == "archive":
                    b = self.body()
                    update_opp(c, oid, {"classification": "archive", "archive_reason": b.get("reason", ""),
                                        "archived_at": b.get("date") or today()})
                    return self.send_json(get_opp(c, oid))
                if method == "POST" and p2 == "restore":
                    old = c.execute("SELECT prev_classification FROM opportunities WHERE id=?", (oid,)).fetchone()
                    target = self.body().get("to") or (old["prev_classification"] if old and old["prev_classification"] not in ("", "archive") else "catalogue")
                    update_opp(c, oid, {"classification": target})
                    log_activity(c, oid, "Restored from Archive (archive reason kept in history)", "classification")
                    return self.send_json(get_opp(c, oid))
                if method == "POST" and p2 == "activities":
                    b = self.body()
                    if not (b.get("text") or "").strip():
                        raise ValueError("text required")
                    log_activity(c, oid, b["text"].strip(), b.get("kind") or "note", b.get("date") or today())
                    c.execute("UPDATE opportunities SET updated_at=? WHERE id=?", (now_iso(), oid))
                    return self.send_json(get_opp(c, oid))
                if method == "POST" and p2 == "source-text":
                    b = self.body()
                    if not (b.get("text") or "").strip():
                        raise ValueError("text required")
                    save_text_snapshot(c, oid, b["text"], b.get("url", ""))
                    log_activity(c, oid, "Source text saved (supplied)", "snapshot")
                    return self.send_json(get_opp(c, oid))
            if method == "POST" and p2 == "logo":
                b = self.body()
                with DB_LOCK, db() as c:
                    row = c.execute("SELECT company_website FROM opportunities WHERE id=?", (oid,)).fetchone()
                if not row:
                    return self.send_json({"error": "not found"}, 404)
                return self.send_json({"logo": attach_logo(oid, b.get("domain") or row["company_website"])})
            if method == "POST" and p2 == "snapshot":
                b = self.body()
                with DB_LOCK, db() as c:
                    row = c.execute("SELECT job_url FROM opportunities WHERE id=?", (oid,)).fetchone()
                url = b.get("url") or (row and row["job_url"])
                if not url:
                    raise ValueError("No URL to capture")
                res = capture_snapshot(oid, url)
                with DB_LOCK, db() as c:
                    return self.send_json({"result": res, "opportunity": get_opp(c, oid)})

        if p0 == "snapshots" and p1 and method == "GET":
            with DB_LOCK, db() as c:
                r = c.execute("SELECT * FROM snapshots WHERE id=?", (int(p1),)).fetchone()
                return self.send_json(dict(r)) if r else self.send_json({"error": "not found"}, 404)

        if p0 == "activities" and p1 and method == "DELETE":
            with DB_LOCK, db() as c:
                c.execute("DELETE FROM activities WHERE id=?", (int(p1),))
                return self.send_json({"ok": True})

        if p0 == "leads":
            with DB_LOCK, db() as c:
                if method == "GET" and not p1:
                    rows = c.execute("""SELECT l.id, l.source_id, l.company, l.title, l.location, l.work_mode, l.url, l.posted_at,
                        l.comp_text, l.geo_hint, l.geo_hint_reason, l.contract, l.employment, l.first_seen, l.last_seen, l.status, l.opp_id, l.still_listed,
                        s.name source_name, s.website, s.kind source_kind FROM leads l LEFT JOIN feed_sources s ON s.id=l.source_id
                        ORDER BY l.first_seen DESC""").fetchall()
                    logos = {}
                    out = []
                    for r in rows:
                        d = dict(r)
                        w = d.get("website") or ""
                        if w not in logos:
                            dom = re.sub(r"^https?://(www\.)?", "", w).split("/")[0].lower()
                            fn = re.sub(r"[^a-z0-9.-]", "", dom) + ".png"
                            logos[w] = fn if dom and os.path.exists(os.path.join(LOGO_DIR, fn)) else ""
                        d["logo"] = logos[w]
                        out.append(d)
                    return self.send_json(out)
                lid = int(p1)
                if method == "GET" and not p2:
                    r = c.execute("SELECT * FROM leads WHERE id=?", (lid,)).fetchone()
                    return self.send_json(dict(r)) if r else self.send_json({"error": "not found"}, 404)
                if method == "POST" and p2 == "promote":
                    b = self.body()
                    res = promote_lead(c, lid, b.get("link_to"), b.get("force"))
                    site = res.pop("website", "")
                    if site:
                        c.commit()
                        threading.Thread(target=attach_logo, args=(res["id"], site), daemon=True).start()
                    return self.send_json(res)
                if method == "POST" and p2 in ("dismiss", "restore"):
                    c.execute("UPDATE leads SET status=? WHERE id=? AND status != 'tracked'", ("dismissed" if p2 == "dismiss" else "new", lid))
                    return self.send_json({"ok": True})

        if p0 == "sources":
            if method == "POST" and p1 == "run-all":
                return self.send_json(run_all_sources("manual"))
            if method == "POST" and p1 == "detect":
                slug = re.sub(r"[^a-z0-9-]", "", (self.body().get("slug") or "").lower())
                return self.send_json(detect_ats(slug) if slug else [])
            if method == "POST" and p1 and p2 == "run":
                return self.send_json(run_source(int(p1)))
            with DB_LOCK, db() as c:
                if method == "GET":
                    rows = [dict(r) for r in c.execute("""SELECT s.*, (SELECT COUNT(*) FROM leads l WHERE l.source_id=s.id AND l.status='new') new_leads,
                             (SELECT COUNT(*) FROM leads l WHERE l.source_id=s.id) total_leads FROM feed_sources s ORDER BY s.name""")]
                    for r in rows:
                        r["config"] = json.loads(r["config"] or "{}")
                    return self.send_json(rows)
                if method == "POST" and not p1:
                    b = self.body()
                    if b.get("kind") not in SOURCE_KINDS:
                        raise ValueError("kind must be one of: " + ", ".join(SOURCE_KINDS))
                    cur = c.execute("INSERT INTO feed_sources(name, kind, config, website, enabled, created_at) VALUES (?,?,?,?,?,?)",
                                    (b.get("name") or "Source", b["kind"], json.dumps(b.get("config") or {}), b.get("website", ""), 1, now_iso()))
                    if b.get("website"):
                        threading.Thread(target=fetch_logo, args=(b["website"],), daemon=True).start()
                    return self.send_json({"id": cur.lastrowid}, 201)
                sid = int(p1)
                if method == "PATCH":
                    b = self.body()
                    for k in ("name", "website", "enabled"):
                        if k in b:
                            c.execute("UPDATE feed_sources SET %s=? WHERE id=?" % k, (b[k], sid))
                    if "config" in b:
                        c.execute("UPDATE feed_sources SET config=? WHERE id=?", (json.dumps(b["config"]), sid))
                    return self.send_json({"ok": True})
                if method == "DELETE":
                    c.execute("DELETE FROM leads WHERE source_id=? AND status IN ('new','dismissed')", (sid,))
                    c.execute("DELETE FROM feed_sources WHERE id=?", (sid,))
                    return self.send_json({"ok": True})

        if p0 == "audits" and method == "GET":
            with DB_LOCK, db() as c:
                if p1:
                    r = c.execute("SELECT * FROM audits WHERE id=?", (int(p1),)).fetchone()
                    d = dict(r)
                    d["items"] = json.loads(d["items"] or "[]")
                    return self.send_json(d)
                return self.send_json([dict(r) for r in c.execute("SELECT id, created_at, kind, title, summary FROM audits ORDER BY id DESC LIMIT 200")])

        if p0 == "import" and p1 == "csv" and method == "POST":
            b = self.body()
            return self.send_json(import_csv(b.get("text", ""), b.get("filename") or "import.csv"))

        if p0 == "backup" and method == "POST":
            return self.send_json({"file": make_backup(), "folder": BACKUP_DIR})
        if p0 == "backup" and method == "GET":
            files = sorted([f for f in os.listdir(BACKUP_DIR) if f.endswith(".zip")], reverse=True)
            return self.send_json({"files": files, "folder": BACKUP_DIR})
        if p0 == "export" and method == "GET":
            b = json.dumps(export_all(), ensure_ascii=False, indent=1, default=str).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Disposition", 'attachment; filename="pm-job-hunt-export-%s.json"' % today())
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            return self.wfile.write(b)

        return self.send_json({"error": "unknown endpoint %s %s" % (method, "/".join(parts))}, 404)


def main():
    init_db()
    if "--no-scheduler" not in sys.argv and not DEMO:
        threading.Thread(target=scheduler, daemon=True).start()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print("PM Job Hunt running at http://%s:%d  (data: %s)" % (HOST, PORT, DATA), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
