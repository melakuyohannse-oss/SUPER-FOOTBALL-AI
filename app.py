# ============================================================
# SUPER FOOTBALL AI
# COMPLETE ALL-IN-ONE FLASK WEB APP + ADMIN ANALYTICS
# PYDROID 3 COMPATIBLE
# ============================================================

import os
import json
import math
import time
import re
import html
import sqlite3
import uuid
import hmac
import requests
import xml.etree.ElementTree as ET

from datetime import datetime, timedelta
from functools import wraps
from flask import (
    Flask, request, render_template_string, jsonify,
    g, redirect, url_for, session as login_session
)

# ============================================================
# CONFIGURATION
# ============================================================

FOOTBALL_DATA_URL = "https://api.football-data.org/v4"

OPENFOOTBALL_BASE = (
    "https://raw.githubusercontent.com/"
    "openfootball/football.json/master"
)

HISTORY_FILE = "super_football_ai_history.json"

ANALYTICS_DB = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "super_football_analytics.db"
)

FD_TOKEN = os.getenv("FD_TOKEN", "")

ADMIN_PASSWORD = os.getenv("SUPER_FOOTBALL_ADMIN_PASSWORD", "")

app = Flask(__name__)

app.secret_key = os.getenv(
    "SUPER_FOOTBALL_SECRET_KEY",
    "CHANGE-THIS-TO-A-LONG-RANDOM-SECRET-KEY"
)

LIVE_TIMEOUT_SECONDS = 90

COMPETITIONS = {
    "PL": "Premier League",
    "PD": "La Liga",
    "BL1": "Bundesliga",
    "SA": "Serie A",
    "FL1": "Ligue 1",
    "CL": "Champions League",
    "PPL": "Primeira Liga",
    "DED": "Eredivisie",
    "ELC": "English Championship",
    "SAU1": "Saudi Pro League",
    "SCO1": "Scottish Premiership",
    "TUR1": "Turkish Süper Lig",
    "EFL1": "English League One",
    "EFL2": "English League Two",
    "ARG1": "Argentine Primera División",
    "BRA1": "Brazilian Série A",
    "NOR1": "Norwegian Eliteserien",
    "SWE1": "Swedish Allsvenskan",
    "KOR1": "South Korean K League 1",
    "JPN1": "Japanese J1 League",
    "ESP2": "Spanish Segunda División",
    "AUS1": "Australian A-League Men",
    "FAC": "FA Cup",
    "EFL_CUP": "EFL Cup (Carabao Cup)",
    "EL": "UEFA Europa League",
    "MEX1": "Liga MX",
    "CDR": "Copa del Rey",
    "COPPA": "Coppa Italia",
    "CDF": "Coupe de France",
    "MLS": "Major League Soccer (MLS)"
}

OPENFOOTBALL_COMPETITIONS = {
    "PL": "en.1",
    "BL1": "de.1",
    "PD": "es.1",
    "SA": "it.1",
    "FL1": "fr.1",
    "ELC": "en.2",
    "SAU1": "ksa.1",
    "SCO1": "sco.1",
    "PPL": "por.1",
    "TUR1": "tur.1",
    "EFL1": "eng.3",
    "EFL2": "eng.4",
    "ARG1": "arg.1",
    "BRA1": "bra.1",
    "NOR1": "nor.1",
    "SWE1": "swe.1",
    "KOR1": "kor.1",
    "JPN1": "jpn.1",
    "ESP2": "esp.2",
    "AUS1": "aus.1",
    "FAC": "eng.fa",
    "EFL_CUP": "eng.league_cup",
    "EL": "uefa.europa",
    "MEX1": "mex.1",
    "CDR": "esp.copa_del_rey",
    "COPPA": "ita.coppa_italia",
    "CDF": "fra.coupe_de_france",
    "MLS": "usa.1"
}

session = requests.Session()
session.headers.update({
    "User-Agent": "SUPER-FOOTBALL-AI/1.0"
})

# ============================================================
# ANALYTICS DATABASE
# ============================================================

def analytics_now():
    return datetime.now().replace(
        microsecond=0
    ).isoformat(sep=" ")


