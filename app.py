# ============================================================
# SUPER FOOTBALL AI
# ALL IN ONE PROFESSIONAL WEB APP
# Pydroid 3 Compatible
# ============================================================

import os
import json
import math
import time
import requests
import xml.etree.ElementTree as ET
import re
import html


from datetime import datetime
from flask import Flask, request, render_template_string, jsonify

# ============================================================
# CONFIGURATION
# ============================================================

FOOTBALL_DATA_URL = "https://api.football-data.org/v4"
API_FOOTBALL_URL = "https://v3.football.api-sports.io"

FD_TOKEN = "2979855844f340bba6d86d23fed5e5a7"

API_FOOTBALL_KEY= "03ef7eb4ea5c167a565f4fb81e83dfc8"

HISTORY_FILE = "super_football_ai_history.json"

COMPETITIONS = {
    "PL": "Premier League",
    "PD": "La Liga",
    "BL1": "Bundesliga",
    "SA": "Serie A",
    "FL1": "Ligue 1",
    "CL": "Champions League",
    "PPL": "Primeira Liga",
    "DED": "Eredivisie"
}

app = Flask(__name__)
session = requests.Session()
# ================= FOOTBALL NEWS =================

NEWS_FEEDS = {
    "BBC Sport": "https://feeds.bbci.co.uk/sport/football/rss.xml",
    "Sky Sports": "https://www.skysports.com/rss/11095",
    "The Guardian": "https://www.theguardian.com/football/rss",
    "ESPN": "https://news.google.com/rss/search?q=site:espn.com/soccer&hl=en-US&gl=US&ceid=US:en"
}

NEWS_CACHE = {
    "time": 0,
    "items": []
}

NEWS_CACHE_SECONDS = 60

FD_TOKEN = "2979855844f340bba6d86d23fed5e5a7"

API_FOOTBALL_KEY= "03ef7eb4ea5c167a565f4fb81e83dfc8"


# ============================================================
# PROFESSIONAL WEBSITE DESIGN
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

* {
    box-sizing:border-box;
}

