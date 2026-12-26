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

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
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

# API credentials (replace with newly rotated keys after testing)
FD_TOKEN = os.getenv("FD_TOKEN", "").strip()
API_FOOTBALL_KEY = os.getenv("API_FOOTBALL_KEY", "").strip()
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

# Competitions represented by synthetic local IDs must never be sent to Football-Data.
FOOTBALL_DATA_COMPETITIONS = {"PL", "PD", "BL1", "SA", "FL1", "CL"}


def is_local_team_id(team_id):
    try:
        value = int(team_id)
    except (TypeError, ValueError):
        return True
    return value >= 800000


def openfootball_standings_rows(comp, season="2026-27"):
    league = OPENFOOTBALL_COMPETITIONS.get(comp)
    if not league:
        return []

    if league in ESPN_ADAPTED_LEAGUES:
        direct_rows = get_espn_standings_rows(league)
        if direct_rows:
            return direct_rows

    matches = get_openfootball_matches(league, season)
    table = {}

    for match in matches:
        score_data = match.get("score", {})
        score = score_data.get("ft", []) if isinstance(score_data, dict) else score_data
        if not isinstance(score, list) or len(score) != 2:
            continue
        try:
            hg, ag = int(score[0]), int(score[1])
        except (TypeError, ValueError):
            continue

        home = (match.get("team1") or "").strip()
        away = (match.get("team2") or "").strip()
        if not home or not away:
            continue

        for name in (home, away):
            if name not in table:
                table[name] = {"p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "pts": 0}

        table[home]["p"] += 1
        table[away]["p"] += 1
        table[home]["gf"] += hg
        table[home]["ga"] += ag
        table[away]["gf"] += ag
        table[away]["ga"] += hg

        if hg > ag:
            table[home]["w"] += 1
            table[away]["l"] += 1
            table[home]["pts"] += 3
        elif hg < ag:
            table[away]["w"] += 1
            table[home]["l"] += 1
            table[away]["pts"] += 3
        else:
            table[home]["d"] += 1
            table[away]["d"] += 1
            table[home]["pts"] += 1
            table[away]["pts"] += 1

    ordered = sorted(
        table.items(),
        key=lambda item: (item[1]["pts"], item[1]["gf"] - item[1]["ga"], item[1]["gf"]),
        reverse=True
    )
    logo_by_name = get_competition_logo_map(comp)
    return [
        [i, name, v["p"], v["w"], v["d"], v["l"], v["gf"], v["ga"],
         v["gf"] - v["ga"], v["pts"], logo_by_name.get(normalize_team_name(name), "")]
        for i, (name, v) in enumerate(ordered, 1)
    ]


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

NEWS_CACHE_SECONDS = 180
NEWS_MAX_AGE_SECONDS = 7 * 24 * 60 * 60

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
    ),
    # Sports Mole publishes previews, team news and predictions. Its feed is
    # used for headlines/excerpts and links only; full articles are not copied.
    "Sports Mole": "https://www.sportsmole.co.uk/football/rss.xml"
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



.club-logo{width:28px;height:28px;object-fit:contain;vertical-align:middle;flex:0 0 28px}
.club-logo-small{width:24px;height:24px;object-fit:contain;vertical-align:middle;margin-right:8px}
.team-select-row{display:flex;align-items:center;gap:9px;margin:6px 0 12px}
.team-select-row select{flex:1;min-width:0;margin:0}
.team-select-row img{width:32px;height:32px;object-fit:contain;flex:0 0 32px}
.prediction-teams{display:flex;justify-content:center;align-items:center;gap:12px;flex-wrap:wrap;margin:8px 0 14px;font-weight:900}
.prediction-team{display:flex;align-items:center;gap:7px}
.prediction-team img{width:34px;height:34px;object-fit:contain}
.table-team{display:flex;align-items:center;gap:8px;min-width:145px}
.table-team img{width:27px;height:27px;object-fit:contain;flex:0 0 27px}