def analytics_db():

    connection = sqlite3.connect(
        ANALYTICS_DB,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    return connection


def init_analytics():

    connection = analytics_db()

    try:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS visitors (
                visitor_id TEXT PRIMARY KEY,
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                device TEXT NOT NULL DEFAULT 'Unknown'
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS page_views (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                visitor_id TEXT NOT NULL,
                path TEXT NOT NULL,
                viewed_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS search_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                visitor_id TEXT NOT NULL,
                category TEXT NOT NULL,
                term TEXT NOT NULL,
                searched_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_page_views_date
            ON page_views(viewed_at)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_page_views_visitor
            ON page_views(visitor_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_search_date
            ON search_events(searched_at)
        """)

        connection.commit()

    finally:
        connection.close()


def analytics_device():

    user_agent = request.headers.get(
        "User-Agent", ""
    ).lower()

    if "tablet" in user_agent or "ipad" in user_agent:
        return "Tablet"

    if any(x in user_agent for x in [
        "mobile", "android", "iphone"
    ]):
        return "Mobile"

    return "Desktop"


@app.before_request
def analytics_before_request():

    visitor_id = request.cookies.get("sfai_visitor")

    if not visitor_id or len(visitor_id) > 80:
        visitor_id = str(uuid.uuid4())

    g.analytics_visitor_id = visitor_id

    try:

        now = analytics_now()
        device = analytics_device()

        connection = analytics_db()

        connection.execute("""
            INSERT INTO visitors (
                visitor_id,
                first_seen,
                last_seen,
                device
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(visitor_id)
            DO UPDATE SET
                last_seen = excluded.last_seen,
                device = excluded.device
        """, (
            visitor_id,
            now,
            now,
            device
        ))

        # Track normal website pages only.
        # API calls, admin pages and static files are excluded.

        if (
            request.method == "GET"
            and not request.path.startswith("/api/")
            and not request.path.startswith("/admin")
            and not request.path.startswith("/static/")
        ):

            connection.execute("""
                INSERT INTO page_views (
                    visitor_id,
                    path,
                    viewed_at
                )
                VALUES (?, ?, ?)
            """, (
                visitor_id,
                request.path[:250],
                now
            ))

        connection.commit()
        connection.close()

    except Exception as e:
        print("ANALYTICS ERROR:", e)


@app.after_request
def analytics_after_request(response):

    try:

        if hasattr(g, "analytics_visitor_id"):

            response.set_cookie(
                "sfai_visitor",
                g.analytics_visitor_id,
                max_age=31536000,
                httponly=True,
                samesite="Lax",
                secure=request.is_secure
            )

    except Exception as e:
        print("ANALYTICS COOKIE ERROR:", e)

    return response


def record_search(category, term):

    try:

        visitor_id = getattr(
            g,
            "analytics_visitor_id",
            None
        )

        if not visitor_id:
            return

        category = str(category)[:80]
        term = str(term)[:250]

        connection = analytics_db()

        connection.execute("""
            INSERT INTO search_events (
                visitor_id,
                category,
                term,
                searched_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            visitor_id,
            category,
            term,
            analytics_now()
        ))

        connection.commit()
        connection.close()

    except Exception as e:
        print("SEARCH ANALYTICS ERROR:", e)


@app.route("/api/analytics/heartbeat", methods=["POST"])
def analytics_heartbeat():

    return jsonify({
        "ok": True,
        "time": analytics_now()
    })


# ============================================================
# ADMIN LOGIN AND DASHBOARD
# ============================================================

ADMIN_LOGIN_PAGE = r"""
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SUPER FOOTBALL AI - Admin Login</title>
<style>
*{box-sizing:border-box}
body{
    margin:0;
    min-height:100vh;
    display:flex;
    align-items:center;
    justify-content:center;
    background:#030817;
    color:white;
    font-family:Arial,sans-serif;
    padding:15px
}
.login{
    width:100%;
    max-width:400px;
    background:#102342;
    border:1px solid #28466d;
    border-radius:20px;
    padding:25px;
    box-shadow:0 15px 50px #0008
}
h1{text-align:center;color:#00c8ff;font-size:23px}
p{text-align:center;color:#9fb2d0;font-size:13px}
input{
    width:100%;
    padding:15px;
    margin-top:15px;
    border-radius:10px;
    border:1px solid #35547c;
    background:#061329;
    color:white;
    font-size:16px
}
button{
    width:100%;
    padding:15px;
    margin-top:15px;
    border:0;
    border-radius:10px;
    background:linear-gradient(100deg,#087cff,#00c8ff);
    color:#001326;
    font-weight:bold;
    font-size:15px
}
.error{
    background:#512532;
    color:#ffdce3;
    padding:12px;
    border-radius:10px;
    margin-top:15px
}
</style>
</head>
<body>
<div class="login">
<h1>♛ SUPER FOOTBALL AI</h1>
<p>ADMIN CONTROL PANEL</p>

{% if error %}
<div class="error">{{error}}</div>
{% endif %}

<form method="post">
<input
    type="password"
    name="password"
    placeholder="Admin Password"
    required
>
<button type="submit">LOGIN TO DASHBOARD</button>
</form>
</div>
</body>
</html>
"""


ADMIN_DASHBOARD = r"""
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="30">
<title>SUPER FOOTBALL AI - Admin Dashboard</title>

<style>
:root{
    --bg:#030817;
    --panel:#0b1730;
    --card:#102342;
    --blue:#087cff;
    --cyan:#00c8ff;
    --gold:#f7bd32;
    --text:#f5f8ff;
    --muted:#9fb2d0;
    --line:#233b62;
}
*{box-sizing:border-box}
body{
    margin:0;
    background:radial-gradient(ellipse at 50% 0%,#102b60 0,#030817 55%);
    color:var(--text);
    font-family:Arial,sans-serif
}
.wrap{
    max-width:1200px;
    margin:auto;
    padding:15px
}
.header{
    display:flex;
    justify-content:space-between;
    align-items:center;
    gap:10px;
    flex-wrap:wrap;
    margin-bottom:20px
}
.brand{
    font-size:22px;
    font-weight:900;
    color:var(--cyan)
}
.logout{
    background:#512532;
    color:white;
    border:1px solid #a34c60;
    padding:11px 16px;
    border-radius:10px;
    font-weight:bold
}
h2{
    color:#68ddff;
    font-size:19px;
    margin-top:25px
}
.grid{
    display:grid;
    grid-template-columns:repeat(auto-fit,minmax(170px,1fr));
    gap:12px
}
.metric{
    background:linear-gradient(145deg,#102342,#09172e);
    border:1px solid var(--line);
    border-radius:16px;
    padding:18px
}
.metric span{
    color:var(--muted);
    font-size:13px
}
.metric strong{
    display:block;
    font-size:30px;
    margin-top:12px;
    color:var(--cyan)
}
.card{
    background:linear-gradient(145deg,#102342,#09172e);
    border:1px solid var(--line);
    border-radius:16px;
    padding:16px;
    margin-top:15px;
    overflow:hidden
}
.table-wrap{overflow-x:auto}
table{
    width:100%;
    min-width:500px;
    border-collapse:collapse;
    font-size:13px
}
th,td{
    padding:12px 9px;
    border-bottom:1px solid #2b405a;
    text-align:left
}
th{color:#68ddff}
td{color:#e2edff}
.muted{color:var(--muted);font-size:12px}
.pill{
    display:inline-block;
    padding:5px 9px;
    border-radius:20px;
    background:#123b63;
    color:#7be5ff;
    font-size:11px
}
.footer{
    text-align:center;
    color:#7188a9;
    font-size:12px;
    padding:25px
}
@media(max-width:520px){
    .wrap{padding:9px}
    .metric strong{font-size:25px}
}
</style>
</head>

<body>
<div class="wrap">

<div class="header">
    <div class="brand">♛ SUPER FOOTBALL AI | ADMIN</div>

    <form method="post" action="/admin/logout">
        <button class="logout">LOGOUT</button>
    </form>
</div>

<p class="muted">
    Website analytics dashboard • Automatically refreshes every 30 seconds
</p>

<h2>📊 VISITOR ANALYTICS</h2>

<div class="grid">

<div class="metric">
<span>Total Visitors</span>
<strong>{{total_visitors}}</strong>
</div>

<div class="metric">
<span>Live Visitors</span>
<strong>{{live_visitors}}</strong>
</div>

<div class="metric">
<span>Today's Visitors</span>
<strong>{{today_visitors}}</strong>
</div>

<div class="metric">
<span>Today's Page Views</span>
<strong>{{today_views}}</strong>
</div>

<div class="metric">
<span>Last 7 Days Visitors</span>
<strong>{{week_visitors}}</strong>
</div>

<div class="metric">
<span>Last 30 Days Visitors</span>
<strong>{{month_visitors}}</strong>
</div>

</div>

<h2>📄 MOST VISITED PAGES</h2>
<div class="card">
<div class="table-wrap">
<table>
<tr><th>Page</th><th>Page Views</th></tr>
{% for item in top_pages %}
<tr>
<td>{{item.path}}</td>
<td>{{item.total}}</td>
</tr>
{% else %}
<tr><td colspan="2">No page data yet.</td></tr>
{% endfor %}
</table>
</div>
</div>

<h2>🔎 MOST SEARCHED ITEMS</h2>
<div class="card">
<div class="table-wrap">
<table>
<tr><th>Category</th><th>Search / Selection</th><th>Times</th></tr>
{% for item in top_searches %}
<tr>
<td>{{item.category}}</td>
<td>{{item.term}}</td>
<td>{{item.total}}</td>
</tr>
{% else %}
<tr><td colspan="3">No search data yet.</td></tr>
{% endfor %}
</table>
</div>
</div>

<h2>📱 DEVICES</h2>
<div class="card">
<div class="table-wrap">
<table>
<tr><th>Device</th><th>Visitors</th></tr>
{% for item in devices %}
<tr>
<td>{{item.device}}</td>
<td>{{item.total}}</td>
</tr>
{% else %}
<tr><td colspan="2">No device data yet.</td></tr>
{% endfor %}
</table>
</div>
</div>

<h2>🕒 RECENT PAGE ACTIVITY</h2>
<div class="card">
<div class="table-wrap">
<table>
<tr>
<th>Time</th>
<th>Page</th>
<th>Device</th>
</tr>
{% for item in recent %}
<tr>
<td>{{item.viewed_at}}</td>
<td>{{item.path}}</td>
<td><span class="pill">{{item.device}}</span></td>
</tr>
{% else %}
<tr><td colspan="3">No activity yet.</td></tr>
{% endfor %}
</table>
</div>
</div>

<div class="footer">
SUPER FOOTBALL AI ADMIN ANALYTICS<br>
Visitor tracking uses anonymous browser identifiers. IP addresses are not stored.
</div>

</div>
</body>
</html>
"""


def admin_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not login_session.get("sfai_admin"):
            return redirect(url_for("admin_login"))

        return function(*args, **kwargs)

    return wrapper


@app.route("/admin", methods=["GET", "POST"])
def admin_login():

    if not ADMIN_PASSWORD:

        return render_template_string(
            ADMIN_LOGIN_PAGE,
            error=(
                "Admin password is not configured. "
                "Set SUPER_FOOTBALL_ADMIN_PASSWORD first."
            )
        )

    if request.method == "POST":

        supplied = request.form.get(
            "password", ""
        )

        if hmac.compare_digest(
            str(supplied),
            str(ADMIN_PASSWORD)
        ):

            login_session["sfai_admin"] = True

            return redirect(
                url_for("admin_dashboard")
            )

        return render_template_string(
            ADMIN_LOGIN_PAGE,
            error="Incorrect password."
        )

    return render_template_string(
        ADMIN_LOGIN_PAGE,
        error=""
    )


@app.route("/admin/logout", methods=["POST"])
def admin_logout():

    login_session.pop("sfai_admin", None)

    return redirect(url_for("admin_login"))


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():

    now = datetime.now()

    today_start = now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    ).isoformat(sep=" ")

    live_start = (
        now - timedelta(seconds=LIVE_TIMEOUT_SECONDS)
    ).isoformat(sep=" ")

    week_start = (
        now - timedelta(days=7)
    ).isoformat(sep=" ")

    month_start = (
        now - timedelta(days=30)
    ).isoformat(sep=" ")

    connection = analytics_db()

    try:

        total_visitors = connection.execute("""
            SELECT COUNT(*) AS total
            FROM visitors
        """).fetchone()["total"]

        live_visitors = connection.execute("""
            SELECT COUNT(*) AS total
            FROM visitors
            WHERE last_seen >= ?
        """, (live_start,)).fetchone()["total"]

        today_visitors = connection.execute("""
            SELECT COUNT(DISTINCT visitor_id) AS total
            FROM page_views
            WHERE viewed_at >= ?
        """, (today_start,)).fetchone()["total"]

        today_views = connection.execute("""
            SELECT COUNT(*) AS total
            FROM page_views
            WHERE viewed_at >= ?
        """, (today_start,)).fetchone()["total"]

        week_visitors = connection.execute("""
            SELECT COUNT(DISTINCT visitor_id) AS total
            FROM page_views
            WHERE viewed_at >= ?
        """, (week_start,)).fetchone()["total"]

        month_visitors = connection.execute("""
            SELECT COUNT(DISTINCT visitor_id) AS total
            FROM page_views
            WHERE viewed_at >= ?
        """, (month_start,)).fetchone()["total"]

        top_pages = connection.execute("""
            SELECT
                path,
                COUNT(*) AS total
            FROM page_views
            GROUP BY path
            ORDER BY total DESC
            LIMIT 20
        """).fetchall()

        top_searches = connection.execute("""
            SELECT
                category,
                term,
                COUNT(*) AS total
            FROM search_events
            GROUP BY category, term
            ORDER BY total DESC
            LIMIT 30
        """).fetchall()

        devices = connection.execute("""
            SELECT
                device,
                COUNT(*) AS total
            FROM visitors
            GROUP BY device
            ORDER BY total DESC
        """).fetchall()

        recent = connection.execute("""
            SELECT
                p.path,
                p.viewed_at,
                v.device
            FROM page_views p
            LEFT JOIN visitors v
                ON p.visitor_id = v.visitor_id
            ORDER BY p.id DESC
            LIMIT 50
        """).fetchall()

    finally:
        connection.close()

    return render_template_string(
        ADMIN_DASHBOARD,
        total_visitors=total_visitors,
        live_visitors=live_visitors,
        today_visitors=today_visitors,
        today_views=today_views,
        week_visitors=week_visitors,
        month_visitors=month_visitors,
        top_pages=top_pages,
        top_searches=top_searches,
        devices=devices,
        recent=recent
    )


# ============================================================
# CACHE
# ============================================================

OPENFOOTBALL_CACHE = {}
OPENFOOTBALL_CACHE_SECONDS = 1800

NEWS_CACHE = {
    "time": 0,
    "items": []
}

NEWS_CACHE_SECONDS = 300

# ============================================================
# FOOTBALL NEWS SOURCES
# ============================================================

NEWS_FEEDS = {
    "BBC Sport": "https://feeds.bbci.co.uk/sport/football/rss.xml",
    "Sky Sports": "https://www.skysports.com/rss/11095",
    "The Guardian": "https://www.theguardian.com/football/rss",
    "ESPN": (
        "https://news.google.com/rss/search?"
        "q=site:espn.com/soccer&hl=en-US&gl=US&ceid=US:en"
    )
}

# ============================================================
# WEBSITE TEMPLATE
# ============================================================

PAGE = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SUPER FOOTBALL AI</title>

<style>
:root {
    --bg:#030817;
    --panel:#0b1730;
    --card:#101f3b;
    --blue:#087cff;
    --cyan:#00c8ff;
    --gold:#f7bd32;
    --text:#f5f8ff;
    --muted:#9fb2d0;
    --line:#233b62;
}

* { box-sizing:border-box; }

body {
    margin:0;
    background:radial-gradient(ellipse at 50% 0%,#102b60 0,#030817 55%);
    color:var(--text);
    font-family:Arial,sans-serif;
}

.wrap {
    width:100%;
    max-width:1100px;
    margin:auto;
    padding:12px;
}

.topbar {
    display:flex;
    align-items:center;
    justify-content:space-between;
    gap:10px;
    padding:10px 4px 15px;
}

.brand {
    display:flex;
    align-items:center;
    gap:12px;
    font-weight:900;
    letter-spacing:1px;
}

.crown {
    font-size:45px;
    color:var(--gold);
}

.brandname {
    font-size:20px;
    line-height:1.05;
    font-style:italic;
}

.brandname span { color:var(--cyan); }

.global {
    border:1px solid #34558c;
    border-radius:30px;
    padding:10px 14px;
    background:#0b1730;
}

.hero {
    border:1px solid #174a91;
    border-radius:22px;
    background:#06132b;
    text-align:center;
    overflow:hidden;
    box-shadow:0 10px 40px #00143c99;
}

.hero-fallback {
    padding:45px 12px;
    background:linear-gradient(120deg,#08142b,#063b80,#030817);
}

.hero h1 {
    font-size:clamp(28px,6vw,58px);
    margin:0;
    font-style:italic;
    font-weight:900;
}

.hero h1 span { color:#00bfff; }

.hero p {
    letter-spacing:3px;
    color:#b8d8ff;
}

nav {
    display:grid;
    grid-template-columns:repeat(3,1fr);
    gap:9px;
    margin:15px 0;
}

nav a {
    display:block;
    text-align:center;
    text-decoration:none;
    color:#eaf4ff;
    background:linear-gradient(135deg,#102746,#0b1a32);
    border:1px solid #28466d;
    border-radius:12px;
    padding:13px 5px;
    font-weight:bold;
    font-size:13px;
}

.card {
    background:linear-gradient(145deg,#102342,#09172e);
    border:1px solid var(--line);
    border-radius:18px;
    padding:18px;
    margin:14px 0;
    box-shadow:0 8px 28px #0005;
}

h2 {
    font-size:22px;
    margin:3px 0 18px;
}

h3 {
    font-size:16px;
    color:#65dfff;
    margin:22px 0 10px;
}

label {
    display:block;
    color:#d4e4fa;
    font-weight:bold;
    font-size:14px;
    margin:15px 0 7px;
}

select,input {
    width:100%;
    padding:14px;
    border-radius:11px;
    border:1px solid #35547c;
    background:#061329;
    color:white;
    font-size:15px;
    outline:none;
}

button,.btn {
    width:100%;
    display:block;
    border:0;
    border-radius:12px;
    padding:15px;
    margin-top:16px;
    background:linear-gradient(100deg,#087cff,#00c8ff);
    color:#001326;
    font-size:15px;
    font-weight:900;
    text-align:center;
    text-decoration:none;
    cursor:pointer;
}

.result {
    background:#061329;
    border:1px solid #29466e;
    border-radius:14px;
    padding:15px;
    margin-top:17px;
}

.match-title {
    text-align:center;
    font-size:19px;
    font-weight:bold;
    line-height:1.5;
    margin-bottom:12px;
}

.big {
    text-align:center;
    color:#69e4ff;
    font-size:26px;
    font-weight:bold;
    padding:14px 0;
}

.row {
    display:flex;
    justify-content:space-between;
    align-items:center;
    gap:10px;
    padding:12px 5px;
    border-bottom:1px solid #223b5e;
}

.row:last-child { border:0; }
.row span { color:#c6d8ef; }
.row b { text-align:right; }

.bar {
    width:100%;
    height:8px;
    background:#243a59;
    border-radius:20px;
    overflow:hidden;
    margin-top:7px;
}

.fill {
    height:100%;
    background:linear-gradient(90deg,#087cff,#00e0d0);
    border-radius:20px;
}

.prob { margin:12px 0; }

.prob-head {
    display:flex;
    justify-content:space-between;
    font-size:14px;
}

.error {
    background:#512532;
    border:1px solid #a34c60;
    color:#ffdce3;
    padding:13px;
    border-radius:11px;
    margin:12px 0;
}

.notice {
    background:#332b18;
    border:1px solid #705a26;
    color:#ffe5a7;
    padding:13px;
    border-radius:12px;
    margin:15px 0;
    font-size:13px;
    line-height:1.5;
}

.small {
    color:var(--muted);
    font-size:12px;
    line-height:1.6;
}

table {
    width:100%;
    border-collapse:collapse;
    font-size:13px;
    min-width:500px;
}

th,td {
    text-align:left;
    padding:11px 8px;
    border-bottom:1px solid #2b405a;
}

th { color:#68ddff; }

.table-wrap {
    overflow-x:auto;
    margin-top:15px;
}

footer {
    text-align:center;
    color:#7188a9;
    font-size:12px;
    padding:20px 5px;
}

.loading {
    color:#72dfff;
    font-size:12px;
    margin-top:7px;
}

.news-card {
    background:#101f3b;
    padding:14px;
    margin:12px 0;
    border-radius:12px;
}

.news-card a {
    color:#00c8ff;
    display:block;
    margin-top:10px;
}

@media(max-width:520px) {
    nav { grid-template-columns:repeat(2,1fr); }
    .wrap { padding:9px; }
    .card { padding:14px; }
    .brandname { font-size:16px; }
}
</style>
</head>

<body>
<div class="wrap">

<div class="topbar">
    <div class="brand">
        <div class="crown">♛</div>
        <div class="brandname">
            SUPER<br>
            FOOTBALL <span>AI</span>
        </div>
    </div>
    <div class="global">🌐 GLOBAL⌄</div>
</div>

<div class="hero">
    <div class="hero-fallback">
        <h1>SUPER FOOTBALL <span>AI</span></h1>
        <p>SMART PREDICTIONS • BIGGER VICTORY</p>
        <h3>⚽ AI ANALYSIS • FOOTBALL DATA • OPENFOOTBALL</h3>
    </div>
</div>

<nav>
<a href="/">⚽ Match Prediction</a>
<a href="/multiple">📊 Multiple Matches</a>
<a href="/team">📈 Team Form</a>
<a href="/h2h">⚔️ Head To Head</a>
<a href="/table">🏆 League Table</a>
<a href="/finished">📋 Finished Matches</a>
<a href="/live">🔴 Live Scores</a>
<a href="/history">🗂 History</a>
<a href="/accuracy">🎯 Accuracy</a>
</nav>

{% if error %}
<div class="error">⚠️ {{error}}</div>
{% endif %}

{% if message %}
<div class="notice">{{message}}</div>
{% endif %}

{% if page == "predict" %}

<div class="card">
<h2>⚽ Match Prediction</h2>

<form method="post">
<label>🏆 Select Competition</label>
<select name="competition">
{% for c,n in competitions.items() %}
<option value="{{c}}" {% if selected==c %}selected{% endif %}>{{n}}</option>
{% endfor %}
</select>

<button name="action" value="load">LOAD TEAMS</button>

{% if teams %}
<label>🏠 Home Team</label>
<select name="home_id">
{% for t in teams %}
<option value="{{t.id}}" {% if home_id|string==t.id|string %}selected{% endif %}>{{t.name}}</option>
{% endfor %}
</select>

<label>✈️ Away Team</label>
<select name="away_id">
{% for t in teams %}
<option value="{{t.id}}" {% if away_id|string==t.id|string %}selected{% endif %}>{{t.name}}</option>
{% endfor %}
</select>

<button name="action" value="predict">ANALYZE MATCH ⚡</button>
{% endif %}
</form>

{% if prediction %}
<div class="result">
<div class="match-title">{{home_name}} vs {{away_name}}</div>

<div class="big">
{{'%.2f'|format(prediction.home_xg)}} - {{'%.2f'|format(prediction.away_xg)}}
<div class="small">EXPECTED GOALS (xG)</div>
</div>

<h3>📊 Match Outcome Probabilities</h3>

{% for label,key in [('Home Win','home'),('Draw','draw'),('Away Win','away')] %}
<div class="prob">
<div class="prob-head">
<span>{{label}}</span>
<b>{{'%.1f'|format(prediction[key]*100)}}%</b>
</div>
<div class="bar">
<div class="fill" style="width:{{prediction[key]*100}}%"></div>
</div>
</div>
{% endfor %}

<h3>⚽ Goal Markets</h3>
{% for label,key in [('Over 1.5 Goals','over15'),('Over 2.5 Goals','over25'),('Over 3.5 Goals','over35'),('Both Teams To Score','btts')] %}
<div class="row">
<span>{{label}}</span>
<b>{{'%.1f'|format(prediction[key]*100)}}%</b>
</div>
{% endfor %}

<h3>🎯 Most Likely Scores</h3>
{% for h,a,p in prediction.scores %}
<div class="row">
<span>{{h}} - {{a}}</span>
<b>{{'%.2f'|format(p*100)}}%</b>
</div>
{% endfor %}

<div class="notice">
Form sample: {{prediction.home_played}} home-team matches,
{{prediction.away_played}} away-team matches.
<br>
Data Sources: {{prediction.data_sources|join(', ')}}
</div>
</div>
{% endif %}
</div>

{% elif page == "multiple" %}

<div class="card">
<h2>📊 Multiple Match Predictions</h2>

<form method="post">
<label>Competition</label>
<select name="competition">
{% for c,n in competitions.items() %}
<option value="{{c}}" {% if selected==c %}selected{% endif %}>{{n}}</option>
{% endfor %}
</select>

<label>Number of Matches</label>
<select name="count">
{% for n in range(1,6) %}
<option value="{{n}}" {% if count==n %}selected{% endif %}>{{n}} Matches</option>
{% endfor %}
</select>
<button>LOAD TEAM SELECTIONS</button>
</form>

{% if teams %}
<form method="post">
<input type="hidden" name="competition" value="{{selected}}">
<input type="hidden" name="count" value="{{count}}">

{% for i in range(count) %}
<h3>⚽ Match {{i+1}}</h3>

<label>Home Team</label>
<select name="home{{i}}">
{% for t in teams %}
<option value="{{t.id}}">{{t.name}}</option>
{% endfor %}
</select>

<label>Away Team</label>
<select name="away{{i}}">
{% for t in teams %}
<option value="{{t.id}}">{{t.name}}</option>
{% endfor %}
</select>
{% endfor %}

<button name="run" value="yes">PREDICT ALL MATCHES ⚡</button>
</form>
{% endif %}

{% for item in results %}
<div class="result">
<div class="match-title">{{item.names}}</div>
<div class="row"><span>Home</span><b>{{item.h}}%</b></div>
<div class="row"><span>Draw</span><b>{{item.d}}%</b></div>
<div class="row"><span>Away</span><b>{{item.a}}%</b></div>
<div class="row"><span>xG</span><b>{{item.xg}}</b></div>
<div class="row"><span>Top Score</span><b>{{item.score}}</b></div>
<div class="small">Sources: {{item.sources}}</div>
</div>
{% endfor %}
</div>

{% elif page == "team" or page == "h2h" %}

<div class="card">
<h2>{{title}}</h2>

<form method="post" id="teamForm">
<label>🏆 Competition</label>
<select name="competition" id="competition">
{% for c,n in competitions.items() %}
<option value="{{c}}" {% if selected==c %}selected{% endif %}>{{n}}</option>
{% endfor %}
</select>

<label>⚽ Team 1</label>
<select name="team1" id="team1" required>
<option value="">Loading teams...</option>
</select>

{% if page=="h2h" %}
<label>⚽ Team 2</label>
<select name="team2" id="team2" required>
<option value="">Loading teams...</option>
</select>
{% endif %}

<div class="loading" id="teamStatus"></div>
<button>ANALYZE {{ "HEAD TO HEAD" if page=="h2h" else "TEAM FORM" }}</button>
</form>

{% if data %}
<div class="result">
{% for line in data %}
<div class="row"><span>{{line[0]}}</span><b>{{line[1]}}</b></div>
{% endfor %}
</div>
{% endif %}
</div>

{% elif page == "table" or page == "finished" %}

<div class="card">
<h2>{{title}}</h2>
<form method="post">
<label>Competition</label>
<select name="competition">
{% for c,n in competitions.items() %}
<option value="{{c}}" {% if selected==c %}selected{% endif %}>{{n}}</option>
{% endfor %}
</select>
<button>LOAD DATA</button>
</form>

{% if rows %}
<div class="table-wrap">
<table>
<thead>
<tr>{% for h in headers %}<th>{{h}}</th>{% endfor %}</tr>
</thead>
<tbody>
{% for row in rows %}
<tr>{% for cell in row %}<td>{{cell}}</td>{% endfor %}</tr>
{% endfor %}
</tbody>
</table>
</div>
{% endif %}
</div>

{% elif page == "live" %}

<div class="card">
<h2>🔴 Live Scores</h2>
<p class="small">Live football scores from ESPN. Automatically refreshes every 30 seconds.</p>
<div id="liveStatus" class="loading">Loading live matches...</div>
<div id="liveMatches"></div>
<button type="button" onclick="loadLiveScores()">🔄 REFRESH SCORES</button>
</div>

{% elif page == "history" %}

<div class="card">
<h2>🗂 Prediction History</h2>
{% if rows %}
<div class="table-wrap">
<table>
<tr><th>Date</th><th>Match</th><th>Status</th><th>Score</th></tr>
{% for row in rows %}
<tr>{% for c in row %}<td>{{c}}</td>{% endfor %}</tr>
{% endfor %}
</table>
</div>
{% else %}
<p class="small">No predictions saved yet.</p>
{% endif %}
</div>

{% elif page == "accuracy" %}

<div class="card">
<h2>🎯 Accuracy Tracker</h2>
<div class="row"><span>Evaluated</span><b>{{total}}</b></div>
<div class="row"><span>Correct 1X2</span><b>{{correct}} ({{rate}}%)</b></div>
<div class="row"><span>Exact Score</span><b>{{exact}} ({{exact_rate}}%)</b></div>

<h3>Evaluate Prediction</h3>
{% if pending %}
<form method="post">
<label>Pending Prediction</label>
<select name="index">
{% for i,p in pending %}
<option value="{{i}}">{{p.home}} vs {{p.away}}</option>
{% endfor %}
</select>
<label>Actual Home Goals</label>
<input type="number" min="0" name="actual_home" required>
<label>Actual Away Goals</label>
<input type="number" min="0" name="actual_away" required>
<button>SAVE ACTUAL RESULT</button>
</form>
{% else %}
<p class="small">No pending predictions.</p>
{% endif %}
</div>
{% endif %}

<div class="notice">
⚠️ Predictions are statistical estimates, not guarantees.
Verify fixtures and results with official sources.
</div>

{% if page == "predict" %}
<div class="card">
<h2>🌍 Latest Football News</h2>
<div id="newsStatus" class="loading">Loading latest football news...</div>
<div id="footballNews"></div>
</div>
{% endif %}

<footer>
SUPER FOOTBALL AI<br>
SMART PREDICTIONS • BIGGER VICTORY<br>
POWERED BY AI • FOR FOOTBALL FANS
</footer>
</div>

<script>
async function loadTeamDropdowns(){

    const competition=document.getElementById("competition");
    const team1=document.getElementById("team1");
    const status=document.getElementById("teamStatus");

    if(!competition || !team1) return;

    const team2=document.getElementById("team2");

    async function updateTeams(){

        team1.innerHTML='<option value="">Loading...</option>';

        if(team2){
            team2.innerHTML='<option value="">Loading...</option>';
        }

        status.textContent="Loading teams...";

        try{
            const r=await fetch(
                "/api/teams?competition="+encodeURIComponent(competition.value)
            );

            const d=await r.json();

            if(!r.ok || !d.teams || !d.teams.length){
                throw new Error(d.error || "No teams returned.");
            }

            team1.innerHTML="";
            if(team2) team2.innerHTML="";

            d.teams.forEach(t=>{
                let o=document.createElement("option");
                o.value=t.id;
                o.textContent=t.name;
                team1.appendChild(o);

                if(team2){
                    let q=document.createElement("option");
                    q.value=t.id;
                    q.textContent=t.name;
                    team2.appendChild(q);
                }
            });

            if(team2 && team2.options.length>1){
                team2.selectedIndex=1;
            }

            status.textContent=d.teams.length+" teams loaded successfully.";

        }catch(e){
            team1.innerHTML='<option value="">Could not load teams</option>';
            if(team2){
                team2.innerHTML='<option value="">Could not load teams</option>';
            }
            status.textContent=e.message;
        }
    }

    competition.addEventListener("change",updateTeams);
    await updateTeams();

    if(team2){
        team1.addEventListener("change",()=>{
            if(team1.value===team2.value){
                for(let i=0;i<team2.options.length;i++){
                    if(team2.options[i].value!==team1.value){
                        team2.selectedIndex=i;
                        break;
                    }
                }
            }
        });
    }
}

async function loadFootballNews(){

    const box=document.getElementById("footballNews");
    const status=document.getElementById("newsStatus");

    if(!box) return;

    try{
        const response=await fetch("/api/news");
        const articles=await response.json();

        box.innerHTML="";

        if(!articles.length){
            status.textContent="No football news available right now.";
            return;
        }

        status.textContent="Latest football news";

        articles.forEach(article=>{
            const card=document.createElement("div");
            card.className="news-card";

            if(article.image){
                const img=document.createElement("img");
                img.src=article.image;
                img.alt=article.title;
                img.style.cssText="width:100%;max-height:200px;object-fit:cover;border-radius:10px;";
                card.appendChild(img);
            }

            const title=document.createElement("h3");
            title.textContent=article.title;

            const summary=document.createElement("p");
            summary.textContent=article.description || "Read the full story.";

            const source=document.createElement("small");
            source.textContent=article.source+" • "+article.published;

            const link=document.createElement("a");
            link.href=article.link;
            link.target="_blank";
            link.rel="noopener noreferrer";
            link.textContent="Read Full News →";

            card.appendChild(title);
            card.appendChild(summary);
            card.appendChild(source);
            card.appendChild(link);
            box.appendChild(card);
        });

    }catch(e){
        status.textContent="Unable to load football news.";
    }
}

async function loadLiveScores(){

    const status=document.getElementById("liveStatus");
    const box=document.getElementById("liveMatches");

    if(!status || !box) return;

    status.textContent="Loading live scores...";

    try{
        const response=await fetch("/api/live");
        const data=await response.json();

        if(!response.ok){
            throw new Error(data.error || "Unable to load scores.");
        }

        box.innerHTML="";

        if(!data.matches || data.matches.length===0){
            status.textContent="No matches available right now.";
            return;
        }

        status.textContent=data.matches.length+" matches found.";

        data.matches.forEach(match=>{
            const card=document.createElement("div");
            card.className="news-card";

            const league=document.createElement("small");
            league.textContent=match.league;

            const teams=document.createElement("h3");
            teams.textContent=match.home+" vs "+match.away;

            const score=document.createElement("h2");
            score.textContent=match.home_score+" - "+match.away_score;

            const gameStatus=document.createElement("p");
            gameStatus.textContent=match.status;

            card.appendChild(league);
            card.appendChild(teams);
            card.appendChild(score);
            card.appendChild(gameStatus);

            box.appendChild(card);
        });

    }catch(e){
        status.textContent="Unable to load live scores. Please try again.";
    }
}

/* VISITOR ANALYTICS HEARTBEAT */

async function analyticsHeartbeat(){

    try{

        await fetch(
            "/api/analytics/heartbeat",
            {
                method:"POST",
                credentials:"same-origin"
            }
        );

    }catch(e){}
}

document.addEventListener("DOMContentLoaded",()=>{

    loadTeamDropdowns();

    if(document.getElementById("liveMatches")){
        loadLiveScores();
        setInterval(loadLiveScores,30000);
    }

    if(document.getElementById("footballNews")){
        loadFootballNews();
        setInterval(loadFootballNews,60000);
    }

    analyticsHeartbeat();
    setInterval(analyticsHeartbeat,20000);

});
</script>
</body>
</html>
"""

# ============================================================
# FOOTBALL NEWS FUNCTIONS
# ============================================================

def clean_news_text(value):

    if not value:
        return ""

    value = html.unescape(value)
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def get_news_image(item):

    for element in item.iter():

        tag = element.tag.lower()

        if tag.endswith("thumbnail") or tag.endswith("content"):
            url = element.attrib.get("url", "")
            if url.startswith("http"):
                return url

        if tag.endswith("enclosure"):
            url = element.attrib.get("url", "")
            if url.startswith("http"):
                return url

    return ""


def fetch_news():

    now = time.time()

    if (
        NEWS_CACHE["items"]
        and now - NEWS_CACHE["time"] < NEWS_CACHE_SECONDS
    ):
        return NEWS_CACHE["items"]

    news = []
    seen = set()

    for source, feed_url in NEWS_FEEDS.items():

        try:

            response = session.get(feed_url, timeout=12)
            response.raise_for_status()

            root = ET.fromstring(response.content)

            for item in root.iter():

                if not (
                    item.tag.lower().endswith("item")
                    or item.tag.lower().endswith("entry")
                ):
                    continue

                title = ""
                link = ""
                description = ""
                published = ""

                for child in item:

                    tag = child.tag.lower()

                    if tag.endswith("title"):
                        title = clean_news_text(child.text)

                    elif tag.endswith("link"):
                        link = (
                            child.attrib.get("href", "")
                            or (child.text or "")
                        )

                    elif (
                        tag.endswith("description")
                        or tag.endswith("summary")
                    ):
                        description = clean_news_text(child.text)

                    elif (
                        tag.endswith("pubdate")
                        or tag.endswith("published")
                    ):
                        published = clean_news_text(child.text)

                if not title or not link or link in seen:
                    continue

                if not link.startswith("http"):
                    continue

                seen.add(link)

                news.append({
                    "title": title,
                    "link": link,
                    "description": description[:300],
                    "source": source,
                    "published": published,
                    "image": get_news_image(item)
                })

        except Exception as e:
            print("NEWS ERROR:", source, e)

    news.sort(
        key=lambda x: x["published"],
        reverse=True
    )

    NEWS_CACHE["time"] = now
    NEWS_CACHE["items"] = news[:40]

    return NEWS_CACHE["items"]


@app.route("/api/news")
def api_news():
    return jsonify(fetch_news())


# ============================================================
# FOOTBALL-DATA API CONNECTION
# ============================================================

def api_get(endpoint, params=None, retries=3):

    if not FD_TOKEN:
        return None, "API token is not configured."

    for attempt in range(retries):

        try:

            response = session.get(
                FOOTBALL_DATA_URL + endpoint,
                headers={"X-Auth-Token": FD_TOKEN},
                params=params,
                timeout=(10, 22)
            )

            if response.status_code == 200:
                return response.json(), None

            if response.status_code in (401, 403):
                return None, "API token invalid or competition unavailable."

            if response.status_code == 429:
                return None, "API request limit reached. Try later."

            if response.status_code >= 500 and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue

            return None, "API returned HTTP " + str(response.status_code)

        except (requests.Timeout, requests.ConnectionError):

            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue

            return None, "Network timeout. Check internet connection."

        except requests.RequestException:
            return None, "Network/API error."

    return None, "API request failed."


def teams_for(comp):

    if comp not in COMPETITIONS:
        return [], "Invalid competition."

    data, err = api_get(
        "/competitions/" + comp + "/teams"
    )

    if not data:

        # League-specific public data fallback when Football-Data access is unavailable.
        if comp in ("ELC", "SAU1", "SCO1", "PPL", "TUR1", "EFL1", "EFL2", "ARG1", "BRA1", "NOR1", "SWE1", "KOR1", "JPN1", "ESP2", "AUS1", "FAC", "EFL_CUP", "EL", "MEX1", "CDR", "COPPA", "CDF", "MLS"):
            league = OPENFOOTBALL_COMPETITIONS[comp]
            matches = get_openfootball_matches(league, "2026-27")
            names = set()
            for match in matches:
                if match.get("team1"):
                    names.add(match["team1"])
                if match.get("team2"):
                    names.add(match["team2"])

            if not names and comp in ("SAU1", "SCO1", "PPL", "TUR1", "EFL1", "EFL2", "ARG1", "BRA1", "NOR1", "SWE1", "KOR1", "JPN1", "ESP2", "AUS1", "FAC", "EFL_CUP", "EL", "MEX1", "CDR", "COPPA", "CDF", "MLS"):
                try:
                    url = "https://site.api.espn.com/apis/site/v2/sports/soccer/" + league + "/teams"
                    response = session.get(url, params={"limit": 100}, timeout=15)
                    response.raise_for_status()
                    payload = response.json()
                    for sport in payload.get("sports", []):
                        for league_data in sport.get("leagues", []):
                            for item in league_data.get("teams", []):
                                team = item.get("team", item)
                                name = team.get("displayName") or team.get("name")
                                if name:
                                    names.add(name)
                except Exception as e:
                    print("ESPN team directory error:", comp, e)

            if names:
                base_id = {"ELC": 900000, "SAU1": 910000, "SCO1": 920000, "PPL": 930000, "TUR1": 940000, "EFL1": 950000, "EFL2": 960000, "ARG1": 970000, "BRA1": 980000, "NOR1": 990000, "SWE1": 1000000, "KOR1": 1010000, "JPN1": 1020000, "ESP2": 1030000, "AUS1": 1040000, "FAC": 1050000, "EFL_CUP": 1060000, "EL": 1070000, "MEX1": 1080000, "CDR": 1090000, "COPPA": 1100000, "CDF": 1110000, "MLS": 1120000}[comp]
                return [{"id": base_id + i, "name": name} for i, name in enumerate(sorted(names))], None

        return [], err

    teams = data.get("teams", [])
    teams.sort(key=lambda x: x.get("name", ""))

    return teams, None


@app.route("/api/teams")
def api_teams():

    teams, err = teams_for(
        request.args.get("competition", "PL").upper()
    )

    if err:
        return jsonify({
            "error": err,
            "teams": []
        }), 400

    return jsonify({
        "teams": [
            {
                "id": t.get("id"),
                "name": t.get("name")
            }
            for t in teams
            if t.get("id") and t.get("name")
        ]
    })


# ============================================================
# FOOTBALL-DATA TEAM MATCHES AND FORM
# ============================================================

def finished_for_team(team_id):

    data, err = api_get(
        "/teams/" + str(team_id) + "/matches",
        {
            "status": "FINISHED",
            "limit": 100
        }
    )

    if not data:
        return None, err

    output = []

    for match in data.get("matches", []):

        home_id = (match.get("homeTeam") or {}).get("id")
        away_id = (match.get("awayTeam") or {}).get("id")

        if home_id == int(team_id) or away_id == int(team_id):

            score = (
                (match.get("score") or {}).get("fullTime")
                or {}
            )

            if (
                score.get("home") is not None
                and score.get("away") is not None
            ):
                output.append(match)

    output.sort(key=lambda x: x.get("utcDate", ""))

    return output, None


def form_stats(team_id, limit=10, venue=None):

    matches, err = finished_for_team(team_id)

    if matches is None:
        return None, err

    if venue:

        matches = [
            m for m in matches
            if (
                ((m.get("homeTeam") or {}).get("id") == int(team_id))
                == (venue == "home")
            )
        ]

    matches = matches[-limit:]

    wins = draws = losses = goals_for = goals_against = 0

    for match in matches:

        score = (
            (match.get("score") or {}).get("fullTime")
            or {}
        )

        is_home = (
            (match.get("homeTeam") or {}).get("id")
            == int(team_id)
        )

        if is_home:
            scored = score["home"]
            conceded = score["away"]
        else:
            scored = score["away"]
            conceded = score["home"]

        goals_for += scored
        goals_against += conceded

        if scored > conceded:
            wins += 1
        elif scored == conceded:
            draws += 1
        else:
            losses += 1

    played = len(matches)

    if not played:
        return None, "No completed matches found."

    return {
        "played": played,
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "gf": goals_for,
        "ga": goals_against,
        "avg_gf": goals_for / played,
        "avg_ga": goals_against / played
    }, None


# ============================================================
# OPENFOOTBALL DATA BRIDGE
# ============================================================

def normalize_team_name(name):

    name = (name or "").lower().strip()
    name = name.replace("&", "and")
    name = re.sub(r"\b(fc|afc|cf|sc|ac|club)\b", "", name)
    name = re.sub(r"[^a-z0-9]+", "", name)

    return name


def get_openfootball_matches(league, season="2026-27"):

    key = season + "_" + league
    now = time.time()

    cached = OPENFOOTBALL_CACHE.get(key)

    if (
        cached
        and now - cached["time"] < OPENFOOTBALL_CACHE_SECONDS
    ):
        return cached["matches"]

    # ESPN public scoreboard adapter for Saudi Pro League and Scottish Premiership.
    if league in ("ksa.1", "sco.1", "por.1", "tur.1", "eng.3", "eng.4", "arg.1", "bra.1", "nor.1", "swe.1", "kor.1", "jpn.1", "esp.2", "aus.1", "eng.fa", "eng.league_cup", "uefa.europa", "mex.1", "esp.copa_del_rey", "ita.coppa_italia", "fra.coupe_de_france", "usa.1"):
        try:
            start_year = int((season or "2026-27").split("-")[0])
            if league in ("arg.1", "bra.1", "nor.1", "swe.1", "kor.1", "jpn.1", "mex.1", "usa.1"):
                date_range = str(start_year) + "0101-" + str(start_year) + "1231"
            else:
                date_range = str(start_year) + "0801-" + str(start_year + 1) + "0630"
            url = "https://site.api.espn.com/apis/site/v2/sports/soccer/" + league + "/scoreboard"
            if league in ("uefa.europa", "fra.coupe_de_france"):
                # ESPN cup scoreboards are fetched by calendar year, then filtered to the season.
                events = []
                for calendar_year in (start_year, start_year + 1):
                    response = session.get(url, params={"dates": str(calendar_year), "limit": 500}, timeout=20)
                    response.raise_for_status()
                    events.extend(response.json().get("events", []))
                season_start = str(start_year) + "-08-01"
                season_end = str(start_year + 1) + "-06-30"
                events = [event for event in events if season_start <= (event.get("date") or "")[:10] <= season_end]
            elif league == "usa.1":
                # MLS follows a calendar-year season; ESPN accepts a year value.
                response = session.get(url, params={"dates": str(start_year), "limit": 500}, timeout=20)
                response.raise_for_status()
                events = response.json().get("events", [])
            else:
                response = session.get(url, params={"dates": date_range, "limit": 500}, timeout=20)
                response.raise_for_status()
                events = response.json().get("events", [])
            converted = []
            seen_events = set()
            for event in events:
                event_id = event.get("id") or event.get("date", "") + str(event.get("name", ""))
                if event_id in seen_events:
                    continue
                seen_events.add(event_id)
                competitions = event.get("competitions") or []
                if not competitions:
                    continue
                competitors = competitions[0].get("competitors") or []
                home = next((x for x in competitors if x.get("homeAway") == "home"), {})
                away = next((x for x in competitors if x.get("homeAway") == "away"), {})
                home_team = home.get("team") or {}
                away_team = away.get("team") or {}
                home_name = home_team.get("displayName") or home_team.get("name")
                away_name = away_team.get("displayName") or away_team.get("name")
                if not home_name or not away_name:
                    continue
                is_completed = bool((competitions[0].get("status") or {}).get("type", {}).get("completed"))
                try:
                    score = [int(home.get("score")), int(away.get("score"))] if is_completed else []
                except (TypeError, ValueError):
                    score = []
                converted.append({"date": event.get("date"), "team1": home_name,
                                  "team2": away_name, "score": {"ft": score}})
            OPENFOOTBALL_CACHE[key] = {"time": now, "matches": converted}
            return converted
        except Exception as e:
            print("ESPN league feed error:", league, e)
            return []

    url = (
        OPENFOOTBALL_BASE
        + "/"
        + season
        + "/"
        + league
        + ".json"
    )

    try:

        response = session.get(url, timeout=15)
        response.raise_for_status()

        matches = response.json().get("matches", [])

        if not isinstance(matches, list):
            return []

        OPENFOOTBALL_CACHE[key] = {
            "time": now,
            "matches": matches
        }

        return matches

    except Exception as e:

        print("OpenFootball download error:", e)
        return []


def openfootball_team_history(
    team_name,
    league="en.1",
    season="2026-27"
):

    matches = get_openfootball_matches(league, season)

    results = []
    target = normalize_team_name(team_name)

    if not target:
        return results

    for match in matches:

        home = match.get("team1", "")
        away = match.get("team2", "")

        home_normal = normalize_team_name(home)
        away_normal = normalize_team_name(away)

        if target not in (home_normal, away_normal):
            continue

        score_data = match.get("score", {})

        if isinstance(score_data, dict):
            score = score_data.get("ft", [])
        else:
            score = score_data

        if not isinstance(score, list) or len(score) != 2:
            continue

        try:
            home_goals = int(score[0])
            away_goals = int(score[1])
        except (ValueError, TypeError):
            continue

        results.append({
            "date": match.get("date"),
            "home": home,
            "away": away,
            "score": [home_goals, away_goals]
        })

    return results


def openfootball_team_stats(
    team_name,
    league="en.1",
    season="2025-26"
):

    matches = openfootball_team_history(
        team_name,
        league,
        season
    )

    played = 0
    goals_for = 0
    goals_against = 0
    wins = 0
    draws = 0
    losses = 0

    target = normalize_team_name(team_name)

    for match in matches:

        home = normalize_team_name(match["home"])
        away = normalize_team_name(match["away"])

        home_goals = match["score"][0]
        away_goals = match["score"][1]

        if home == target:
            gf = home_goals
            ga = away_goals

        elif away == target:
            gf = away_goals
            ga = home_goals

        else:
            continue

        played += 1
        goals_for += gf
        goals_against += ga

        if gf > ga:
            wins += 1
        elif gf == ga:
            draws += 1
        else:
            losses += 1

    return {
        "team": team_name,
        "played": played,
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "goals_for": goals_for,
        "goals_against": goals_against,
        "average_goals": (
            round(goals_for / played, 2)
            if played else 0
        ),
        "avg_gf": goals_for / played if played else 0,
        "avg_ga": goals_against / played if played else 0
    }


def get_unified_team_stats(team_name, competition):

    league = OPENFOOTBALL_COMPETITIONS.get(competition)

    if not league:
        return None

    stats = openfootball_team_stats(
        team_name,
        league,
        "2026-27"
    )

    if stats["played"] < 5:
        return None

    return stats


# ============================================================
# OPENFOOTBALL API ENDPOINTS
# ============================================================

@app.route("/api/openfootball")
def api_openfootball():

    season = request.args.get("season", "2026-27")
    league = request.args.get("league", "en.1")

    allowed_leagues = [
        "en.1",
        "de.1",
        "es.1",
        "it.1",
        "fr.1",
        "en.2",
        "ksa.1",
        "sco.1",
        "por.1",
        "tur.1",
        "eng.3",
        "eng.4",
        "arg.1",
        "bra.1",
        "kor.1",
        "jpn.1",
        "esp.2",
        "aus.1",
        "eng.fa",
        "eng.league_cup",
        "uefa.europa",
        "mex.1",
        "esp.copa_del_rey",
        "ita.coppa_italia",
        "fra.coupe_de_france",
        "usa.1"
    ]

    if league not in allowed_leagues:
        return jsonify({
            "error": "Unsupported league."
        }), 400

    matches = get_openfootball_matches(league, season)

    if not matches:
        return jsonify({
            "error": "OpenFootball data unavailable."
        }), 502

    return jsonify({
        "source": "ESPN" if league in ("ksa.1", "sco.1", "por.1", "tur.1", "eng.3", "eng.4", "arg.1", "bra.1", "nor.1", "swe.1", "kor.1", "jpn.1", "esp.2", "aus.1", "eng.fa", "eng.league_cup", "uefa.europa", "mex.1", "esp.copa_del_rey", "ita.coppa_italia", "fra.coupe_de_france", "usa.1") else "OpenFootball",
        "league": league,
        "season": season,
        "matches": matches
    })


@app.route("/api/openfootball/stats")
def api_openfootball_stats():

    team = request.args.get("team", "Arsenal FC")
    league = request.args.get("league", "en.1")
    season = request.args.get("season", "2025-26")

    allowed_leagues = [
        "en.1",
        "de.1",
        "es.1",
        "it.1",
        "fr.1",
        "en.2",
        "ksa.1",
        "sco.1",
        "por.1",
        "tur.1",
        "eng.3",
        "eng.4",
        "arg.1",
        "bra.1",
        "kor.1",
        "jpn.1",
        "esp.2",
        "aus.1",
        "eng.fa",
        "eng.league_cup",
        "uefa.europa",
        "mex.1",
        "esp.copa_del_rey",
        "ita.coppa_italia",
        "fra.coupe_de_france",
        "usa.1"
    ]

    if league not in allowed_leagues:
        return jsonify({
            "error": "Unsupported league."
        }), 400

    stats = openfootball_team_stats(
        team,
        league,
        season
    )

    return jsonify({
        "source": "ESPN" if league in ("ksa.1", "sco.1", "por.1", "tur.1", "eng.3", "eng.4", "arg.1", "bra.1", "nor.1", "swe.1", "kor.1", "jpn.1", "esp.2", "aus.1", "eng.fa", "eng.league_cup", "uefa.europa", "mex.1", "esp.copa_del_rey", "ita.coppa_italia", "fra.coupe_de_france", "usa.1") else "OpenFootball",
        "stats": stats
    })


# ============================================================
# POISSON AI PREDICTION ENGINE
# ============================================================

def pois(lam, goals):

    if lam <= 0:
        return 1.0 if goals == 0 else 0.0

    return (
        math.exp(-lam)
        * (lam ** goals)
        / math.factorial(goals)
    )


def predict(
    home_id,
    away_id,
    competition="PL",
    home_name=None,
    away_name=None,
    use_openfootball=True
):

    if str(home_id) == str(away_id):
        return None, "Choose two different teams."

    home_fd, home_error = form_stats(home_id)
    away_fd, away_error = form_stats(away_id)

    home_of = None
    away_of = None

    if use_openfootball and home_name and away_name:

        home_of = get_unified_team_stats(
            home_name,
            competition
        )

        away_of = get_unified_team_stats(
            away_name,
            competition
        )

    if competition in ("ELC", "SAU1", "SCO1", "PPL", "TUR1", "EFL1", "EFL2", "ARG1", "BRA1", "NOR1", "SWE1", "KOR1", "JPN1", "ESP2", "AUS1", "FAC", "EFL_CUP", "EL", "MEX1", "CDR", "COPPA", "CDF", "MLS") and home_of and away_of:

        home_gf = home_of["avg_gf"]
        home_ga = home_of["avg_ga"]

    elif home_fd and home_of:

        home_gf = (
            home_fd["avg_gf"] * 0.70
            + home_of["avg_gf"] * 0.30
        )

        home_ga = (
            home_fd["avg_ga"] * 0.70
            + home_of["avg_ga"] * 0.30
        )

    elif home_fd:

        home_gf = home_fd["avg_gf"]
        home_ga = home_fd["avg_ga"]

    elif home_of:

        home_gf = home_of["avg_gf"]
        home_ga = home_of["avg_ga"]

    else:

        return None, "Home team: " + str(home_error)

    if competition in ("ELC", "SAU1", "SCO1", "PPL", "TUR1", "EFL1", "EFL2", "ARG1", "BRA1", "NOR1", "SWE1", "KOR1", "JPN1", "ESP2", "AUS1", "FAC", "EFL_CUP", "EL", "MEX1", "CDR", "COPPA", "CDF", "MLS") and away_of:

        away_gf = away_of["avg_gf"]
        away_ga = away_of["avg_ga"]

    elif away_fd and away_of:

        away_gf = (
            away_fd["avg_gf"] * 0.70
            + away_of["avg_gf"] * 0.30
        )

        away_ga = (
            away_fd["avg_ga"] * 0.70
            + away_of["avg_ga"] * 0.30
        )

    elif away_fd:

        away_gf = away_fd["avg_gf"]
        away_ga = away_fd["avg_ga"]

    elif away_of:

        away_gf = away_of["avg_gf"]
        away_ga = away_of["avg_ga"]

    else:

        return None, "Away team: " + str(away_error)

    data_sources = []

    if home_fd or away_fd:
        data_sources.append("Football-Data")

    if home_of or away_of:
        data_sources.append("League-specific results feed")

    home_xg = max(
        0.15,
        ((home_gf + away_ga) / 2) * 1.12
    )

    away_xg = max(
        0.15,
        (away_gf + home_ga) / 2
    )

    grid = [
        (
            h,
            a,
            pois(home_xg, h) * pois(away_xg, a)
        )
        for h in range(10)
        for a in range(10)
    ]

    total = sum(item[2] for item in grid) or 1

    grid = [
        (h, a, probability / total)
        for h, a, probability in grid
    ]

    result = {

        "home_xg": home_xg,
        "away_xg": away_xg,

        "home": sum(
            p for h, a, p in grid if h > a
        ),

        "draw": sum(
            p for h, a, p in grid if h == a
        ),

        "away": sum(
            p for h, a, p in grid if h < a
        ),

        "over15": sum(
            p for h, a, p in grid if h + a >= 2
        ),

        "over25": sum(
            p for h, a, p in grid if h + a >= 3
        ),

        "over35": sum(
            p for h, a, p in grid if h + a >= 4
        ),

        "btts": sum(
            p for h, a, p in grid
            if h > 0 and a > 0
        ),

        "scores": sorted(
            grid,
            key=lambda x: x[2],
            reverse=True
        )[:5],

        "home_played": (
            home_fd["played"]
            if home_fd else home_of["played"]
        ),

        "away_played": (
            away_fd["played"]
            if away_fd else away_of["played"]
        ),

        "data_sources": data_sources

    }

    return result, None


# ============================================================
# PREDICTION HISTORY
# ============================================================

def load_history():

    if not os.path.exists(HISTORY_FILE):
        return []

    try:

        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        return data if isinstance(data, list) else []

    except (OSError, ValueError):
        return []


def save_history(items):

    try:

        with open(HISTORY_FILE, "w", encoding="utf-8") as f:

            json.dump(
                items,
                f,
                indent=2,
                ensure_ascii=False
            )

        return True

    except OSError:
        return False


def save_prediction(comp, home, away, pred):

    history = load_history()

    today = datetime.now().date().isoformat()

    for item in history:

        if (
            str(item.get("home_id")) == str(home["id"])
            and str(item.get("away_id")) == str(away["id"])
            and item.get("date_saved", "")[:10] == today
        ):
            return

    history.append({

        "date_saved": datetime.now().isoformat(
            timespec="seconds"
        ),

        "competition": comp,

        "home": home["name"],
        "away": away["name"],

        "home_id": home["id"],
        "away_id": away["id"],

        "home_probability": pred["home"],
        "draw_probability": pred["draw"],
        "away_probability": pred["away"],

        "top_score": [
            pred["scores"][0][0],
            pred["scores"][0][1]
        ],

        "home_xg": pred["home_xg"],
        "away_xg": pred["away_xg"],

        "evaluated": False,
        "actual_home": None,
        "actual_away": None

    })

    save_history(history)


# ============================================================
# RENDER HELPER
# ============================================================

def render(page, **kwargs):

    base = {

        "page": page,
        "competitions": COMPETITIONS,
        "selected": "PL",
        "teams": [],

        "home_id": "",
        "away_id": "",

        "prediction": None,

        "home_name": "",
        "away_name": "",

        "error": "",
        "message": "",
        "title": "",

        "data": [],
        "rows": [],
        "headers": [],
        "results": [],

        "count": 0,

        "total": 0,
        "correct": 0,
        "rate": 0,
        "exact": 0,
        "exact_rate": 0,

        "pending": []

    }

    base.update(kwargs)

    return render_template_string(PAGE, **base)


# ============================================================
# MAIN MATCH PREDICTION
# ============================================================

@app.route("/", methods=["GET", "POST"])
def index():

    comp = request.form.get(
        "competition",
        "PL"
    ).upper()

    teams = []
    err = None
    prediction = None

    home_id = request.form.get("home_id", "")
    away_id = request.form.get("away_id", "")

    home_name = ""
    away_name = ""
    message = ""

    if request.method == "POST":

        teams, err = teams_for(comp)

        if request.form.get("action") == "predict" and not err:

            team_map = {
                str(t["id"]): t
                for t in teams
            }

            if (
                home_id not in team_map
                or away_id not in team_map
            ):

                err = "Please load teams and select both teams again."

            elif home_id == away_id:

                err = "Home and Away teams must be different."

            else:

                home_name = team_map[home_id]["name"]
                away_name = team_map[away_id]["name"]

                prediction, err = predict(
                    home_id,
                    away_id,
                    comp,
                    home_name,
                    away_name
                )

                if prediction:

                    record_search(
                        "Match Prediction",
                        COMPETITIONS.get(comp, comp)
                    )

                    record_search(
                        "Teams",
                        home_name + " vs " + away_name
                    )

                    save_prediction(
                        comp,
                        team_map[home_id],
                        team_map[away_id],
                        prediction
                    )

                    message = "Prediction completed successfully."

    return render(
        "predict",
        selected=comp,
        teams=teams,
        home_id=home_id,
        away_id=away_id,
        prediction=prediction,
        home_name=home_name,
        away_name=away_name,
        error=err,
        message=message
    )


# ============================================================
# MULTIPLE MATCH PREDICTIONS
# ============================================================

@app.route("/multiple", methods=["GET", "POST"])
def multiple():

    teams = []
    results = []
    err = None

    comp = "PL"
    count = 0

    if request.method == "POST":

        comp = request.form.get(
            "competition",
            "PL"
        ).upper()

        teams, err = teams_for(comp)

        try:

            count = max(
                1,
                min(5, int(request.form.get("count", "1")))
            )

        except ValueError:
            count = 1

        if request.form.get("run") == "yes" and not err:

            team_map = {
                str(t["id"]): t
                for t in teams
            }

            for i in range(count):

                home_id = request.form.get("home" + str(i))
                away_id = request.form.get("away" + str(i))

                if (
                    home_id not in team_map
                    or away_id not in team_map
                ):
                    err = "Invalid team selection."
                    continue

                if home_id == away_id:
                    err = "A match must have two different teams."
                    continue

                home_name = team_map[home_id]["name"]
                away_name = team_map[away_id]["name"]

                prediction, prediction_error = predict(
                    home_id,
                    away_id,
                    comp,
                    home_name,
                    away_name
                )

                if prediction:

                    record_search(
                        "Multiple Match",
                        COMPETITIONS.get(comp, comp)
                        + ": "
                        + home_name
                        + " vs "
                        + away_name
                    )

                    save_prediction(
                        comp,
                        team_map[home_id],
                        team_map[away_id],
                        prediction
                    )

                    results.append({

                        "names": home_name + " vs " + away_name,

                        "h": round(prediction["home"] * 100, 1),
                        "d": round(prediction["draw"] * 100, 1),
                        "a": round(prediction["away"] * 100, 1),

                        "xg": (
                            f'{prediction["home_xg"]:.2f}'
                            f' - {prediction["away_xg"]:.2f}'
                        ),

                        "score": (
                            f'{prediction["scores"][0][0]}'
                            f' - {prediction["scores"][0][1]}'
                        ),

                        "sources": ", ".join(
                            prediction["data_sources"]
                        )

                    })

                else:
                    err = prediction_error

    return render(
        "multiple",
        teams=teams,
        selected=comp,
        count=count,
        results=results,
        error=err
    )


# ============================================================
# TEAM FORM
# ============================================================

@app.route("/team", methods=["GET", "POST"])
def team():

    data = []
    err = None

    comp = request.form.get(
        "competition",
        "PL"
    ).upper()

    if request.method == "POST":

        teams, err = teams_for(comp)

        if not err:

            team_id = request.form.get("team1")

            team_map = {
                str(t["id"]): t
                for t in teams
            }

            if team_id not in team_map:

                err = "Please select a valid team."

            else:

                record_search(
                    "Team Form",
                    COMPETITIONS.get(comp, comp)
                    + ": "
                    + team_map[team_id]["name"]
                )

                stats, err = form_stats(team_id)

                if stats:

                    data = [

                        ("Team", team_map[team_id]["name"]),

                        ("Matches", stats["played"]),

                        (
                            "Wins / Draws / Losses",
                            f'{stats["wins"]} / {stats["draws"]} / {stats["losses"]}'
                        ),

                        (
                            "Goals For / Against",
                            f'{stats["gf"]} / {stats["ga"]}'
                        ),

                        (
                            "Average Goals For",
                            f'{stats["avg_gf"]:.2f}'
                        ),

                        (
                            "Average Goals Against",
                            f'{stats["avg_ga"]:.2f}'
                        )

                    ]

    return render(
        "team",
        selected=comp,
        data=data,
        error=err,
        title="📈 Team Recent Form"
    )


# ============================================================
# HEAD TO HEAD
# ============================================================

@app.route("/h2h", methods=["GET", "POST"])
def h2h():

    data = []
    err = None

    comp = request.form.get(
        "competition",
        "PL"
    ).upper()

    if request.method == "POST":

        teams, err = teams_for(comp)

        if not err:

            team_ids = {
                str(t["id"]): t["name"]
                for t in teams
            }

            team_a = request.form.get("team1")
            team_b = request.form.get("team2")

            if team_a not in team_ids or team_b not in team_ids:

                err = "Please select both teams."

            elif team_a == team_b:

                err = "Choose two different teams."

            else:

                record_search(
                    "Head To Head",
                    COMPETITIONS.get(comp, comp)
                    + ": "
                    + team_ids[team_a]
                    + " vs "
                    + team_ids[team_b]
                )

                matches, err = finished_for_team(team_a)

                if matches is not None:

                    matches = [
                        m for m in matches
                        if (
                            (m.get("homeTeam") or {}).get("id") == int(team_b)
                            or
                            (m.get("awayTeam") or {}).get("id") == int(team_b)
                        )
                    ]

                    matches = matches[-10:]

                    for match in reversed(matches):

                        score = (
                            (match.get("score") or {}).get("fullTime")
                            or {}
                        )

                        data.append((

                            (match.get("utcDate") or "")[:10],

                            (
                                (match.get("homeTeam") or {}).get("name", "Home")
                                + " "
                                + str(score.get("home"))
                                + " - "
                                + str(score.get("away"))
                                + " "
                                + (match.get("awayTeam") or {}).get("name", "Away")
                            )

                        ))

                    if not data:
                        err = "No recent head-to-head matches found."

                    else:
                        data = [
                            ("Recent Meetings", len(data))
                        ] + data

    return render(
        "h2h",
        selected=comp,
        data=data,
        error=err,
        title="⚔️ Head To Head"
    )


# ============================================================
# LEAGUE TABLE
# ============================================================

@app.route("/table", methods=["GET", "POST"])
def table():

    rows = []
    err = None

    comp = request.form.get("competition", "PL").upper()

    if request.method == "POST":

        data, err = api_get(
            "/competitions/" + comp + "/standings"
        )

        if data:

            record_search(
                "League Table",
                COMPETITIONS.get(comp, comp)
            )

            standings = data.get("standings", [])

            total = next(
                (
                    item for item in standings
                    if item.get("type") == "TOTAL"
                ),
                None
            )

            if total:

                for item in total.get("table", []):

                    rows.append([

                        item.get("position"),
                        item.get("team", {}).get("name"),
                        item.get("playedGames"),
                        item.get("won"),
                        item.get("draw"),
                        item.get("lost"),
                        item.get("goalsFor"),
                        item.get("goalsAgainst"),
                        item.get("goalDifference"),
                        item.get("points")

                    ])

            else:
                err = "No league table available."

    return render(
        "table",
        selected=comp,
        title="🏆 League Table",
        headers=[
            "Pos", "Team", "P", "W", "D",
            "L", "GF", "GA", "GD", "Pts"
        ],
        rows=rows,
        error=err
    )


# ============================================================
# FINISHED MATCHES
# ============================================================

@app.route("/finished", methods=["GET", "POST"])
def finished():

    rows = []
    err = None

    comp = request.form.get("competition", "PL").upper()

    if request.method == "POST":

        data, err = api_get(
            "/competitions/" + comp + "/matches",
            {
                "status": "FINISHED",
                "limit": 30
            }
        )

        if data:

            record_search(
                "Finished Matches",
                COMPETITIONS.get(comp, comp)
            )

            for match in data.get("matches", []):

                score = (
                    (match.get("score") or {}).get("fullTime")
                    or {}
                )

                rows.append([

                    (match.get("utcDate") or "")[:10],

                    (match.get("homeTeam") or {}).get("name", "Home"),

                    (
                        str(score.get("home", "-"))
                        + " - "
                        + str(score.get("away", "-"))
                    ),

                    (match.get("awayTeam") or {}).get("name", "Away")

                ])

        elif comp in ("ELC", "SAU1", "SCO1", "PPL", "TUR1", "EFL1", "EFL2", "ARG1", "BRA1", "NOR1", "SWE1", "KOR1", "JPN1", "ESP2", "AUS1", "FAC", "EFL_CUP", "EL", "MEX1", "CDR", "COPPA", "CDF", "MLS"):
            league = OPENFOOTBALL_COMPETITIONS.get(comp)
            matches = get_openfootball_matches(league, "2026-27") if league else []
            for match in matches:
                score_data = match.get("score", {})
                score = score_data.get("ft", []) if isinstance(score_data, dict) else score_data
                if isinstance(score, list) and len(score) == 2:
                    rows.append([(match.get("date") or "")[:10], match.get("team1", "Home"),
                                 str(score[0]) + " - " + str(score[1]), match.get("team2", "Away")])
            if not rows:
                err = "No completed matches available from the league data source yet."

    return render(
        "finished",
        selected=comp,
        title="📋 Finished Matches",
        headers=["Date", "Home", "Score", "Away"],
        rows=rows,
        error=err
    )


# ============================================================
# ESPN LIVE SCORES
# ============================================================

@app.route("/live")
def live():
    return render("live")


@app.route("/api/live")
def api_live():

    url = (
        "https://site.api.espn.com/apis/site/v2/"
        "sports/soccer/all/scoreboard"
    )

    try:

        response = requests.get(url, timeout=15)
        response.raise_for_status()

        payload = response.json()
        matches = []

        for event in payload.get("events", []):

            competitions = event.get("competitions", [])

            if not competitions:
                continue

            competition = competitions[0]
            competitors = competition.get("competitors", [])

            home = next(
                (
                    item for item in competitors
                    if item.get("homeAway") == "home"
                ),
                {}
            )

            away = next(
                (
                    item for item in competitors
                    if item.get("homeAway") == "away"
                ),
                {}
            )

            status = (
                (competition.get("status") or {}).get("type")
                or {}
            )

            matches.append({

                "league": (
                    (event.get("season") or {}).get("name")
                    or "Football"
                ),

                "home": (
                    (home.get("team") or {}).get("displayName")
                    or "Home"
                ),

                "away": (
                    (away.get("team") or {}).get("displayName")
                    or "Away"
                ),

                "home_score": home.get("score", "-"),
                "away_score": away.get("score", "-"),

                "status": (
                    status.get("shortDetail")
                    or status.get("detail")
                    or "Scheduled"
                ),

                "state": status.get("state", "pre")

            })

        return jsonify({
            "matches": matches
        })

    except (requests.RequestException, ValueError):

        return jsonify({
            "error": "Unable to load ESPN scores right now.",
            "matches": []
        }), 502


# ============================================================
# PREDICTION HISTORY PAGE
# ============================================================

@app.route("/history")
def history():

    rows = []

    for item in load_history()[-50:]:

        score = item.get("top_score") or ["?", "?"]

        rows.append([

            item.get("date_saved", "")[:16],

            item.get("home", "") + " vs " + item.get("away", ""),

            "Evaluated" if item.get("evaluated") else "Pending",

            str(score[0]) + "-" + str(score[1])

        ])

    return render(
        "history",
        rows=rows
    )


# ============================================================
# ACCURACY TRACKER
# ============================================================

@app.route("/accuracy", methods=["GET", "POST"])
def accuracy():

    items = load_history()
    err = None

    if request.method == "POST":

        try:

            index = int(request.form.get("index"))

            actual_home = int(request.form.get("actual_home"))
            actual_away = int(request.form.get("actual_away"))

            if (
                actual_home < 0
                or actual_away < 0
                or index < 0
                or index >= len(items)
                or items[index].get("evaluated")
            ):
                raise ValueError

            items[index]["evaluated"] = True
            items[index]["actual_home"] = actual_home
            items[index]["actual_away"] = actual_away

            save_history(items)

        except (ValueError, TypeError):
            err = "Invalid evaluation data."

    evaluated = [
        item for item in items
        if item.get("evaluated")
    ]

    correct = 0
    exact = 0

    for item in evaluated:

        actual_home = item.get("actual_home")
        actual_away = item.get("actual_away")

        probabilities = [

            item.get("home_probability", 0),
            item.get("draw_probability", 0),
            item.get("away_probability", 0)

        ]

        predicted = probabilities.index(max(probabilities))

        actual = (
            0 if actual_home > actual_away
            else 1 if actual_home == actual_away
            else 2
        )

        if predicted == actual:
            correct += 1

        top = item.get("top_score") or []

        if (
            len(top) == 2
            and top[0] == actual_home
            and top[1] == actual_away
        ):
            exact += 1

    total = len(evaluated)

    pending = [
        (i, item)
        for i, item in enumerate(items)
        if not item.get("evaluated")
    ]

    return render(

        "accuracy",

        total=total,

        correct=f"{correct}/{total}" if total else "0/0",

        rate=round(correct / total * 100, 1) if total else 0,

        exact=f"{exact}/{total}" if total else "0/0",

        exact_rate=round(exact / total * 100, 1) if total else 0,

        pending=pending,

        error=err

    )


# ============================================================
# APPLICATION START
# ============================================================

init_analytics()

if __name__ == "__main__":

    port = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False
    )