body {
    margin:0;
    background:radial-gradient(
        ellipse at 50% 0%,
        #102b60 0,
        #030817 55%
    );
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
    filter:drop-shadow(0 0 8px #f7bd3280);
}

.brandname {
    font-size:20px;
    line-height:1.05;
    font-style:italic;
}

.brandname span {
    color:var(--cyan);
}

.global {
    border:1px solid #168cff;
    border-radius:30px;
    padding:11px 17px;
    color:#ffffff;
    background:linear-gradient(135deg,#102e59,#075bb5);
    font-size:13px;
    font-weight:900;
    letter-spacing:1px;
    box-shadow:0 0 15px #087cff55;
    cursor:pointer;
    transition:0.25s;
    white-space:nowrap;
}

.global:hover {
    border-color:#00c8ff;
    box-shadow:0 0 22px #00c8ff88;
    transform:translateY(-2px);
}

.hero {
    overflow:hidden;
    border:1px solid #174a91;
    border-radius:22px;
    background:#06132b;
    box-shadow:0 10px 40px #00143c99;
    text-align:center;
}

.hero-fallback {
    padding:55px 15px;
    background:linear-gradient(
        120deg,
        #08142b,
        #063b80,
        #030817
    );
}

.hero-fallback h1 {
    font-size:clamp(28px,6vw,58px);
    margin:0;
    font-style:italic;
    font-weight:900;
}

.hero-fallback h1 span {
    color:#00bfff;
}

.hero-fallback p {
    letter-spacing:4px;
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
    background:linear-gradient(
        135deg,
        #102746,
        #0b1a32
    );
    border:1px solid #28466d;
    border-radius:12px;
    padding:13px 5px;
    font-weight:bold;
    font-size:13px;
}

nav a:active {
    border-color:var(--cyan);
    background:#123e70;
}

.card {
    background:linear-gradient(
        145deg,
        #102342,
        #09172e
    );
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

select:focus,input:focus {
    border-color:var(--cyan);
}

button,.btn {
    width:100%;
    display:block;
    border:0;
    border-radius:12px;
    padding:15px;
    margin-top:16px;
    background:linear-gradient(
        100deg,
        #087cff,
        #00c8ff
    );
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

.row:last-child {
    border:0;
}

.row span {
    color:#c6d8ef;
}

.row b {
    text-align:right;
}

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
    background:linear-gradient(
        90deg,
        #087cff,
        #00e0d0
    );
    border-radius:20px;
}

.prob {
    margin:12px 0;
}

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

th {
    color:#68ddff;
}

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

@media(max-width:520px) {

    nav {
        grid-template-columns:repeat(2,1fr);
    }

    .wrap {
        padding:9px;
    }

    .card {
        padding:14px;
    }

    .brandname {
        font-size:16px;
    }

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

<button type="button" class="global" id="globalBtn">
    🌐 GLOBAL <span>⌄</span>
</button>
</div>
<div id="languageMenu" style="display:none;">
    <div class="language-header">
        🌐 SELECT LANGUAGE
        <button type="button" id="closeLanguage">✕</button>
    </div>

    <div class="language-list">
        <button type="button" data-lang="en">🇬🇧 English</button>
        <button type="button" data-lang="ar">🇸🇦 العربية</button>
        <button type="button" data-lang="es">🇪🇸 Español</button>
        <button type="button" data-lang="pt">🇧🇷 Português</button>
        <button type="button" data-lang="fr">🇫🇷 Français</button>
        <button type="button" data-lang="de">🇩🇪 Deutsch</button>
        <button type="button" data-lang="it">🇮🇹 Italiano</button>
        <button type="button" data-lang="am">🇪🇹 አማርኛ</button>
        <button type="button" data-lang="tr">🇹🇷 Türkçe</button>
        <button type="button" data-lang="nl">🇳🇱 Nederlands</button>
        <button type="button" data-lang="sw">🇰🇪 Kiswahili</button>
        <button type="button" data-lang="ha">🇳🇬 Hausa</button>
        <button type="button" data-lang="hi">🇮🇳 हिन्दी</button>
        <button type="button" data-lang="bn">🇧🇩 বাংলা</button>
        <button type="button" data-lang="id">🇮🇩 Bahasa Indonesia</button>
        <button type="button" data-lang="ja">🇯🇵 日本語</button>
        <button type="button" data-lang="ko">🇰🇷 한국어</button>
        <button type="button" data-lang="zh">🇨🇳 中文</button>
        <button type="button" data-lang="ru">🇷🇺 Русский</button>
        <button type="button" data-lang="ur">🇵🇰 اردو</button>
        <button type="button" data-lang="fa">🇮🇷 فارسی</button>
        <button type="button" data-lang="th">🇹🇭 ไทย</button>
    </div>
</div>

<div class="hero">

    <div class="hero-fallback">

        <h1>
            SUPER FOOTBALL
            <span>AI</span>
        </h1>

        <p>
            SMART PREDICTIONS • BIGGER VICTORY
        </p>

        <h3>
            ⚽ AI ANALYSIS • ACCURATE TIPS • WIN MORE
        </h3>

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

<option value="{{c}}" {% if selected==c %}selected{% endif %}>
{{n}}
</option>

{% endfor %}

</select>

<button name="action" value="load">
LOAD TEAMS
</button>

{% if teams %}

<label>🏠 Home Team</label>

<select name="home_id">

{% for t in teams %}

<option value="{{t.id}}" {% if home_id|string==t.id|string %}selected{% endif %}>
{{t.name}}
</option>

{% endfor %}

</select>

<label>✈️ Away Team</label>

<select name="away_id">

{% for t in teams %}

<option value="{{t.id}}" {% if away_id|string==t.id|string %}selected{% endif %}>
{{t.name}}
</option>

{% endfor %}

</select>

<button name="action" value="predict">
ANALYZE MATCH ⚡
</button>

{% endif %}

</form>

{% if prediction %}

<div class="result">

<div class="match-title">
{{home_name}} vs {{away_name}}
</div>

<div class="big">

{{'%.2f'|format(prediction.home_xg)}}
-
{{'%.2f'|format(prediction.away_xg)}}

<div class="small">
EXPECTED GOALS (xG)
</div>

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

Form sample:
{{prediction.home_played}} home-team matches,
{{prediction.away_played}} away-team matches.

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

<option value="{{c}}" {% if selected==c %}selected{% endif %}>
{{n}}
</option>

{% endfor %}

</select>

<label>Number of Matches</label>

<select name="count">

{% for n in range(1,6) %}

<option value="{{n}}" {% if count==n %}selected{% endif %}>
{{n}} Matches
</option>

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

<button name="run" value="yes">
PREDICT ALL MATCHES ⚡
</button>

</form>

{% endif %}

{% for item in results %}

<div class="result">

<div class="match-title">
{{item.names}}
</div>

<div class="row">
<span>Home</span>
<b>{{item.h}}%</b>
</div>

<div class="row">
<span>Draw</span>
<b>{{item.d}}%</b>
</div>

<div class="row">
<span>Away</span>
<b>{{item.a}}%</b>
</div>

<div class="row">
<span>xG</span>
<b>{{item.xg}}</b>
</div>

<div class="row">
<span>Top Score</span>
<b>{{item.score}}</b>
</div>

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

<option value="{{c}}" {% if selected==c %}selected{% endif %}>
{{n}}
</option>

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

<button>
ANALYZE {{ "HEAD TO HEAD" if page=="h2h" else "TEAM FORM" }}
</button>

</form>

{% if data %}

<div class="result">

{% for line in data %}

<div class="row">
<span>{{line[0]}}</span>
<b>{{line[1]}}</b>
</div>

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

<option value="{{c}}">{{n}}</option>

{% endfor %}

</select>

<button>LOAD DATA</button>

</form>

{% if rows %}

<div class="table-wrap">

<table>

<thead>

<tr>

{% for h in headers %}

<th>{{h}}</th>

{% endfor %}

</tr>

</thead>

<tbody>

{% for row in rows %}

<tr>

{% for cell in row %}

<td>{{cell}}</td>

{% endfor %}

</tr>

{% endfor %}

</tbody>

</table>

</div>

{% endif %}

</div>

{% elif page == "live" %}

<div class="card">

<h2>🔴 Live Scores</h2>

<p class="small">
Enter your API-Football key locally.
Never share it in chat.
</p>

<form method="post">

<label>API-Football Key</label>

<input type="password" name="api_key" required>

<button>GET LIVE SCORES</button>

</form>

{% if rows %}

<div class="result">

{% for row in rows %}

<div class="row">

<span>
{{row[0]}}<br>
<small>{{row[1]}}</small>
</span>

<b>{{row[2]}}</b>

</div>

{% endfor %}

</div>

{% endif %}

</div>

{% elif page == "history" %}

<div class="card">

<h2>🗂 Prediction History</h2>

{% if rows %}

<div class="table-wrap">

<table>

<tr>
<th>Date</th>
<th>Match</th>
<th>Status</th>
<th>Score</th>
</tr>

{% for row in rows %}

<tr>

{% for c in row %}

<td>{{c}}</td>

{% endfor %}

</tr>

{% endfor %}

</table>

</div>

{% else %}

<p class="small">
No predictions saved yet.
</p>

{% endif %}

</div>

{% elif page == "accuracy" %}

<div class="card">

<h2>🎯 Accuracy Tracker</h2>

<div class="row">
<span>Evaluated</span>
<b>{{total}}</b>
</div>

<div class="row">
<span>Correct 1X2</span>
<b>{{correct}} ({{rate}}%)</b>
</div>

<div class="row">
<span>Exact Score</span>
<b>{{exact}} ({{exact_rate}}%)</b>
</div>

<h3>Evaluate Prediction</h3>

{% if pending %}

<form method="post">

<label>Pending Prediction</label>

<select name="index">

{% for i,p in pending %}

<option value="{{i}}">
{{p.home}} vs {{p.away}}
</option>

{% endfor %}

</select>

<label>Actual Home Goals</label>

<input type="number" min="0" name="actual_home" required>

<label>Actual Away Goals</label>

<input type="number" min="0" name="actual_away" required>

<button>SAVE ACTUAL RESULT</button>

</form>

{% else %}

<p class="small">
No pending predictions.
</p>

{% endif %}

</div>

{% endif %}

<div class="notice">

⚠️ Predictions are statistical estimates, not guarantees.
Verify fixtures and results with official sources.

</div>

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

    const box = document.getElementById("footballNews");
    const status = document.getElementById("newsStatus");

    if(!box) return;

    try{

        const response = await fetch("/api/news");
        const articles = await response.json();

        box.innerHTML = "";

        if(!articles.length){
            status.textContent = "No football news available right now.";
            return;
        }

        status.textContent = "Latest football news";

        articles.forEach(article => {

            const card = document.createElement("div");
            card.style.cssText = "background:#101f3b;padding:14px;margin:12px 0;border-radius:12px;";

            const title = document.createElement("h3");
            title.textContent = article.title;

            const summary = document.createElement("p");
            summary.textContent = article.description || "Read the full story.";

            const source = document.createElement("small");
            source.textContent = article.source + " • " + article.published;

            const link = document.createElement("a");
            link.href = article.link;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            link.textContent = "Read Full News →";
            link.style.cssText = "color:#00c8ff;display:block;margin-top:10px;";

            if(article.image){

                const img = document.createElement("img");
                img.src = article.image;
                img.alt = article.title;
                img.style.cssText = "width:100%;max-height:200px;object-fit:cover;border-radius:10px;";

                card.appendChild(img);
            }

            card.appendChild(title);
            card.appendChild(summary);
            card.appendChild(source);
            card.appendChild(link);

            box.appendChild(card);

        });

    }catch(error){

        status.textContent = "Unable to load football news. Please try again.";

    }

}

document.addEventListener("DOMContentLoaded", () => {

    loadTeamDropdowns();

    if(document.getElementById("footballNews")){

        loadFootballNews();

        setInterval(loadFootballNews, 60000);

    }

});

// ================= LANGUAGE MENU =================

const translations = {};

const languageNames = {
    en: "English",
    ar: "Arabic",
    es: "Spanish",
    pt: "Portuguese",
    fr: "French",
    de: "German",
    it: "Italian",
    am: "Amharic",
    tr: "Turkish",
    nl: "Dutch",
    sw: "Swahili",
    ha: "Hausa",
    hi: "Hindi",
    bn: "Bengali",
    id: "Indonesian",
    ja: "Japanese",
    ko: "Korean",
    zh: "Chinese",
    ru: "Russian",
    ur: "Urdu",
    fa: "Persian",
    th: "Thai"
};

let currentLanguage = localStorage.getItem("selectedLanguage") || "en";

async function translateText(text, language) {

    if (language === "en" || !text.trim()) {
        return text;
    }

    const cacheKey = "sfai_" + language + "_" + text;

    const cached = localStorage.getItem(cacheKey);

    if (cached) {
        return cached;
    }

    try {

        const response = await fetch(
            "https://api.mymemory.translated.net/get?q=" +
            encodeURIComponent(text) +
            "&langpair=en|" +
            encodeURIComponent(language)
        );

        const data = await response.json();

        const translated =
            data.responseData &&
            data.responseData.translatedText;

        if (translated) {

            const result = translated;

            try {
                localStorage.setItem(cacheKey, result);
            } catch (e) {}

            return result;
        }

    } catch (error) {

        console.log("Translation error:", error);

    }

    return text;
}

async function applyLanguage(language) {

    currentLanguage = language;

    localStorage.setItem("selectedLanguage", language);

    document.documentElement.lang = language;

    if (language === "ar" || language === "fa" || language === "ur") {
        document.documentElement.dir = "rtl";
    } else {
        document.documentElement.dir = "ltr";
    }

    const nodes = [];

    const walker = document.createTreeWalker(
        document.body,
        NodeFilter.SHOW_TEXT
    );

    while (walker.nextNode()) {

        const node = walker.currentNode;

        if (
            node.nodeValue.trim() &&
            !node.parentElement.closest("script,style")
        ) {
            nodes.push(node);
        }
    }

    const originalTexts = nodes.map(node => node.nodeValue);

    for (let i = 0; i < nodes.length; i++) {

        const translated = await translateText(
            originalTexts[i],
            language
        );

        nodes[i].nodeValue = translated;

    }

    const fields = document.querySelectorAll(
        "input[placeholder], button[title], input[type=submit]"
    );

    for (const field of fields) {

        if (!field.dataset.originalText) {

            field.dataset.originalText =
                field.placeholder ||
                field.value ||
                field.title ||
                "";

        }

        const original = field.dataset.originalText;

        if (original) {

            const translated = await translateText(
                original,
                language
            );

            if (field.placeholder) {
                field.placeholder = translated;
            } else if (field.value) {
                field.value = translated;
            } else if (field.title) {
                field.title = translated;
            }
        }
    }
}

document.addEventListener("DOMContentLoaded", () => {

    const globalBtn = document.getElementById("globalBtn");
    const languageMenu = document.getElementById("languageMenu");
    const closeLanguage = document.getElementById("closeLanguage");

    if (!globalBtn || !languageMenu || !closeLanguage) return;

    globalBtn.addEventListener("click", () => {

        languageMenu.style.display =
            languageMenu.style.display === "block"
                ? "none"
                : "block";

    });

    closeLanguage.addEventListener("click", () => {
        languageMenu.style.display = "none";
    });

    document.querySelectorAll("#languageMenu [data-lang]").forEach(button => {

        button.addEventListener("click", async () => {

            const language = button.getAttribute("data-lang");

            languageMenu.style.display = "none";

            button.textContent = "⏳ " + languageNames[language];

            await applyLanguage(language);

            button.textContent =
                button.getAttribute("data-lang") === language
                    ? button.textContent
                    : button.textContent;

        });

    });

    if (currentLanguage !== "en") {
        applyLanguage(currentLanguage);
    }

});

</script>
{% if page == "predict" %}
<div class="card" style="margin-top:20px;">
    <h2>🌍 Latest Football News</h2>
    <div id="newsStatus">Loading latest football news...</div>
    <div id="footballNews"></div>
</div>
{% endif %}
</body>
</html>
"""
# ================= FOOTBALL NEWS FUNCTIONS =================

def clean_news_text(text):
    if not text:
        return ""

    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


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

    if NEWS_CACHE["items"] and now - NEWS_CACHE["time"] < NEWS_CACHE_SECONDS:
        return NEWS_CACHE["items"]

    news = []
    seen = set()

    for source, feed_url in NEWS_FEEDS.items():
        try:
            response = session.get(feed_url, timeout=12)
            response.raise_for_status()

            root = ET.fromstring(response.content)

            for item in root.iter():
                if not (item.tag.lower().endswith("item") or
                        item.tag.lower().endswith("entry")):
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
                        link = child.attrib.get("href", "") or (child.text or "")

                    elif tag.endswith("description") or tag.endswith("summary"):
                        description = clean_news_text(child.text)

                    elif tag.endswith("pubdate") or tag.endswith("published"):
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

    news.sort(key=lambda x: x["published"], reverse=True)

    NEWS_CACHE["time"] = now
    NEWS_CACHE["items"] = news[:40]

    return NEWS_CACHE["items"]


@app.route("/api/news")
def api_news():
    return jsonify(fetch_news())

# ============================================================
# API CONNECTION
# ============================================================

def api_get(endpoint, params=None, retries=3):

    if not FD_TOKEN:
        return None, "API token is not configured."

    for attempt in range(retries):

        try:

            r = session.get(
                FOOTBALL_DATA_URL + endpoint,
                headers={"X-Auth-Token": FD_TOKEN},
                params=params,
                timeout=(10, 22)
            )

            if r.status_code == 200:
                return r.json(), None

            if r.status_code in (401, 403):
                return None, "API token invalid or competition unavailable."

            if r.status_code == 429:
                return None, "API request limit reached. Try later."

            if r.status_code >= 500 and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue

            return None, "API returned HTTP " + str(r.status_code)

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
# TEAM FORM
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

    out = []

    for m in data.get("matches", []):

        h = (m.get("homeTeam") or {}).get("id")
        a = (m.get("awayTeam") or {}).get("id")

        if h == int(team_id) or a == int(team_id):

            s = (m.get("score") or {}).get("fullTime") or {}

            if s.get("home") is not None and s.get("away") is not None:
                out.append(m)

    out.sort(key=lambda x: x.get("utcDate", ""))

    return out, None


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

    w = d = l = gf = ga = 0

    for m in matches:

        s = (m.get("score") or {}).get("fullTime") or {}

        home = (m.get("homeTeam") or {}).get("id") == int(team_id)

        scored, conceded = (
            (s["home"], s["away"])
            if home
            else (s["away"], s["home"])
        )

        gf += scored
        ga += conceded

        if scored > conceded:
            w += 1
        elif scored == conceded:
            d += 1
        else:
            l += 1

    n = len(matches)

    if not n:
        return None, "No completed matches found."

    return {
        "played": n,
        "wins": w,
        "draws": d,
        "losses": l,
        "gf": gf,
        "ga": ga,
        "avg_gf": gf / n,
        "avg_ga": ga / n
    }, None


# ============================================================
# POISSON AI PREDICTION ENGINE
# ============================================================

def pois(lam, goals):

    if lam <= 0:
        return 1.0 if goals == 0 else 0.0

    return math.exp(-lam) * (lam ** goals) / math.factorial(goals)


def predict(home_id, away_id):

    if str(home_id) == str(away_id):
        return None, "Choose two different teams."

    hf, err = form_stats(home_id)

    if err:
        return None, "Home team: " + err

    af, err = form_stats(away_id)

    if err:
        return None, "Away team: " + err

    hx = max(
        0.15,
        ((hf["avg_gf"] + af["avg_ga"]) / 2) * 1.12
    )

    ax = max(
        0.15,
        (af["avg_gf"] + hf["avg_ga"]) / 2
    )

    grid = [
        (h, a, pois(hx, h) * pois(ax, a))
        for h in range(10)
        for a in range(10)
    ]

    total = sum(x[2] for x in grid) or 1

    grid = [
        (h, a, p / total)
        for h, a, p in grid
    ]

    result = {

        "home_xg": hx,
        "away_xg": ax,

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
            p for h, a, p in grid if h > 0 and a > 0
        ),

        "scores": sorted(
            grid,
            key=lambda x: x[2],
            reverse=True
        )[:5],

        "home_played": hf["played"],
        "away_played": af["played"]

    }

    return result, None


# ============================================================
# HISTORY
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

    for x in history:

        if (
            str(x.get("home_id")) == str(home["id"])
            and str(x.get("away_id")) == str(away["id"])
            and x.get("date_saved", "")[:10] == today
        ):

            return

    history.append({

        "date_saved": datetime.now().isoformat(timespec="seconds"),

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
# MATCH PREDICTION
# ============================================================

@app.route("/", methods=["GET", "POST"])
def index():

    comp = request.form.get(
        "competition", "PL"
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

            tm = {
                str(t["id"]): t
                for t in teams
            }

            if home_id not in tm or away_id not in tm:

                err = "Please load teams and select both teams again."

            elif home_id == away_id:

                err = "Home and Away teams must be different."

            else:

                home_name = tm[home_id]["name"]
                away_name = tm[away_id]["name"]

                prediction, err = predict(home_id, away_id)

                if prediction:

                    save_prediction(
                        comp,
                        tm[home_id],
                        tm[away_id],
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
# MULTIPLE MATCHES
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
            "competition", "PL"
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

            tm = {
                str(t["id"]): t
                for t in teams
            }

            for i in range(count):

                hi = request.form.get("home" + str(i))
                ai = request.form.get("away" + str(i))

                if hi not in tm or ai not in tm:
                    err = "Invalid team selection."
                    continue

                if hi == ai:
                    err = "A match must have two different teams."
                    continue

                p, e = predict(hi, ai)

                if p:

                    save_prediction(
                        comp,
                        tm[hi],
                        tm[ai],
                        p
                    )

                    results.append({

                        "names": (
                            tm[hi]["name"]
                            + " vs "
                            + tm[ai]["name"]
                        ),

                        "h": round(p["home"] * 100, 1),
                        "d": round(p["draw"] * 100, 1),
                        "a": round(p["away"] * 100, 1),

                        "xg": (
                            f'{p["home_xg"]:.2f}'
                            f' - {p["away_xg"]:.2f}'
                        ),

                        "score": (
                            f'{p["scores"][0][0]}'
                            f' - {p["scores"][0][1]}'
                        )

                    })

                else:

                    err = e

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
        "competition", "PL"
    ).upper()

    if request.method == "POST":

        teams, err = teams_for(comp)

        if not err:

            tid = request.form.get("team1")

            tmap = {
                str(t["id"]): t
                for t in teams
            }

            if tid not in tmap:

                err = "Please select a valid team."

            else:

                f, err = form_stats(tid)

                if f:

                    data = [

                        ("Team", tmap[tid]["name"]),

                        ("Matches", f["played"]),

                        (
                            "Wins / Draws / Losses",
                            f'{f["wins"]} / {f["draws"]} / {f["losses"]}'
                        ),

                        (
                            "Goals For / Against",
                            f'{f["gf"]} / {f["ga"]}'
                        ),

                        (
                            "Average Goals For",
                            f'{f["avg_gf"]:.2f}'
                        ),

                        (
                            "Average Goals Against",
                            f'{f["avg_ga"]:.2f}'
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
        "competition", "PL"
    ).upper()

    if request.method == "POST":

        teams, err = teams_for(comp)

        if not err:

            ids = {
                str(t["id"]): t["name"]
                for t in teams
            }

            a = request.form.get("team1")
            b = request.form.get("team2")

            if a not in ids or b not in ids:

                err = "Please select both teams."

            elif a == b:

                err = "Choose two different teams."

            else:

                matches, err = finished_for_team(a)

                if matches is not None:

                    matches = [
                        m for m in matches
                        if (
                            (m.get("homeTeam") or {}).get("id") == int(b)
                            or
                            (m.get("awayTeam") or {}).get("id") == int(b)
                        )
                    ]

                    matches = matches[-10:]

                    for m in reversed(matches):

                        s = (
                            (m.get("score") or {}).get("fullTime")
                            or {}
                        )

                        data.append((

                            (m.get("utcDate") or "")[:10],

                            (
                                (m.get("homeTeam") or {}).get("name", "Home")
                                + " "
                                + str(s.get("home"))
                                + " - "
                                + str(s.get("away"))
                                + " "
                                + (m.get("awayTeam") or {}).get("name", "Away")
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

    if request.method == "POST":

        comp = request.form.get("competition", "PL")

        data, err = api_get(
            "/competitions/" + comp + "/standings"
        )

        if data:

            standings = data.get("standings", [])

            total = next(
                (
                    x for x in standings
                    if x.get("type") == "TOTAL"
                ),
                None
            )

            if total:

                for x in total.get("table", []):

                    rows.append([

                        x.get("position"),
                        x.get("team", {}).get("name"),
                        x.get("playedGames"),
                        x.get("won"),
                        x.get("draw"),
                        x.get("lost"),
                        x.get("goalsFor"),
                        x.get("goalsAgainst"),
                        x.get("goalDifference"),
                        x.get("points")

                    ])

            else:

                err = "No league table available."

    return render(
        "table",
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

    if request.method == "POST":

        comp = request.form.get("competition", "PL")

        data, err = api_get(
            "/competitions/" + comp + "/matches",
            {
                "status": "FINISHED",
                "limit": 30
            }
        )

        if data:

            for m in data.get("matches", []):

                s = (
                    (m.get("score") or {}).get("fullTime")
                    or {}
                )

                rows.append([

                    (m.get("utcDate") or "")[:10],

                    (m.get("homeTeam") or {}).get("name", "Home"),

                    (
                        str(s.get("home", "-"))
                        + " - "
                        + str(s.get("away", "-"))
                    ),

                    (m.get("awayTeam") or {}).get("name", "Away")

                ])

    return render(
        "finished",
        title="📋 Finished Matches",
        headers=["Date", "Home", "Score", "Away"],
        rows=rows,
        error=err
    )


# ============================================================
# LIVE SCORES
# ============================================================

@app.route("/live", methods=["GET", "POST"])
def live():

    rows = []
    err = None

    if request.method == "POST":

        key = request.form.get("api_key", "").strip()

        if not key:

            err = "API-Football key is required."

        else:

            try:

                r = requests.get(
                    API_FOOTBALL_URL + "/fixtures",

                    headers={
                        "x-apisports-key": key
                    },

                    params={
                        "live": "all"
                    },

                    timeout=20
                )

                if r.status_code == 200:

                    payload = r.json()

                    if payload.get("errors"):

                        err = "Provider returned an API error."

                    else:

                        for m in payload.get("response", []):

                            league = m.get("league", {})
                            fixture = m.get("fixture", {})
                            teams = m.get("teams", {})
                            goals = m.get("goals", {})

                            status = fixture.get("status", {})

                            minute = status.get("elapsed")

                            clock = (
                                str(minute) + "'"
                                if minute is not None
                                else status.get("long", "Live")
                            )

                            score = (
                                str(goals.get("home", "-"))
                                + " - "
                                + str(goals.get("away", "-"))
                            )

                            names = (
                                teams.get("home", {}).get("name", "Home")
                                + " vs "
                                + teams.get("away", {}).get("name", "Away")
                            )

                            rows.append((
                                names,
                                league.get("name", ""),
                                score + " | " + clock
                            ))

                        if not rows:

                            err = "No live matches returned currently."

                elif r.status_code == 429:

                    err = "API-Football request limit reached."

                else:

                    err = "API-Football HTTP " + str(r.status_code)

            except requests.RequestException:

                err = "Network error while loading live scores."

    return render(
        "live",
        rows=rows,
        error=err
    )


# ============================================================
# PREDICTION HISTORY
# ============================================================

@app.route("/history")
def history():

    rows = []

    for x in load_history()[-50:]:

        score = x.get("top_score") or ["?", "?"]

        rows.append([

            x.get("date_saved", "")[:16],

            x.get("home", "") + " vs " + x.get("away", ""),

            "Evaluated" if x.get("evaluated") else "Pending",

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

            i = int(request.form.get("index"))

            ah = int(request.form.get("actual_home"))
            aa = int(request.form.get("actual_away"))

            if (
                ah < 0
                or aa < 0
                or i < 0
                or i >= len(items)
                or items[i].get("evaluated")
            ):

                raise ValueError

            items[i]["evaluated"] = True

            items[i]["actual_home"] = ah
            items[i]["actual_away"] = aa

            save_history(items)

        except (ValueError, TypeError):

            err = "Invalid evaluation data."

    evaluated = [
        x for x in items
        if x.get("evaluated")
    ]

    correct = 0
    exact = 0

    for x in evaluated:

        ah = x.get("actual_home")
        aa = x.get("actual_away")

        probs = [

            x.get("home_probability", 0),
            x.get("draw_probability", 0),
            x.get("away_probability", 0)

        ]

        predicted = probs.index(max(probs))

        actual = (
            0 if ah > aa
            else 1 if ah == aa
            else 2
        )

        if predicted == actual:
            correct += 1

        top = x.get("top_score") or []

        if len(top) == 2 and top[0] == ah and top[1] == aa:
            exact += 1

    n = len(evaluated)

    pending = [
        (i, x)
        for i, x in enumerate(items)
        if not x.get("evaluated")
    ]

    return render(

        "accuracy",

        total=n,

        correct=f"{correct}/{n}" if n else "0/0",

        rate=round(correct / n * 100, 1) if n else 0,

        exact=f"{exact}/{n}" if n else "0/0",

        exact_rate=round(exact / n * 100, 1) if n else 0,

        pending=pending,

        error=err

    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