.fixture-controls{display:grid;grid-template-columns:repeat(3,1fr);gap:7px;margin:14px 0}
.fixture-filter{margin:0;padding:11px 5px;background:#142746;color:#d9eaff;border:1px solid #35547c;font-size:13px}
.fixture-filter.active{background:linear-gradient(100deg,#087cff,#00c8ff);color:#001326}
.fixture-day{margin:20px 0 8px;color:#69e4ff;font-weight:900;font-size:14px;border-bottom:1px solid #29466e;padding-bottom:8px}
.fixture-league{margin:13px 0 7px;padding:10px 12px;background:#142746;border-radius:9px;color:#f7bd32;font-weight:900;font-size:13px}
.fixture-match{display:grid;grid-template-columns:minmax(0,1fr) 62px minmax(0,1fr);gap:7px;align-items:center;padding:13px 8px;border-bottom:1px solid #223b5e}
.fixture-team{display:flex;align-items:center;gap:8px;min-width:0;font-size:13px;font-weight:700}
.fixture-team.away{justify-content:flex-end;text-align:right}
.fixture-team img{width:29px;height:29px;object-fit:contain;flex:0 0 29px}
.fixture-team span{overflow-wrap:anywhere}
.fixture-time{text-align:center;font-size:13px;font-weight:900;color:#dceaff}
.fixture-status{display:block;color:#91a9c9;font-size:10px;font-weight:500;margin-top:4px}
.fixture-empty{padding:18px 8px;color:#9fb2d0;text-align:center;font-size:13px}
@media(max-width:520px){.fixture-match{grid-template-columns:minmax(0,1fr) 55px minmax(0,1fr);gap:3px}.fixture-team{font-size:12px;gap:5px}.fixture-team img{width:25px;height:25px;flex-basis:25px}}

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
<a href="/fixtures">📅 Fixtures</a>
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
<div class="team-select-row">
<img id="homeTeamLogo" src="" alt="" onerror="this.style.visibility='hidden'">
<select name="home_id" id="homeTeamSelect">
{% for t in teams %}
<option value="{{t.id}}" data-logo="{{t.logo|default('', true)}}" {% if home_id|string==t.id|string %}selected{% endif %}>{{t.name}}</option>
{% endfor %}
</select>
</div>

<label>✈️ Away Team</label>
<div class="team-select-row">
<img id="awayTeamLogo" src="" alt="" onerror="this.style.visibility='hidden'">
<select name="away_id" id="awayTeamSelect">
{% for t in teams %}
<option value="{{t.id}}" data-logo="{{t.logo|default('', true)}}" {% if away_id|string==t.id|string %}selected{% endif %}>{{t.name}}</option>
{% endfor %}
</select>
</div>

<script>
(function(){
 function syncClubLogo(selectId, imageId){
  var select=document.getElementById(selectId), image=document.getElementById(imageId);
  if(!select||!image)return;
  function update(){var option=select.options[select.selectedIndex];var url=option?option.getAttribute('data-logo'):'';image.src=url||'';image.style.visibility=url?'visible':'hidden';}
  select.addEventListener('change',update);update();
 }
 syncClubLogo('homeTeamSelect','homeTeamLogo');
 syncClubLogo('awayTeamSelect','awayTeamLogo');
})();
</script>
<button name="action" value="predict">ANALYZE MATCH ⚡</button>
{% endif %}
</form>

{% if prediction %}
<div class="result">
<div class="prediction-teams">
<div class="prediction-team">{% if home_logo %}<img src="{{home_logo}}" alt="">{% endif %}<span>{{home_name}}</span></div>
<span>vs</span>
<div class="prediction-team">{% if away_logo %}<img src="{{away_logo}}" alt="">{% endif %}<span>{{away_name}}</span></div>
</div>

<div class="big">
{{'%.2f'|format(prediction.home_xg)}} - {{'%.2f'|format(prediction.away_xg)}}
<div class="small">EXPECTED GOALS (xG)</div>
</div>

<div class="notice">
<b>Prediction Confidence: {{prediction.confidence.label}}</b>
 · Model confidence score: {{prediction.confidence.score}}/100
<br><span class="small">Based on probability separation, available match history and data sources. This is not a guarantee.</span>
</div>

<div class="notice">
<h3>🧠 Sports Mole Match Intelligence</h3>
<p>{{prediction.sports_mole_context.status}}</p>
{% if prediction.sports_mole_context['items'] %}
{% for article in prediction.sports_mole_context['items'] %}
<div class="row"><b>{{article.title}}</b></div>
{% if article.description %}<p class="small">{{article.description}}</p>{% endif %}
<div class="small">{{article.categories|join(' · ') if article.categories else 'Football news'}} · {{article.published}}</div>
<a href="{{article.link}}" target="_blank" rel="noopener noreferrer">Read Sports Mole source →</a>
{% endfor %}
{% else %}
<p class="small">No matching Sports Mole feed item was found. The statistical prediction continues using available match data.</p>
{% endif %}
<p class="small">{{prediction.sports_mole_context.disclaimer}}</p>
<p class="small"><b>Decision rule:</b> SFAI calculates its own probabilities from match data. Sports Mole reports are evidence for review, not copied predictions; unconfirmed injury or lineup claims do not automatically alter probabilities.</p>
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

<h3>🧮 Handicap</h3>
{% for label,values in prediction.handicap.items() %}
<div class="row"><span>{{label}} — win</span><b>{{'%.1f'|format(values.win*100)}}%</b></div>
{% if values.push > 0 %}<div class="row"><span>{{label}} — push/refund</span><b>{{'%.1f'|format(values.push*100)}}%</b></div>{% endif %}
{% endfor %}

<h3>🔀 Double Chance</h3>
{% for label,value in prediction.double_chance.items() %}
<div class="row"><span>{{label}}</span><b>{{'%.1f'|format(value*100)}}%</b></div>
{% endfor %}

<h3>🔀 Double Chance + Both Teams To Score</h3>
{% for label,value in prediction.double_chance_btts.items() %}
<div class="row"><span>{{label}}</span><b>{{'%.1f'|format(value*100)}}%</b></div>
{% endfor %}

<h3>🚩 Corners · 🟨 Cards · 🎯 Total Shots</h3>
{% for market_key,market in prediction.extra_markets.items() %}
<div class="notice">
<b>{{market.label}}</b> — estimated mean: {{market.mean}}
{% for line,value in market.lines.items() %}
<div class="row"><span>{{line}}</span><b>{{'%.1f'|format(value*100)}}%</b></div>
{% endfor %}
<div class="small">{{market.basis}}. Not verified team-specific statistics.</div>
</div>
{% endfor %}

<h3>🎯 Most Likely Scores</h3>
{% for h,a,p in prediction.scores %}
<div class="row">
<span>{{h}} - {{a}}</span>
<b>{{'%.2f'|format(p*100)}}%</b>
</div>
{% endfor %}

<h3>📈 Recent Team Analysis (last 10 completed matches)</h3>
<div class="notice">
<b>{{home_name}}</b>:
{% if prediction.home_analysis %}
Form {{prediction.home_analysis.form}} · {{prediction.home_analysis.points_per_game}} points/game ·
GF {{prediction.home_analysis.avg_gf}} · GA {{prediction.home_analysis.avg_ga}} ·
BTTS {{prediction.home_analysis.btts_rate}}% · Over 2.5 {{prediction.home_analysis.over25_rate}}% ·
Clean sheets {{prediction.home_analysis.clean_sheets}}
{% else %}
Recent match analysis unavailable; season averages are used where available.
{% endif %}
<br><br>
<b>{{away_name}}</b>:
{% if prediction.away_analysis %}
Form {{prediction.away_analysis.form}} · {{prediction.away_analysis.points_per_game}} points/game ·
GF {{prediction.away_analysis.avg_gf}} · GA {{prediction.away_analysis.avg_ga}} ·
BTTS {{prediction.away_analysis.btts_rate}}% · Over 2.5 {{prediction.away_analysis.over25_rate}}% ·
Clean sheets {{prediction.away_analysis.clean_sheets}}
{% else %}
Recent match analysis unavailable; season averages are used where available.
{% endif %}
<br><br>
Form sample: {{prediction.home_played}} home-team matches, {{prediction.away_played}} away-team matches.
<br>Data Sources: {{prediction.data_sources|join(', ')}}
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
<tr>
{% for cell in row %}
{% if page == "table" and loop.index0 == 1 %}
<td><div class="table-team">{% if row|length > 10 and row[10] %}<img src="{{row[10]}}" alt="" loading="lazy" onerror="this.style.display='none'">{% endif %}<span>{{cell}}</span></div></td>
{% elif not (page == "table" and loop.index0 > 9) %}
<td>{{cell}}</td>
{% endif %}
{% endfor %}
</tr>
{% endfor %}
</tbody>
</table>
</div>
{% endif %}
</div>

{% elif page == "fixtures" %}

<div class="card">
<h2>📅 Upcoming Matches</h2>

<div class="fixture-controls">
<button type="button" class="fixture-filter" data-range="today" onclick="setFixtureRange('today',this)">Today</button>
<button type="button" class="fixture-filter" data-range="tomorrow" onclick="setFixtureRange('tomorrow',this)">Tomorrow</button>
<button type="button" class="fixture-filter active" data-range="7" onclick="setFixtureRange('7',this)">Next 7 Days</button>
</div>
<label for="fixtureLeague">Competition</label>
<select id="fixtureLeague" onchange="renderFixtures()"><option value="all">All Competitions</option></select>
<div id="fixtureStatus" class="loading">Loading upcoming matches...</div>
<div id="fixtureList"></div>
<button type="button" onclick="loadFixtures(true)">🔄 REFRESH FIXTURES</button>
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
<div class="row"><span>1X2 Brier Score</span><b>{% if brier_score is not none %}{{brier_score}} (lower is better){% else %}Not enough evaluated data{% endif %}</b></div>
<h3>Goal Market Evaluation</h3>
{% for label,values in market_rates.items() %}
<div class="row"><span>{{label}}</span><b>{{values[0]}}/{{values[1]}}{% if values[1] %} ({{values[2]}}%){% endif %}</b></div>
{% endfor %}
<h3>Confidence Performance</h3>
{% if confidence_stats %}
{% for label,values in confidence_stats.items() %}
<div class="row"><span>{{label}}</span><b>{{values[0]}}/{{values[1]}} correct 1X2</b></div>
{% endfor %}
{% else %}<p class="small">Confidence performance will appear after predictions are evaluated.</p>{% endif %}

<h3>Automatic Result Check</h3>
<form method="post"><button name="action" value="auto_check">CHECK VERIFIED COMPLETED RESULTS</button></form>
<p class="small">Only unique exact team matches with a result date after the saved prediction date are auto-evaluated. Same-day predictions remain manual to avoid false scoring.</p>
<h3>Evaluate Prediction Manually</h3>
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
let fixtureData=[];
let fixtureRange='7';
function setFixtureRange(range,button){
    fixtureRange=range;
    document.querySelectorAll('.fixture-filter').forEach(x=>x.classList.remove('active'));
    if(button) button.classList.add('active');
    renderFixtures();
}
function fixtureDateKey(value){
    const d=new Date(value);
    return isNaN(d.getTime())?'':d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
}
function fixtureDayLabel(value){
    const d=new Date(value);
    return d.toLocaleDateString(undefined,{weekday:'long',day:'numeric',month:'long'});
}
function fixtureClock(value){
    const d=new Date(value);
    return isNaN(d.getTime())?'TBD':d.toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'});
}
function safeFixtureText(v){return String(v||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function renderFixtures(){
    const target=document.getElementById('fixtureList');
    if(!target)return;
    const select=document.getElementById('fixtureLeague');
    const league=select?select.value:'all';
    const now=new Date(); now.setHours(0,0,0,0);
    const end=new Date(now); end.setDate(end.getDate()+(fixtureRange==='today'?0:fixtureRange==='tomorrow'?1:6));
    const chosen=fixtureData.filter(m=>{
        const d=new Date(m.date); if(isNaN(d.getTime()))return false;
        const day=new Date(d);day.setHours(0,0,0,0);
        return day>=now&&day<=end&&(league==='all'||m.league===league);
    }).sort((a,b)=>new Date(a.date)-new Date(b.date));
    if(!chosen.length){target.innerHTML='<div class="fixture-empty">No upcoming matches found for this period. Try Next 7 Days or refresh.</div>';return;}
    let html='',lastDay='',lastLeague='';
    chosen.forEach(m=>{
        const day=fixtureDateKey(m.date);
        if(day!==lastDay){html+='<div class="fixture-day">'+safeFixtureText(fixtureDayLabel(m.date))+'</div>';lastDay=day;lastLeague='';}
        if(m.league!==lastLeague){html+='<div class="fixture-league">🏆 '+safeFixtureText(m.league)+'</div>';lastLeague=m.league;}
        const homeLogo=m.home_logo||'';const awayLogo=m.away_logo||'';
        const homeImg=homeLogo?'<img src="'+safeFixtureText(homeLogo)+'" alt="">':'<span>⚽</span>';
        const awayImg=awayLogo?'<img src="'+safeFixtureText(awayLogo)+'" alt="">':'<span>⚽</span>';
        html+='<div class="fixture-match"><div class="fixture-team">'+homeImg+'<span>'+safeFixtureText(m.home)+'</span></div><div class="fixture-time">'+safeFixtureText(fixtureClock(m.date))+'<small class="fixture-status">'+safeFixtureText(m.status||'Scheduled')+'</small></div><div class="fixture-team away"><span>'+safeFixtureText(m.away)+'</span>'+awayImg+'</div></div>';
    });
    target.innerHTML=html;
}
async function loadFixtures(force){
    const status=document.getElementById('fixtureStatus');if(!status)return;
    status.textContent='Loading upcoming matches...';
    try{
        const response=await fetch('/api/fixtures'+(force?'?refresh=1':''));
        const data=await response.json();
        if(!response.ok)throw new Error(data.error||'Fixture service unavailable');
        fixtureData=data.matches||[];
        const select=document.getElementById('fixtureLeague');
        if(select){
            const current=select.value||'all';
            const leagues=[...new Set(fixtureData.map(m=>m.league).filter(Boolean))].sort();
            select.innerHTML='<option value="all">All Competitions</option>'+leagues.map(x=>'<option value="'+safeFixtureText(x)+'">'+safeFixtureText(x)+'</option>').join('');
            select.value=leagues.includes(current)?current:'all';
        }
        status.textContent=fixtureData.length ? (fixtureData.length+' matches found') : 'No fixtures available for this period. Try refreshing later.';
        renderFixtures();
    }catch(e){status.textContent='Unable to load fixtures right now. Please refresh.';document.getElementById('fixtureList').innerHTML='<div class="fixture-empty">'+safeFixtureText(e.message)+'</div>';}
}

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
        const response=await fetch("/api/news?refresh="+Date.now(),{cache:"no-store"});
        if(!response.ok) throw new Error("News request failed: "+response.status);
        const articles=await response.json();

        box.innerHTML="";

        if(!articles.length){
            status.textContent="No football news available right now.";
            return;
        }

        status.textContent="Latest football news • Updated automatically";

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
if(document.getElementById('fixtureList')){loadFixtures(false);setInterval(()=>loadFixtures(false),300000);}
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


def _news_timestamp(value):
    """Convert RSS/Atom publication dates to UTC epoch seconds."""
    if not value:
        return 0
    value = clean_news_text(value)
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return 0


def classify_match_news(article):
    """Classify only what the published headline/excerpt explicitly says."""
    text = (article.get("title", "") + " " + article.get("description", "")).lower()
    categories = []
    rules = {
        "Injury news": ("injury", "injured", "injury blow", "fitness test", "ruled out", "hamstring", "knee injury", "ankle injury", "muscle injury"),
        "Suspension news": ("suspended", "suspension", "ban", "red card", "yellow-card ban"),
        "Predicted lineups": ("predicted lineup", "predicted line-up", "predicted xi", "starting lineup", "starting line-up", "team news", "lineup"),
        "Match previews": ("preview", "match preview", "prediction", "predicted score", "team news", "kick-off"),
        "Team form / match reports": ("match report", "form", "unbeaten", "winless", "victory", "defeat", "draw", "last match"),
        "Tactical analysis": ("tactical", "formation", "pressing", "counter-attack", "counterattack", "possession", "strategy", "analysis")
    }
    for label, words in rules.items():
        if any(word in text for word in words):
            categories.append(label)
    return categories


def _team_text_key(value):
    value = (value or "").lower()
    value = re.sub(r"\b(fc|afc|cf|sc|club)\b", " ", value)
    return re.sub(r"[^a-z0-9]+", "", value)


def get_sports_mole_match_context(home_name, away_name, limit=8):
    """Return recent Sports Mole evidence mentioning either selected team.

    This is supporting context only. It deliberately does not turn an
    unverified RSS headline into a confirmed injury or change model odds.
    """
    home_key = _team_text_key(home_name)
    away_key = _team_text_key(away_name)
    matches = []
    for article in fetch_news():
        if article.get("source") != "Sports Mole":
            continue
        searchable = _team_text_key(article.get("title", "") + " " + article.get("description", ""))
        # Team names are matched conservatively; very short names are skipped.
        home_hit = len(home_key) >= 5 and home_key in searchable
        away_hit = len(away_key) >= 5 and away_key in searchable
        if not (home_hit or away_hit):
            continue
        item = dict(article)
        item["categories"] = classify_match_news(article)
        item["matched_teams"] = [name for name, hit in ((home_name, home_hit), (away_name, away_hit)) if hit]
        matches.append(item)
    matches.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
    return {
        "available": bool(matches),
        "items": matches[:limit],
        "status": "Recent Sports Mole articles matched to the selected teams." if matches else "No recent Sports Mole article could be matched to these teams.",
        "disclaimer": "Headlines and short RSS excerpts are supporting context, not confirmation. Verify injuries, suspensions and lineups with official club or competition sources."
    }


def fetch_news(force=False):
    """Fetch fresh RSS/Atom stories, discard expired items and sort by real date."""
    now = time.time()
    if (not force and NEWS_CACHE["items"]
            and now - NEWS_CACHE["time"] < NEWS_CACHE_SECONDS):
        return NEWS_CACHE["items"]

    news = []
    seen = set()
    successful_sources = 0

    for source, feed_url in NEWS_FEEDS.items():
        try:
            response = session.get(
                feed_url, timeout=(5, 12),
                headers={"Cache-Control": "no-cache", "Pragma": "no-cache",
                         "User-Agent": "SUPER-FOOTBALL-AI/1.0"}
            )
            response.raise_for_status()
            root = ET.fromstring(response.content)
            successful_sources += 1

            for item in root.iter():
                tag_name = item.tag.rsplit("}", 1)[-1].lower()
                if tag_name not in ("item", "entry"):
                    continue

                title = link = description = published = ""
                for child in item:
                    tag = child.tag.rsplit("}", 1)[-1].lower()
                    if tag == "title":
                        title = clean_news_text("".join(child.itertext()))
                    elif tag == "link":
                        link = child.attrib.get("href", "") or (child.text or "").strip()
                        if not link:
                            for rel in child:
                                if rel.attrib.get("href"):
                                    link = rel.attrib["href"]
                                    break
                    elif tag in ("description", "summary", "content", "encoded"):
                        text_value = " ".join(child.itertext())
                        if text_value and len(clean_news_text(text_value)) > len(description):
                            description = clean_news_text(text_value)
                    elif tag in ("pubdate", "published", "updated", "date", "issued"):
                        candidate = clean_news_text("".join(child.itertext()))
                        # Prefer updated time when the publisher supplies it.
                        if candidate and (not published or tag in ("updated", "pubdate", "published")):
                            published = candidate

                if not title or not link or not link.startswith("http"):
                    continue

                timestamp = _news_timestamp(published)
                # Unknown dates and stories older than seven days are excluded.
                if not timestamp or now - timestamp > NEWS_MAX_AGE_SECONDS or timestamp > now + 86400:
                    continue

                canonical = link.split("#", 1)[0].rstrip("/")
                dedupe_key = re.sub(r"[^a-z0-9]", "", title.lower())
                if canonical in seen or dedupe_key in seen:
                    continue
                seen.add(canonical)
                seen.add(dedupe_key)

                news.append({
                    "title": title,
                    "link": link,
                    "description": description[:400],
                    "source": source,
                    "published": published,
                    "timestamp": timestamp,
                    "image": get_news_image(item)
                })

        except Exception as e:
            print("NEWS ERROR:", source, e)

    news.sort(key=lambda item: item["timestamp"], reverse=True)

    # Replace the old list only after at least one feed has responded.
    # This avoids wiping the cache during a temporary network outage.
    if successful_sources:
        NEWS_CACHE["time"] = now
        NEWS_CACHE["items"] = news[:40]
    else:
        # Never keep displaying stale headlines indefinitely during an outage.
        NEWS_CACHE["items"] = [
            item for item in NEWS_CACHE["items"]
            if now - item.get("timestamp", 0) <= NEWS_MAX_AGE_SECONDS
        ][:40]
        NEWS_CACHE["time"] = now

    return NEWS_CACHE["items"]


@app.route("/api/news")
def api_news():
    force = request.args.get("refresh") is not None
    response = jsonify(fetch_news(force=force))
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    return response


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

            return None, "API returned HTTP " + str(response.status_code) + ": " + str(response.text)[:500]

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

    # Competitions served by ESPN receive local IDs in the UI. Their real
    # ESPN team IDs are resolved separately when match history is requested.
    data, err = (None, None)
    if comp in FOOTBALL_DATA_COMPETITIONS:
        data, err = api_get(
            "/competitions/" + comp + "/teams"
        )

    if data:
        teams = data.get("teams", [])
        for team in teams:
            team["logo"] = team.get("crest") or team.get("logo") or ""
        teams.sort(key=lambda x: x.get("name", ""))
        return teams, None

    if comp in OPENFOOTBALL_COMPETITIONS:
        league = OPENFOOTBALL_COMPETITIONS[comp]

        # Fetch ESPN's team directory directly, not via a season-wide
        # scoreboard range (ESPN returns HTTP 400 for those long ranges).
        names = []
        if league in ESPN_ADAPTED_LEAGUES:
            espn_teams = get_espn_team_directory(league)
            names = [item["name"] for item in espn_teams if item.get("name")]

        # Static OpenFootball competitions can derive their team list from
        # the fixture file if Football-Data is unavailable.
        if not names and league not in ESPN_ADAPTED_LEAGUES:
            matches = get_openfootball_matches(league, "2026-27")
            name_set = set()
            for match in matches:
                if match.get("team1"):
                    name_set.add(match["team1"])
                if match.get("team2"):
                    name_set.add(match["team2"])
            names = sorted(name_set)

        if names:
            base_id = {
                "PL": 800000, "BL1": 810000, "PD": 820000,
                "SA": 830000, "FL1": 840000, "ELC": 900000,
                "SAU1": 910000, "SCO1": 920000, "PPL": 930000,
                "TUR1": 940000, "EFL1": 950000, "EFL2": 960000,
                "ARG1": 970000, "BRA1": 980000, "NOR1": 990000,
                "SWE1": 1000000, "KOR1": 1010000, "JPN1": 1020000,
                "ESP2": 1030000, "AUS1": 1040000, "FAC": 1050000,
                "EFL_CUP": 1060000, "EL": 1070000, "MEX1": 1080000,
                "CDR": 1090000, "COPPA": 1100000, "CDF": 1110000,
                "MLS": 1120000
            }.get(comp, 1130000)
            names = sorted(set(names), key=str.casefold)
            logo_by_name = get_competition_logo_map(comp)
            return [
                {"id": base_id + i, "name": name,
                 "logo": logo_by_name.get(normalize_team_name(name), "")}
                for i, name in enumerate(names)
            ], None

    return [], err or "Team directory is temporarily unavailable."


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
                "name": t.get("name"),
                "logo": t.get("logo") or t.get("crest") or ""
            }
            for t in teams
            if t.get("id") and t.get("name")
        ]
    })


# ============================================================
# FOOTBALL-DATA TEAM MATCHES AND FORM
# ============================================================

def finished_for_team(team_id):

    if is_local_team_id(team_id):
        return None, "Local team ID: use league-specific match history."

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


def form_stats(team_id, limit=10, venue=None, team_name=None, competition=None):

    if is_local_team_id(team_id):
        league = OPENFOOTBALL_COMPETITIONS.get(competition)
        if not team_name or not league:
            return None, "Local team history requires its team name and competition."

        local_matches = openfootball_team_history(
            team_name, league, "2026-27"
        )
        target = normalize_team_name(team_name)
        if venue:
            local_matches = [
                m for m in local_matches
                if (
                    (normalize_team_name(m["home"]) == target)
                    == (venue == "home")
                )
            ]
        local_matches = local_matches[-limit:]

        wins = draws = losses = goals_for = goals_against = 0
        for match in local_matches:
            home_goals, away_goals = match["score"]
            if normalize_team_name(match["home"]) == target:
                scored, conceded = home_goals, away_goals
            else:
                scored, conceded = away_goals, home_goals
            goals_for += scored
            goals_against += conceded
            if scored > conceded:
                wins += 1
            elif scored == conceded:
                draws += 1
            else:
                losses += 1

        played = len(local_matches)
        if not played:
            return None, "No completed matches found for " + team_name + "."

        return {
            "played": played, "wins": wins, "draws": draws,
            "losses": losses, "gf": goals_for, "ga": goals_against,
            "avg_gf": goals_for / played,
            "avg_ga": goals_against / played
        }, None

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



# ============================================================
# ESPN TEAM DIRECTORY, TEAM SCHEDULES AND STANDINGS
# ============================================================

ESPN_ADAPTED_LEAGUES = {
    "ksa.1", "sco.1", "por.1", "tur.1", "eng.3", "eng.4",
    "arg.1", "bra.1", "nor.1", "swe.1", "kor.1", "jpn.1",
    "esp.2", "aus.1", "eng.fa", "eng.league_cup", "uefa.europa",
    "mex.1", "esp.copa_del_rey", "ita.coppa_italia",
    "fra.coupe_de_france", "usa.1"
}
# ESPN team directories used only as a logo fallback when the primary
# Football-Data.org response or OpenFootball fixture feed has no crest.
ESPN_LOGO_LEAGUES = {
    "PL": "eng.1", "BL1": "ger.1", "PD": "esp.1",
    "SA": "ita.1", "FL1": "fra.1", "CL": "uefa.champions",
    "DED": "ned.1"
}

# ESPN competition IDs used for official standings when Football-Data.org
# does not cover a competition. Keep these separate from logo-only mappings.
ESPN_STANDINGS_LEAGUES = {
    "PL": "eng.1", "PD": "esp.1", "BL1": "ger.1", "SA": "ita.1",
    "FL1": "fra.1", "CL": "uefa.champions", "DED": "ned.1",
    "ELC": "eng.2", "SAU1": "ksa.1", "SCO1": "sco.1",
    "PPL": "por.1", "TUR1": "tur.1", "EFL1": "eng.3",
    "EFL2": "eng.4", "ARG1": "arg.1", "BRA1": "bra.1",
    "NOR1": "nor.1", "SWE1": "swe.1", "KOR1": "kor.1",
    "JPN1": "jpn.1", "ESP2": "esp.2", "AUS1": "aus.1",
    "FAC": "eng.fa", "EFL_CUP": "eng.league_cup",
    "EL": "uefa.europa", "MEX1": "mex.1",
    "CDR": "esp.copa_del_rey", "COPPA": "ita.coppa_italia",
    "CDF": "fra.coupe_de_france", "MLS": "usa.1"
}

ESPN_API_BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/"
ESPN_TEAM_DIRECTORY_CACHE = {}
ESPN_TEAM_SCHEDULE_CACHE = {}
ESPN_TEAM_CACHE_SECONDS = 1800

# Independent no-key community data source; coverage is league-dependent.
OPENLIGADB_BASE = "https://api.openligadb.de"
OPENLIGADB_COMPETITIONS = {"PL": "pl", "BL1": "bl1", "CL": "cl", "EL": "el", "DED": "ded"}
OPENLIGADB_CACHE = {}
OPENLIGADB_CACHE_SECONDS = 1800

# FotMob public web-data endpoints (unofficial; no API token).
# These endpoints can change or rate-limit requests, so every call is optional
# and the app always falls back to its other providers.
FOTMOB_BASE = "https://www.fotmob.com/api/data"
FOTMOB_SEARCH_CACHE = {}
FOTMOB_TEAM_CACHE = {}
FOTMOB_CACHE_SECONDS = 1800


def get_espn_team_directory(league):
    """Return ESPN's real team IDs and names for one league."""
    now = time.time()
    cached = ESPN_TEAM_DIRECTORY_CACHE.get(league)
    if cached and now - cached["time"] < ESPN_TEAM_CACHE_SECONDS:
        return cached["teams"]

    url = ESPN_API_BASE + league + "/teams"
    try:
        response = session.get(url, params={"limit": 100}, timeout=18)
        response.raise_for_status()
        payload = response.json()
        found = {}

        def add_team(item):
            if not isinstance(item, dict):
                return
            team = item.get("team") if isinstance(item.get("team"), dict) else item
            team_id = team.get("id")
            name = (team.get("displayName") or team.get("name")
                    or team.get("shortDisplayName"))
            if team_id is not None and name:
                logos = team.get("logos") or []
                logo = team.get("logo") or ""
                if not logo and logos and isinstance(logos[0], dict):
                    logo = logos[0].get("href") or logos[0].get("url") or ""
                found[str(team_id)] = {
                    "id": str(team_id),
                    "name": str(name).strip(),
                    "logo": str(logo or "")
                }

        def walk_team_collections(node):
            if isinstance(node, dict):
                if isinstance(node.get("team"), dict):
                    add_team(node)
                elif node.get("id") is not None and (
                    node.get("displayName") or node.get("name") or node.get("shortDisplayName")
                ):
                    add_team(node)
                for value in node.values():
                    if isinstance(value, (dict, list)):
                        walk_team_collections(value)
            elif isinstance(node, list):
                for value in node:
                    walk_team_collections(value)

        walk_team_collections(payload)

        teams = sorted(found.values(), key=lambda x: x["name"].casefold())
        ESPN_TEAM_DIRECTORY_CACHE[league] = {
            "time": now,
            "teams": teams
        }
        return teams

    except Exception as e:
        print("ESPN team directory error:", league, e)
        return []


def get_competition_logo_map(comp):
    league = ESPN_LOGO_LEAGUES.get(comp) or OPENFOOTBALL_COMPETITIONS.get(comp)
    if not league:
        return {}
    return {
        normalize_team_name(team.get("name")): team.get("logo", "")
        for team in get_espn_team_directory(league)
        if team.get("name") and team.get("logo")
    }


def espn_find_team(league, team_name):
    target = normalize_team_name(team_name)
    teams = get_espn_team_directory(league)
    for team in teams:
        if normalize_team_name(team["name"]) == target:
            return team

    # A cautious fallback for small ESPN naming variants.
    if target:
        for team in teams:
            candidate = normalize_team_name(team["name"])
            if candidate and (candidate in target or target in candidate):
                return team
    return None


def parse_espn_finished_events(payload):
    """Extract completed soccer events from ESPN scoreboard or team-schedule JSON."""
    output = []
    seen = set()

    def collect_events(node):
        if isinstance(node, dict):
            # Event objects can be inside events, items, content, or nested league wrappers.
            if isinstance(node.get("competitions"), list):
                yield node
            for key, value in node.items():
                if isinstance(value, (dict, list)):
                    yield from collect_events(value)
        elif isinstance(node, list):
            for value in node:
                yield from collect_events(value)

    for event in collect_events(payload):
        competitions = event.get("competitions") or []
        if not competitions:
            continue

        competition = competitions[0]
        competitors = competition.get("competitors") or []
        home = next((x for x in competitors if x.get("homeAway") == "home"), {})
        away = next((x for x in competitors if x.get("homeAway") == "away"), {})
        home_team = home.get("team") or {}
        away_team = away.get("team") or {}
        home_name = home_team.get("displayName") or home_team.get("name") or home_team.get("shortDisplayName")
        away_name = away_team.get("displayName") or away_team.get("name") or away_team.get("shortDisplayName")
        if not home_name or not away_name:
            continue

        status_container = competition.get("status") or event.get("status") or {}
        status = status_container.get("type") or status_container
        completed = bool(status.get("completed")) or status.get("state") == "post"
        if not completed:
            continue

        try:
            home_goals = int(home.get("score"))
            away_goals = int(away.get("score"))
        except (TypeError, ValueError):
            continue

        event_id = str(event.get("id") or "")
        key = event_id or (
            str(event.get("date") or "") + "|" +
            normalize_team_name(home_name) + "|" +
            normalize_team_name(away_name)
        )
        if key in seen:
            continue
        seen.add(key)

        output.append({
            "date": event.get("date") or "",
            "team1": home_name,
            "team2": away_name,
            "score": {"ft": [home_goals, away_goals]},
            "event_id": event_id
        })

    return output


def get_espn_team_history(team_name, league, season="2026-27"):
    """Fetch a team's completed matches from ESPN using its real ESPN ID."""
    cache_key = league + "|" + normalize_team_name(team_name) + "|" + str(season)
    now = time.time()
    cached = ESPN_TEAM_SCHEDULE_CACHE.get(cache_key)
    if cached and now - cached["time"] < ESPN_TEAM_CACHE_SECONDS:
        return cached["matches"]

    team = espn_find_team(league, team_name)
    if not team:
        print("ESPN team ID not found:", league, team_name)
        return []

    target = normalize_team_name(team_name)
    schedule_url = (
        ESPN_API_BASE + league + "/teams/" + str(team["id"]) + "/schedule"
    )
    matches = []

    # ESPN team schedules vary by league: try default, explicit season, then regular-season type.
    schedule_attempts = [
        {},
        {"season": str(season).split("-")[0]},
        {"season": str(season).split("-")[0], "seasontype": 2},
        {"season": str(season).split("-")[0], "seasontype": 3},
    ]
    for params in schedule_attempts:
        try:
            response = session.get(schedule_url, params=params, timeout=(8, 18))
            response.raise_for_status()
            parsed = parse_espn_finished_events(response.json())
            if parsed:
                matches = parsed
                break
        except Exception as e:
            print("ESPN team schedule attempt error:", league, team_name, params, str(e)[:180])

    # Last-resort fallback: default scoreboard is known to work. Do not use
    # a whole-season YYYYMMDD-YYYYMMDD range; ESPN rejects that for this league.
    if not matches:
        try:
            scoreboard_url = ESPN_API_BASE + league + "/scoreboard"
            response = session.get(scoreboard_url, timeout=18)
            response.raise_for_status()
            matches = parse_espn_finished_events(response.json())
        except Exception as e:
            print("ESPN default scoreboard fallback error:", league, e)

    def same_team(candidate):
        candidate = normalize_team_name(candidate)
        return bool(candidate and target and (
            candidate == target or candidate in target or target in candidate
        ))

    matches = [
        m for m in matches
        if same_team(m["team1"]) or same_team(m["team2"])
    ]
    matches.sort(key=lambda x: x.get("date", ""))
    ESPN_TEAM_SCHEDULE_CACHE[cache_key] = {
        "time": now,
        "matches": matches
    }
    return matches


def get_espn_league_matches(league, season="2026-27"):
    """Build a league results set from cached per-team ESPN schedules."""
    combined = {}
    for team in get_espn_team_directory(league):
        for match in get_espn_team_history(team["name"], league, season):
            key = (
                match.get("event_id")
                or (match.get("date", "") + "|" + match["team1"] + "|" + match["team2"])
            )
            combined[key] = match
    matches = list(combined.values())
    matches.sort(key=lambda x: x.get("date", ""))
    return matches


def get_espn_standings_rows(league):
    """Read ESPN's official table order and normalize soccer statistics."""
    url = "https://site.api.espn.com/apis/v2/sports/soccer/" + league + "/standings"
    try:
        response = session.get(url, timeout=(6, 15))
        response.raise_for_status()
        payload = response.json()
    except Exception as e:
        print("ESPN standings endpoint error:", league, e)
        return []

    entries = []
    def find_entries(node):
        if isinstance(node, dict):
            standings = node.get("standings")
            if isinstance(standings, dict) and isinstance(standings.get("entries"), list):
                entries.extend(standings["entries"])
            elif isinstance(standings, list):
                for block in standings:
                    if isinstance(block, dict) and isinstance(block.get("entries"), list):
                        entries.extend(block["entries"])
            if isinstance(node.get("entries"), list):
                entries.extend(node["entries"])
            for value in node.values():
                if isinstance(value, (dict, list)):
                    find_entries(value)
        elif isinstance(node, list):
            for value in node:
                find_entries(value)
    find_entries(payload)

    # Keep the first occurrence of each club; ESPN's first table block is
    # normally the overall standings, while later blocks may be subgroups.
    unique_entries, seen = [], set()
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        team = entry.get("team") or {}
        team_id = str(team.get("id") or team.get("displayName") or team.get("name") or "")
        if not team_id or team_id in seen:
            continue
        seen.add(team_id)
        unique_entries.append(entry)

    def stat_map(entry):
        raw = entry.get("stats") or []
        if isinstance(raw, dict):
            raw = raw.get("stats") or []
        result = {}
        if isinstance(raw, list):
            for stat in raw:
                if not isinstance(stat, dict):
                    continue
                key = str(stat.get("name") or stat.get("abbreviation") or "").lower().replace("_", "")
                value = stat.get("value")
                if value is None or value == "":
                    value = stat.get("displayValue")
                if key:
                    result[key] = value
        return result

    def number(stats, aliases, default=0):
        for key in aliases:
            value = stats.get(key)
            if value is None or value == "":
                continue
            try:
                return int(float(str(value).replace(",", "")))
            except (TypeError, ValueError):
                continue
        return default

    rows = []
    for source_index, entry in enumerate(unique_entries, 1):
        team = entry.get("team") or {}
        name = team.get("displayName") or team.get("name")
        if not name:
            continue
        stats = stat_map(entry)
        played = number(stats, ("gamesplayed", "played", "matchesplayed", "gp"))
        wins = number(stats, ("wins", "win", "won", "w"))
        draws = number(stats, ("ties", "draws", "draw", "d"))
        losses = number(stats, ("losses", "loss", "lost", "l"))
        goals_for = number(stats, ("pointsfor", "goalsfor", "gf", "for"))
        goals_against = number(stats, ("pointsagainst", "goalsagainst", "ga", "against"))
        if not played:
            played = wins + draws + losses
        goal_difference = number(stats, ("pointdifferential", "goaldifference", "differential", "gd"), goals_for - goals_against)
        points = number(stats, ("points", "totalpoints", "pts"), wins * 3 + draws)

        # Prefer ESPN's supplied rank/position. If absent, retain its official
        # table order instead of re-ranking with an incomplete tie-break rule.
        official_rank = number(stats, ("rank", "position", "standing"), 0)
        if not official_rank:
            try:
                official_rank = int(entry.get("rank") or entry.get("position") or source_index)
            except (TypeError, ValueError):
                official_rank = source_index

        logos = team.get("logos") or []
        logo = team.get("logo") or ""
        if not logo and logos and isinstance(logos[0], dict):
            logo = logos[0].get("href") or logos[0].get("url") or ""
        rows.append([official_rank, name, played, wins, draws, losses,
                     goals_for, goals_against, goal_difference, points, logo])

    # Do not sort by our own approximation: preserve the provider's rank/order.
    rows.sort(key=lambda row: row[0])
    return rows



def get_openfootball_matches(league, season="2026-27"):

    key = season + "_" + league
    now = time.time()

    cached = OPENFOOTBALL_CACHE.get(key)

    if (
        cached
        and now - cached["time"] < OPENFOOTBALL_CACHE_SECONDS
    ):
        return cached["matches"]

    # ESPN-backed leagues use each team's schedule endpoint. The broad
    # YYYYMMDD-YYYYMMDD scoreboard query is rejected by ESPN for many leagues.
    if league in ESPN_ADAPTED_LEAGUES:
        matches = get_espn_league_matches(league, season)
        OPENFOOTBALL_CACHE[key] = {
            "time": now,
            "matches": matches
        }
        return matches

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


OPENLIGADB_LEAGUE_DIRECTORY = {"time": 0, "items": []}


def _openligadb_resolve_league_code(competition, season_year):
    """Resolve a no-key OpenLigaDB competition shortcut from its public directory."""
    known = OPENLIGADB_COMPETITIONS.get(competition)
    if known:
        return known
    now = time.time()
    directory = OPENLIGADB_LEAGUE_DIRECTORY
    if not directory["items"] or now - directory["time"] > 86400:
        try:
            response = session.get(
                OPENLIGADB_BASE + "/getavailableleagues",
                timeout=(7, 14)
            )
            response.raise_for_status()
            data = response.json()
            directory["items"] = data if isinstance(data, list) else []
            directory["time"] = now
        except Exception as exc:
            print("OpenLigaDB league directory unavailable:", str(exc)[:140])
            return None

    aliases = {
        "PD": ("la liga", "primera division"),
        "SA": ("serie a",),
        "FL1": ("ligue 1",),
        "PPL": ("primeira liga", "liga portugal"),
        "SCO1": ("premiership", "scottish premiership"),
        "TUR1": ("super lig", "süper lig"),
        "EFL1": ("league one",),
        "EFL2": ("league two",),
        "BRA1": ("serie a", "brasileirao"),
        "NOR1": ("eliteserien",),
        "SWE1": ("allsvenskan",),
        "JPN1": ("j1 league",),
        "MLS": ("major league soccer", "mls"),
        "MEX1": ("liga mx",)
    }
    wanted = aliases.get(competition, ())
    for item in directory["items"]:
        if not isinstance(item, dict):
            continue
        name = str(item.get("leagueName") or item.get("name") or "").casefold()
        shortcut = item.get("leagueShortcut") or item.get("shortcut")
        year = item.get("leagueSeason") or item.get("season")
        try:
            year_ok = not year or int(str(year)[:4]) in (
                int(season_year), int(season_year) + 1
            )
        except (TypeError, ValueError):
            year_ok = True
        if shortcut and year_ok and any(alias in name for alias in wanted):
            return str(shortcut)
    return None


def get_openligadb_matches(competition, season="2026-27"):
    """Fetch normalized completed matches from the independent OpenLigaDB API."""
    try:
        season_year = int(str(season).split("-")[0])
    except (TypeError, ValueError):
        season_year = datetime.now().year
    league_code = _openligadb_resolve_league_code(competition, season_year)
    if not league_code:
        return []
    try:
        start_year = int(str(season).split("-")[0])
    except (TypeError, ValueError):
        start_year = datetime.now().year
    cache_key = league_code + "|" + str(start_year)
    now = time.time()
    cached = OPENLIGADB_CACHE.get(cache_key)
    if cached and now - cached["time"] < OPENLIGADB_CACHE_SECONDS:
        return cached["matches"]
    url = OPENLIGADB_BASE + "/getmatchdata/" + league_code + "/" + str(start_year)
    try:
        response = session.get(url, timeout=(7, 15))
        if response.status_code == 404:
            return []
        response.raise_for_status()
        payload = response.json()
        normalized = []
        for item in payload if isinstance(payload, list) else []:
            t1 = item.get("team1") or {}
            t2 = item.get("team2") or {}
            home = t1.get("teamName") or t1.get("name")
            away = t2.get("teamName") or t2.get("name")
            results = item.get("matchResults") or []
            final = next((r for r in results if r.get("resultTypeID") == 2), None)
            if final is None and results:
                final = sorted(results, key=lambda r: (r.get("resultOrderID") or 0, r.get("resultTypeID") or 0), reverse=True)[0]
            if not home or not away or not final:
                continue
            try:
                hg, ag = int(final.get("pointsTeam1")), int(final.get("pointsTeam2"))
            except (TypeError, ValueError):
                continue
            normalized.append({"date": item.get("matchDateTimeUTC") or item.get("matchDateTime") or "", "team1": home, "team2": away, "score": {"ft": [hg, ag]}, "source": "OpenLigaDB"})
        normalized.sort(key=lambda m: m.get("date") or "")
        OPENLIGADB_CACHE[cache_key] = {"time": now, "matches": normalized}
        return normalized
    except (requests.RequestException, ValueError, TypeError) as exc:
        print("OpenLigaDB fallback unavailable:", competition, str(exc)[:160])
        return []



def _walk_json_dicts(node):
    """Yield nested dictionaries without assuming a provider's JSON layout."""
    if isinstance(node, dict):
        yield node
        for value in node.values():
            if isinstance(value, (dict, list)):
                yield from _walk_json_dicts(value)
    elif isinstance(node, list):
        for value in node:
            if isinstance(value, (dict, list)):
                yield from _walk_json_dicts(value)


def _fotmob_find_team_id(team_name):
    """Resolve a FotMob team ID through its public search suggestions."""
    target = normalize_team_name(team_name)
    if not target:
        return None

    cached = FOTMOB_SEARCH_CACHE.get(target)
    now = time.time()
    if cached and now - cached["time"] < FOTMOB_CACHE_SECONDS:
        return cached.get("team_id")

    try:
        response = session.get(
            FOTMOB_BASE + "/search/suggest",
            params={"term": team_name, "lang": "en"},
            headers={"Referer": "https://www.fotmob.com/"},
            timeout=(7, 14)
        )
        response.raise_for_status()
        payload = response.json()
        candidates = []

        for item in _walk_json_dicts(payload):
            item_type = str(item.get("type") or item.get("entityType") or "").lower()
            item_name = item.get("name") or item.get("title")
            item_id = item.get("id")
            if item_name and item_id is not None:
                # Search suggestions may omit type in some response versions.
                if item_type in ("team", "teams", "club") or (
                    not item_type and normalize_team_name(item_name) == target
                ):
                    candidates.append((str(item_name), str(item_id), item_type))

        exact = next(
            (item for item in candidates
             if normalize_team_name(item[0]) == target),
            None
        )
        if exact is None:
            exact = next(
                (item for item in candidates
                 if normalize_team_name(item[0]) in target
                 or target in normalize_team_name(item[0])),
                None
            )

        team_id = exact[1] if exact else None
        FOTMOB_SEARCH_CACHE[target] = {"time": now, "team_id": team_id}
        return team_id

    except Exception as exc:
        print("FotMob team search unavailable:", team_name, str(exc)[:160])
        return None


def _fotmob_extract_finished_matches(payload, team_name):
    """Normalize completed team fixtures from FotMob's changing JSON shapes."""
    target = normalize_team_name(team_name)
    output = []
    seen = set()

    for item in _walk_json_dicts(payload):
        home_obj = item.get("home") or item.get("homeTeam") or {}
        away_obj = item.get("away") or item.get("awayTeam") or {}

        home_name = (
            home_obj.get("name") if isinstance(home_obj, dict) else home_obj
        ) or item.get("homeName")
        away_name = (
            away_obj.get("name") if isinstance(away_obj, dict) else away_obj
        ) or item.get("awayName")

        if not home_name or not away_name:
            continue
        if target not in (
            normalize_team_name(home_name), normalize_team_name(away_name)
        ):
            continue

        status = item.get("status") or {}
        if not isinstance(status, dict):
            status = {"reason": str(status)}
        reason = status.get("reason") or {}
        if not isinstance(reason, dict):
            reason = {"short": str(reason)}
        status_text = " ".join([
            str(status.get("finished") or ""),
            str(status.get("reason") or ""),
            str(reason.get("short") or ""),
            str(reason.get("long") or ""),
            str(item.get("statusText") or "")
        ]).lower()

        finished = (
            status.get("finished") is True
            or item.get("finished") is True
            or any(word in status_text for word in (
                "finished", "full time", "full-time", "after penalties",
                "after extra time", "ft"
            ))
        )
        if not finished:
            continue

        def get_score(team_obj, direct_keys):
            if isinstance(team_obj, dict):
                for key in ("score", "goals"):
                    value = team_obj.get(key)
                    if value is not None:
                        try:
                            return int(value)
                        except (TypeError, ValueError):
                            pass
            for key in direct_keys:
                value = item.get(key)
                if value is not None:
                    try:
                        return int(value)
                    except (TypeError, ValueError):
                        pass
            return None

        home_goals = get_score(home_obj, ("homeScore", "homeGoals"))
        away_goals = get_score(away_obj, ("awayScore", "awayGoals"))

        if home_goals is None or away_goals is None:
            score_text = (
                item.get("scoreStr")
                or status.get("scoreStr")
                or item.get("score")
                or ""
            )
            match = re.search(r"(\\d+)\\s*[-:]\\s*(\\d+)", str(score_text))
            if match:
                home_goals, away_goals = int(match.group(1)), int(match.group(2))

        if home_goals is None or away_goals is None:
            continue

        date_value = (
            status.get("utcTime")
            or item.get("utcTime")
            or item.get("date")
            or item.get("kickoff")
            or ""
        )
        if isinstance(date_value, (int, float)):
            date_value = datetime.utcfromtimestamp(
                date_value / 1000 if date_value > 100000000000 else date_value
            ).isoformat()

        key = (
            str(date_value)[:10],
            normalize_team_name(home_name),
            normalize_team_name(away_name)
        )
        if key in seen:
            continue
        seen.add(key)
        output.append({
            "date": str(date_value),
            "team1": str(home_name),
            "team2": str(away_name),
            "score": {"ft": [home_goals, away_goals]},
            "source": "FotMob"
        })

    output.sort(key=lambda row: row.get("date") or "")
    return output


def get_fotmob_team_history(team_name):
    """Fetch a team's recent completed matches from FotMob without an API key."""
    cache_key = normalize_team_name(team_name)
    now = time.time()
    cached = FOTMOB_TEAM_CACHE.get(cache_key)
    if cached and now - cached["time"] < FOTMOB_CACHE_SECONDS:
        return cached["matches"]

    team_id = _fotmob_find_team_id(team_name)
    if not team_id:
        FOTMOB_TEAM_CACHE[cache_key] = {"time": now, "matches": []}
        return []

    try:
        response = session.get(
            FOTMOB_BASE + "/teams",
            params={
                "id": team_id,
                "tab": "fixtures",
                "type": "team",
                "timeZone": "UTC"
            },
            headers={"Referer": "https://www.fotmob.com/"},
            timeout=(8, 18)
        )
        response.raise_for_status()
        matches = _fotmob_extract_finished_matches(response.json(), team_name)
        FOTMOB_TEAM_CACHE[cache_key] = {"time": now, "matches": matches}
        return matches
    except Exception as exc:
        print("FotMob team history unavailable:", team_name, str(exc)[:180])
        FOTMOB_TEAM_CACHE[cache_key] = {"time": now, "matches": []}
        return []


def _normalized_history_from_matches(matches, team_name, source_name="Unknown"):
    target = normalize_team_name(team_name)
    output = []
    if not target:
        return output
    for match in matches or []:
        home, away = match.get("team1") or "", match.get("team2") or ""
        if target not in (normalize_team_name(home), normalize_team_name(away)):
            continue
        raw = match.get("score", {})
        score = raw.get("ft", []) if isinstance(raw, dict) else raw
        if not isinstance(score, list) or len(score) != 2:
            continue
        try:
            hg, ag = int(score[0]), int(score[1])
        except (TypeError, ValueError):
            continue
        output.append({"date": match.get("date") or "", "home": home, "away": away, "score": [hg, ag], "source": match.get("source") or source_name})
    return output


def _merge_match_history(*groups):
    merged = {}
    for group in groups:
        for match in group or []:
            key = (str(match.get("date", ""))[:10], normalize_team_name(match.get("home")), normalize_team_name(match.get("away")))
            if key[1] and key[2]:
                merged.setdefault(key, match)
    rows = list(merged.values())
    rows.sort(key=lambda m: m.get("date") or "")
    return rows


def team_recent_analysis(team_name, competition, limit=10):
    """Recent form and goal-market rates calculated from completed match scores."""
    league = OPENFOOTBALL_COMPETITIONS.get(competition)
    if not league or not team_name:
        return None
    recent = openfootball_team_history(team_name, league, "2026-27")[-limit:]
    if not recent:
        return None
    target = normalize_team_name(team_name)
    w = d = l = gf = ga = clean = failed = btts = over25 = points = 0
    form, sources = [], set()
    for match in recent:
        hg, ag = match["score"]
        scored, conceded = (hg, ag) if normalize_team_name(match["home"]) == target else (ag, hg)
        gf += scored; ga += conceded
        clean += int(conceded == 0); failed += int(scored == 0)
        btts += int(scored > 0 and conceded > 0); over25 += int(scored + conceded >= 3)
        sources.add(match.get("source") or "League results")
        if scored > conceded:
            w += 1; points += 3; form.append("W")
        elif scored == conceded:
            d += 1; points += 1; form.append("D")
        else:
            l += 1; form.append("L")
    n=len(recent)
    return {"played":n,"wins":w,"draws":d,"losses":l,"goals_for":gf,"goals_against":ga,
            "avg_gf":round(gf/n,2),"avg_ga":round(ga/n,2),"points_per_game":round(points/n,2),
            "clean_sheets":clean,"failed_to_score":failed,"btts_rate":round(100*btts/n,1),
            "over25_rate":round(100*over25/n,1),"form":"".join(form),"sources":sorted(sources)}


def openfootball_team_history(team_name, league="en.1", season="2026-27"):
    """Use the league's main feed, then independent free providers as fallback."""
    competition = next((c for c, mapped in OPENFOOTBALL_COMPETITIONS.items() if mapped == league), None)
    if league in ESPN_ADAPTED_LEAGUES:
        primary = _normalized_history_from_matches(get_espn_team_history(team_name, league, season), team_name, "ESPN")
    else:
        primary = _normalized_history_from_matches(get_openfootball_matches(league, season), team_name, "OpenFootball")

    extras = []
    # Bypass ESPN adapter and try the public OpenFootball JSON directly if ESPN has no history.
    if not primary and league in ESPN_ADAPTED_LEAGUES:
        raw_url = OPENFOOTBALL_BASE + "/" + str(season) + "/" + str(league) + ".json"
        try:
            response = session.get(raw_url, timeout=(7, 15))
            response.raise_for_status()
            payload = response.json()
            raw_matches = payload.get("matches", []) if isinstance(payload, dict) else []
            extras.append(_normalized_history_from_matches(raw_matches, team_name, "OpenFootball"))
        except (requests.RequestException, ValueError, TypeError) as exc:
            print("OpenFootball secondary source unavailable:", league, str(exc)[:160])

    if competition:
        extras.append(_normalized_history_from_matches(
            get_openligadb_matches(competition, season), team_name, "OpenLigaDB"
        ))

    # FotMob is an additional keyless source. Its public web endpoints are
    # unofficial, so failures are isolated and never stop the prediction flow.
    extras.append(_normalized_history_from_matches(
        get_fotmob_team_history(team_name), team_name, "FotMob"
    ))

    return _merge_match_history(primary, *extras)


def openfootball_team_stats(
    team_name,
    league="en.1",
    season="2026-27"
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

    if stats["played"] < 1:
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
        "nor.1",
        "swe.1",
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
        "nor.1",
        "swe.1",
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


def calculate_prediction_confidence(prediction):
    """Conservative confidence label; not a guarantee or win probability."""
    probs = [
        float(prediction.get("home", 0) or 0),
        float(prediction.get("draw", 0) or 0),
        float(prediction.get("away", 0) or 0)
    ]
    probs.sort(reverse=True)
    top = probs[0] if probs else 0.0
    margin = (probs[0] - probs[1]) if len(probs) > 1 else 0.0
    home_n = int(prediction.get("home_played", 0) or 0)
    away_n = int(prediction.get("away_played", 0) or 0)
    source_count = len(set(prediction.get("data_sources", []) or []))
    min_sample = min(home_n, away_n)

    # HIGH is deliberately difficult to earn: sufficient history, more than
    # one source, and a clear 1X2 favourite are all required.
    if min_sample >= 12 and source_count >= 2 and top >= 0.50 and margin >= 0.15:
        label = "HIGH"
    elif min_sample >= 5 and top >= 0.40 and margin >= 0.07:
        label = "MEDIUM"
    else:
        label = "LOW"

    score = round(min(100, max(0, (top * 55) + (margin * 180) + min(min_sample, 20) * 1.1 + min(source_count, 3) * 3)))
    return {"label": label, "score": score, "sample": min_sample,
            "sources": source_count, "top_probability": round(top, 4),
            "margin": round(margin, 4)}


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

    if is_local_team_id(home_id):
        home_fd, home_error = None, "No verified match history found from ESPN, OpenFootball, OpenLigaDB or FotMob."
    else:
        home_fd, home_error = form_stats(home_id)

    if is_local_team_id(away_id):
        away_fd, away_error = None, "No verified match history found from ESPN, OpenFootball, OpenLigaDB or FotMob."
    else:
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

    if competition in tuple(OPENFOOTBALL_COMPETITIONS.keys()) and home_of and away_of:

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

    if competition in tuple(OPENFOOTBALL_COMPETITIONS.keys()) and away_of:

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

    home_analysis = team_recent_analysis(home_name, competition, 10) if home_name else None
    away_analysis = team_recent_analysis(away_name, competition, 10) if away_name else None

    data_sources = []

    if home_fd or away_fd:
        data_sources.append("Football-Data")

    if home_of or away_of:
        data_sources.append("League-specific results feed")

    for analysis in (home_analysis, away_analysis):
        if analysis:
            for source_name in analysis.get("sources", []):
                if source_name not in data_sources:
                    data_sources.append(source_name)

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

        "data_sources": data_sources,
        "home_analysis": home_analysis,
        "away_analysis": away_analysis,
        "sports_mole_context": get_sports_mole_match_context(home_name, away_name) if home_name and away_name else {"available": False, "items": [], "status": "Team names unavailable.", "disclaimer": ""}

    }

    # --------------------------------------------------------
    # ADDITIONAL MARKETS: derived from the same normalized
    # Poisson score grid. These probabilities are mathematical
    # model outputs, not bookmaker odds or guaranteed outcomes.
    # --------------------------------------------------------
    p_home = result["home"]
    p_draw = result["draw"]
    p_away = result["away"]
    p_btts = result["btts"]

    result["double_chance"] = {
        "1X": p_home + p_draw,
        "12": p_home + p_away,
        "X2": p_draw + p_away
    }
    result["double_chance_btts"] = {
        "1X + BTTS": sum(p for h, a, p in grid if h >= a and h > 0 and a > 0),
        "12 + BTTS": sum(p for h, a, p in grid if h != a and h > 0 and a > 0),
        "X2 + BTTS": sum(p for h, a, p in grid if h <= a and h > 0 and a > 0)
    }

    # Asian handicap examples: home -1.0 includes a push at exactly
    # one-goal win; away +1.0 includes a push at exactly one-goal loss.
    result["handicap"] = {
        "Home -0.5": {"win": sum(p for h, a, p in grid if h > a), "push": 0.0},
        "Home -1.0": {"win": sum(p for h, a, p in grid if h >= a + 2), "push": sum(p for h, a, p in grid if h == a + 1)},
        "Away +1.0": {"win": sum(p for h, a, p in grid if a >= h), "push": sum(p for h, a, p in grid if h == a + 1)},
        "Away +0.5": {"win": sum(p for h, a, p in grid if a >= h), "push": 0.0}
    }

    # Corners/cards/shots are NOT available consistently in the current
    # free match-history feeds. Show transparent league-neutral baseline
    # estimates rather than pretending these are verified team statistics.
    # Poisson totals are illustrative and clearly marked as baseline-only.
    def market_over_probability(mean, line):
        cutoff = int(math.floor(line)) + 1
        return min(1.0, max(0.0, 1.0 - sum(pois(mean, k) for k in range(cutoff))))

    # Baseline means are deliberately labelled provisional until actual
    # per-team event statistics are returned by a supported data source.
    corner_mean = 9.5
    card_mean = 4.2
    shot_mean = 24.0
    result["extra_markets"] = {
        "corners": {"label": "Total Corners", "mean": corner_mean, "basis": "League-neutral baseline estimate", "lines": {"Over 8.5": market_over_probability(corner_mean, 8.5), "Over 9.5": market_over_probability(corner_mean, 9.5), "Over 10.5": market_over_probability(corner_mean, 10.5)}},
        "cards": {"label": "Total Cards", "mean": card_mean, "basis": "League-neutral baseline estimate", "lines": {"Over 3.5": market_over_probability(card_mean, 3.5), "Over 4.5": market_over_probability(card_mean, 4.5), "Over 5.5": market_over_probability(card_mean, 5.5)}},
        "shots": {"label": "Total Shots", "mean": shot_mean, "basis": "League-neutral baseline estimate", "lines": {"Over 21.5": market_over_probability(shot_mean, 21.5), "Over 23.5": market_over_probability(shot_mean, 23.5), "Over 25.5": market_over_probability(shot_mean, 25.5)}}
    }

    result["confidence"] = calculate_prediction_confidence(result)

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
        "over15_probability": pred.get("over15"),
        "over25_probability": pred.get("over25"),
        "over35_probability": pred.get("over35"),
        "btts_probability": pred.get("btts"),
        "confidence": pred.get("confidence", {"label": "LOW", "score": 0}),
        "model_version": "poisson-self-eval-v1",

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


def get_verified_results_for_prediction(item):
    """Return normalized completed results from existing providers for one saved prediction."""
    comp = str(item.get("competition", "")).upper()
    results = []

    # Football-Data.org: official competition match results when this app has access.
    if comp in FOOTBALL_DATA_COMPETITIONS:
        data, err = api_get("/competitions/" + comp + "/matches", {"status": "FINISHED", "limit": 100})
        if data:
            for match in data.get("matches", []):
                score = (match.get("score") or {}).get("fullTime") or {}
                try:
                    hg, ag = int(score.get("home")), int(score.get("away"))
                except (TypeError, ValueError):
                    continue
                results.append({
                    "date": match.get("utcDate") or "",
                    "team1": (match.get("homeTeam") or {}).get("name", ""),
                    "team2": (match.get("awayTeam") or {}).get("name", ""),
                    "score": {"ft": [hg, ag]}, "source": "Football-Data.org"
                })

    # OpenFootball match files are used for competitions mapped to that feed.
    league = OPENFOOTBALL_COMPETITIONS.get(comp)
    if league:
        try:
            for match in get_openfootball_matches(league, "2026-27"):
                score = match.get("score", {})
                score = score.get("ft", []) if isinstance(score, dict) else score
                if isinstance(score, (list, tuple)) and len(score) == 2:
                    try:
                        hg, ag = int(score[0]), int(score[1])
                    except (TypeError, ValueError):
                        continue
                    results.append({"date": match.get("date", ""), "team1": match.get("team1", ""),
                                    "team2": match.get("team2", ""), "score": {"ft": [hg, ag]},
                                    "source": "OpenFootball"})
        except Exception as exc:
            print("OpenFootball auto-evaluation unavailable:", comp, str(exc)[:120])

    # ESPN team schedules provide results for the wider competition set.
    espn_league = globals().get("FIXTURE_ESPN_LEAGUES", {}).get(comp)
    if espn_league:
        for team_name in (item.get("home", ""), item.get("away", "")):
            try:
                for match in get_espn_team_history(team_name, espn_league, "2026-27"):
                    match = dict(match)
                    match["source"] = "ESPN"
                    results.append(match)
            except Exception as exc:
                print("ESPN auto-evaluation unavailable:", comp, str(exc)[:120])

    # De-duplicate provider overlaps without discarding their source label.
    unique = {}
    for match in results:
        key = (str(match.get("date", ""))[:10],
               normalize_team_name(match.get("team1", "")),
               normalize_team_name(match.get("team2", "")),
               tuple((match.get("score") or {}).get("ft", [])))
        if key[1] and key[2] and len(key[3]) == 2:
            unique[key] = match
    return list(unique.values())


def auto_evaluate_safe_predictions(items):
    """Auto-score only unique, exact-team results dated AFTER prediction day.

    Same-day results stay pending because this app does not store kickoff time
    at prediction creation; evaluating them could score a prediction made late.
    """
    updated = 0
    message_parts = []
    by_comp = {}
    for index, item in enumerate(items):
        if item.get("evaluated"):
            continue
        by_comp.setdefault(str(item.get("competition", "")).upper(), []).append((index, item))

    for comp, group in by_comp.items():
        all_results = []
        for _, item in group:
            all_results.extend(get_verified_results_for_prediction(item))
        for index, item in group:
            saved_day = str(item.get("date_saved", ""))[:10]
            home = normalize_team_name(item.get("home", ""))
            away = normalize_team_name(item.get("away", ""))
            candidates = []
            for match in all_results:
                match_day = str(match.get("date", ""))[:10]
                if not saved_day or not match_day or match_day <= saved_day:
                    continue
                if normalize_team_name(match.get("team1", "")) == home and normalize_team_name(match.get("team2", "")) == away:
                    score = (match.get("score") or {}).get("ft", [])
                    if isinstance(score, (list, tuple)) and len(score) == 2:
                        candidates.append((match, score))
            if len(candidates) == 1:
                match, score = candidates[0]
                try:
                    item["actual_home"], item["actual_away"] = int(score[0]), int(score[1])
                except (TypeError, ValueError):
                    continue
                item["evaluated"] = True
                item["evaluation_source"] = match.get("source", "Verified provider")
                item["result_date"] = str(match.get("date", ""))[:10]
                updated += 1

    if updated:
        save_history(items)
        message_parts.append(str(updated) + " prediction(s) evaluated from completed results.")
    message_parts.append("Same-day predictions remain pending for manual verification because kickoff time was not recorded.")
    return updated, " ".join(message_parts)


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
        "home_logo": "",
        "away_logo": "",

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
        "brier_score": None,
        "market_rates": {},
        "confidence_stats": {},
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
    home_logo = ""
    away_logo = ""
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
                home_logo = team_map[home_id].get("logo") or team_map[home_id].get("crest") or ""
                away_logo = team_map[away_id].get("logo") or team_map[away_id].get("crest") or ""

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
        home_logo=home_logo,
        away_logo=away_logo,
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

                stats, err = form_stats(
                    team_id,
                    team_name=team_map[team_id]["name"],
                    competition=comp
                )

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

                if is_local_team_id(team_a) or is_local_team_id(team_b):
                    league = OPENFOOTBALL_COMPETITIONS.get(comp)
                    matches = (
                        openfootball_team_history(team_ids[team_a], league, "2026-27")
                        if league else []
                    )
                    target_b = normalize_team_name(team_ids[team_b])
                    matches = [
                        m for m in matches
                        if target_b in (
                            normalize_team_name(m["home"]),
                            normalize_team_name(m["away"])
                        )
                    ][-10:]

                    for match in reversed(matches):
                        hg, ag = match["score"]
                        data.append((
                            (match.get("date") or "")[:10],
                            match["home"] + " " + str(hg) + " - "
                            + str(ag) + " " + match["away"]
                        ))
                else:
                    matches, err = finished_for_team(team_a)

                    if matches is not None:
                        matches = [
                            m for m in matches
                            if (
                                (m.get("homeTeam") or {}).get("id") == int(team_b)
                                or
                                (m.get("awayTeam") or {}).get("id") == int(team_b)
                            )
                        ][-10:]

                        for match in reversed(matches):
                            score = (
                                (match.get("score") or {}).get("fullTime")
                                or {}
                            )
                            data.append((
                                (match.get("utcDate") or "")[:10],
                                (
                                    (match.get("homeTeam") or {}).get("name", "Home")
                                    + " " + str(score.get("home")) + " - "
                                    + str(score.get("away")) + " "
                                    + (match.get("awayTeam") or {}).get("name", "Away")
                                )
                            ))

                if not data:
                    err = err or "No recent head-to-head matches found."
                else:
                    data = [("Recent Meetings", len(data))] + data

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

        data = None
        if comp in FOOTBALL_DATA_COMPETITIONS:
            data, err = api_get(
                "/competitions/" + comp + "/standings"
            )
        else:
            espn_league = ESPN_STANDINGS_LEAGUES.get(comp)
            if espn_league:
                rows = get_espn_standings_rows(espn_league)
                if rows:
                    record_search("League Table", COMPETITIONS.get(comp, comp))
                else:
                    err = "Official standings are temporarily unavailable; trying completed match results."
            else:
                err = "Using public results feed for this competition."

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
                        item.get("points"),
                        (item.get("team") or {}).get("crest") or ""

                    ])

            else:
                err = "No league table available."

        if not rows and comp in OPENFOOTBALL_COMPETITIONS:
            rows = openfootball_standings_rows(comp, "2026-27")
            if rows:
                err = None
            else:
                err = "No completed results are available yet for this competition."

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

        if comp in FOOTBALL_DATA_COMPETITIONS:
            data, err = api_get(
                "/competitions/" + comp + "/matches",
                {
                    "status": "FINISHED",
                    "limit": 30
                }
            )
        else:
            data, err = None, None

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

        elif comp in tuple(OPENFOOTBALL_COMPETITIONS.keys()):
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
# UPCOMING FIXTURES - ALL SUPPORTED LEAGUES
# ============================================================

FIXTURES_CACHE = {"time": 0, "matches": [], "sources": []}
FIXTURES_CACHE_SECONDS = 300

# Use the league-specific ESPN scoreboard, not the global "all" feed.
# The global feed omits many competitions, which caused an empty fixtures tab.
FIXTURE_ESPN_LEAGUES = {
    "PL": "eng.1", "PD": "esp.1", "BL1": "ger.1", "SA": "ita.1",
    "FL1": "fra.1", "CL": "uefa.champions", "PPL": "por.1",
    "DED": "ned.1", "ELC": "eng.2", "SAU1": "ksa.1",
    "SCO1": "sco.1", "TUR1": "tur.1", "EFL1": "eng.3",
    "EFL2": "eng.4", "ARG1": "arg.1", "BRA1": "bra.1",
    "NOR1": "nor.1", "SWE1": "swe.1", "KOR1": "kor.1",
    "JPN1": "jpn.1", "ESP2": "esp.2", "AUS1": "aus.1",
    "FAC": "eng.fa", "EFL_CUP": "eng.league_cup",
    "EL": "uefa.europa", "MEX1": "mex.1", "CDR": "esp.copa_del_rey",
    "COPPA": "ita.coppa_italia", "CDF": "fra.coupe_de_france",
    "MLS": "usa.1"
}


def _fixture_team(competitor):
    team = (competitor or {}).get("team") or {}
    logos = team.get("logos") or []
    logo = team.get("logo") or ""
    if not logo and logos and isinstance(logos[0], dict):
        logo = logos[0].get("href", "")
    return {
        "name": team.get("displayName") or team.get("name") or "Unknown",
        "logo": logo or ""
    }


def _parse_espn_fixture_events(payload, start_date, end_date, fallback_league="Football"):
    found = []
    for event in (payload or {}).get("events", []) or []:
        competitions = event.get("competitions") or []
        if not competitions:
            continue
        comp = competitions[0]
        competitors = comp.get("competitors") or []
        home_obj = next((x for x in competitors if x.get("homeAway") == "home"), None)
        away_obj = next((x for x in competitors if x.get("homeAway") == "away"), None)
        if not home_obj or not away_obj:
            continue
        date_value = event.get("date") or comp.get("date")
        if not date_value:
            continue
        try:
            event_dt = datetime.fromisoformat(str(date_value).replace("Z", "+00:00"))
            if event_dt.date() < start_date or event_dt.date() > end_date:
                continue
        except (ValueError, TypeError):
            continue
        league_obj = event.get("league") or {}
        if isinstance(league_obj, list):
            league_obj = league_obj[0] if league_obj else {}
        league_name = (
            league_obj.get("name") if isinstance(league_obj, dict) else None
        ) or (event.get("season") or {}).get("name") or fallback_league
        status_obj = ((comp.get("status") or {}).get("type") or {})
        home, away = _fixture_team(home_obj), _fixture_team(away_obj)
        found.append({
            "id": str(event.get("id") or ""),
            "date": event_dt.isoformat(),
            "league": league_name,
            "home": home["name"], "away": away["name"],
            "home_logo": home["logo"], "away_logo": away["logo"],
            "status": status_obj.get("shortDetail") or status_obj.get("detail") or "Scheduled",
            "state": status_obj.get("state") or "pre",
            "source": "ESPN"
        })
    return found


def _fetch_one_league_fixtures(item, start_date, end_date):
    code, league_slug = item
    league_name = COMPETITIONS.get(code, code)
    base_url = ESPN_API_BASE + league_slug + "/scoreboard"
    params = {
        "dates": start_date.strftime("%Y%m%d") + "-" + end_date.strftime("%Y%m%d"),
        "limit": 500
    }
    try:
        response = requests.get(base_url, params=params, timeout=(4, 10))
        response.raise_for_status()
        payload = response.json()
        matches = _parse_espn_fixture_events(payload, start_date, end_date, league_name)
        # ESPN sometimes returns an empty range response even when individual
        # match-day scoreboards contain fixtures. Retry each day when empty.
        if matches:
            return matches, None
        range_error = "Empty range response"
    except (requests.RequestException, ValueError) as exc:
        range_error = str(exc)[:140]

    daily = []
    day = start_date
    while day <= end_date:
        try:
            r = requests.get(
                base_url,
                params={"dates": day.strftime("%Y%m%d"), "limit": 100},
                timeout=(3, 8)
            )
            if r.status_code == 200:
                daily.extend(_parse_espn_fixture_events(r.json(), day, day, league_name))
        except (requests.RequestException, ValueError) as day_exc:
            print("Fixture daily feed error:", league_slug, day, str(day_exc)[:100])
        day += timedelta(days=1)
    return daily, range_error if not daily else None


def get_upcoming_fixtures(force=False):
    now_ts = time.time()
    if (not force and FIXTURES_CACHE["time"]
            and now_ts - FIXTURES_CACHE["time"] < FIXTURES_CACHE_SECONDS):
        return FIXTURES_CACHE["matches"], FIXTURES_CACHE["sources"]

    # Build the rolling seven-day window using UTC timestamps from the data source.
    start_date = datetime.utcnow().date()
    end_date = start_date + timedelta(days=6)
    matches, sources = [], []

    # Fetch all supported league feeds in parallel. This avoids depending on
    # ESPN's incomplete global soccer feed and keeps the page responsive.
    jobs = list(FIXTURE_ESPN_LEAGUES.items())
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(_fetch_one_league_fixtures, item, start_date, end_date) for item in jobs]
        for future in as_completed(futures):
            try:
                league_matches, error = future.result()
                matches.extend(league_matches)
            except Exception as exc:
                print("Fixture provider worker error:", str(exc)[:140])
    if matches:
        sources.append("ESPN league feeds")

    # Football-Data.org backup is optional and only used when the user has
    # configured a token. ESPN remains the no-token primary provider.
    if FD_TOKEN:
        for code in sorted(FOOTBALL_DATA_COMPETITIONS):
            try:
                response = requests.get(
                    FOOTBALL_DATA_URL + "/competitions/" + code + "/matches",
                    headers={"X-Auth-Token": FD_TOKEN},
                    params={"dateFrom": start_date.isoformat(), "dateTo": end_date.isoformat()},
                    timeout=(4, 8)
                )
                if response.status_code != 200:
                    continue
                for item in response.json().get("matches", []) or []:
                    utc_date = item.get("utcDate")
                    home, away = item.get("homeTeam") or {}, item.get("awayTeam") or {}
                    if not utc_date or not home.get("name") or not away.get("name"):
                        continue
                    matches.append({
                        "id": str(item.get("id") or ""), "date": utc_date,
                        "league": (item.get("competition") or {}).get("name") or COMPETITIONS.get(code, code),
                        "home": home.get("name"), "away": away.get("name"),
                        "home_logo": home.get("crest") or "", "away_logo": away.get("crest") or "",
                        "status": item.get("status") or "Scheduled", "state": "pre", "source": "Football-Data.org"
                    })
                sources.append("Football-Data.org")
            except (requests.RequestException, ValueError) as exc:
                print("Football-Data fixtures error:", code, str(exc)[:120])

    # De-duplicate by kickoff and club names, preferring records with both crests.
    unique = {}
    for match in matches:
        key = (
            str(match.get("date", ""))[:16],
            re.sub(r"[^a-z0-9]", "", str(match.get("home", "")).lower()),
            re.sub(r"[^a-z0-9]", "", str(match.get("away", "")).lower())
        )
        old = unique.get(key)
        if old is None or (not old.get("home_logo") and match.get("home_logo")):
            unique[key] = match
    result = sorted(unique.values(), key=lambda x: x.get("date", ""))
    FIXTURES_CACHE.update({"time": now_ts, "matches": result, "sources": sorted(set(sources))})
    return result, sorted(set(sources))


@app.route("/fixtures")
def fixtures_page():
    return render("fixtures")


@app.route("/api/fixtures")
def api_fixtures():
    matches, sources = get_upcoming_fixtures(force=request.args.get("refresh") == "1")
    return jsonify({"matches": matches, "sources": sources, "count": len(matches)})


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

    message = None
    if request.method == "POST":
        if request.form.get("action") == "auto_check":
            updated, message = auto_evaluate_safe_predictions(items)
        else:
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

    # Multiclass Brier score: lower is better; 0 is perfect.
    brier_values = []
    market_stats = {
        "Over 1.5": [0, 0], "Over 2.5": [0, 0],
        "Over 3.5": [0, 0], "BTTS": [0, 0]
    }
    confidence_stats = {}
    for item in evaluated:
        try:
            ph = float(item.get("home_probability", 0) or 0)
            pd = float(item.get("draw_probability", 0) or 0)
            pa = float(item.get("away_probability", 0) or 0)
            actual_idx = (0 if item.get("actual_home", 0) > item.get("actual_away", 0)
                          else 1 if item.get("actual_home", 0) == item.get("actual_away", 0)
                          else 2)
            target = [1 if actual_idx == i else 0 for i in range(3)]
            brier_values.append(sum((v - t) ** 2 for v, t in zip([ph, pd, pa], target)) / 3)
        except (TypeError, ValueError):
            pass

        ah, aa = item.get("actual_home"), item.get("actual_away")
        if ah is None or aa is None:
            continue
        actual_markets = {
            "Over 1.5": (ah + aa >= 2), "Over 2.5": (ah + aa >= 3),
            "Over 3.5": (ah + aa >= 4), "BTTS": (ah > 0 and aa > 0)
        }
        for label, actual_yes in actual_markets.items():
            probability = item.get({"Over 1.5": "over15_probability", "Over 2.5": "over25_probability",
                                    "Over 3.5": "over35_probability", "BTTS": "btts_probability"}[label])
            if probability is not None:
                try:
                    predicted_yes = float(probability) >= 0.5
                    market_stats[label][1] += 1
                    if predicted_yes == actual_yes:
                        market_stats[label][0] += 1
                except (TypeError, ValueError):
                    pass
        conf = (item.get("confidence") or {}).get("label", "UNKNOWN")
        confidence_stats.setdefault(conf, [0, 0])
        confidence_stats[conf][1] += 1
        try:
            item_probs = [float(item.get("home_probability", 0) or 0),
                          float(item.get("draw_probability", 0) or 0),
                          float(item.get("away_probability", 0) or 0)]
            item_predicted = item_probs.index(max(item_probs))
            item_actual = (0 if ah > aa else 1 if ah == aa else 2)
            if item_predicted == item_actual:
                confidence_stats[conf][0] += 1
        except (TypeError, ValueError):
            pass

    brier_score = round(sum(brier_values) / len(brier_values), 4) if brier_values else None
    market_rates = {k: (v[0], v[1], round(v[0] / v[1] * 100, 1) if v[1] else 0)
                    for k, v in market_stats.items()}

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
        brier_score=brier_score,
        market_rates=market_rates,
        confidence_stats=confidence_stats,
        message=message,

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
