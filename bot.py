# ============================================================
# SUPER FOOTBALL AI - TELEGRAM BOT V1.1
# Pydroid 3 | Statistical Poisson Prediction Engine
# ============================================================

import requests
import time
import math
import json
import os
import html
from datetime import datetime

# ================= CONFIGURATION =================

BASE_URL = "https://api.football-data.org/v4"
TG_URL = "https://api.telegram.org/bot"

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

HISTORY_FILE = "telegram_bot_history.json"

BOT_TOKEN = ""
FD_TOKEN = ""

session = requests.Session()
offset = 0
USER_STATE = {}


# ================= API FUNCTIONS =================

def fd_get(endpoint, params=None):
    try:
        response = session.get(
            BASE_URL + endpoint,
            headers={"X-Auth-Token": FD_TOKEN},
            params=params,
            timeout=20
        )

        if response.status_code == 200:
            return response.json()

        try:
            detail = response.json().get("message", "")
        except Exception:
            detail = response.text[:200]

        return {
            "_error": (
                f"Football API Error: {response.status_code} "
                f"{detail}"
            )
        }

    except requests.exceptions.Timeout:
        return {"_error": "Football API timeout. Try again."}

    except requests.exceptions.RequestException as e:
        return {"_error": f"Football API network error: {e}"}

    except Exception as e:
        return {"_error": f"Football API error: {e}"}


def tg_call(method, data=None):
    url = TG_URL + BOT_TOKEN + "/" + method

    try:
        # Use GET for connection test and POST for other methods.
        if method == "getMe":
            response = session.get(
                url,
                timeout=20
            )
        else:
            response = session.post(
                url,
                json=data or {},
                timeout=40
            )

        try:
            result = response.json()
        except Exception:
            return {
                "ok": False,
                "description": (
                    f"Invalid Telegram response. "
                    f"HTTP {response.status_code}"
                )
            }

        if response.status_code != 200:
            result["ok"] = False
            result["_http_status"] = response.status_code

        return result

    except requests.exceptions.Timeout:
        return {
            "ok": False,
            "description": "Telegram connection timed out."
        }

    except requests.exceptions.RequestException as e:
        return {
            "ok": False,
            "description": f"Telegram network error: {e}"
        }

    except Exception as e:
        return {
            "ok": False,
            "description": str(e)
        }


def send_message(chat_id, text, keyboard=None):
    data = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML"
    }

    if keyboard:
        data["reply_markup"] = keyboard

    result = tg_call("sendMessage", data)

    if not result.get("ok"):
        print("Send message error:", result.get("description"))


def edit_message(chat_id, message_id, text, keyboard=None):
    data = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML"
    }

    if keyboard:
        data["reply_markup"] = keyboard

    result = tg_call("editMessageText", data)

    if not result.get("ok"):
        print("Edit message error:", result.get("description"))


def answer_callback(callback_id):
    tg_call("answerCallbackQuery", {
        "callback_query_id": callback_id
    })


# ================= KEYBOARDS =================

def main_keyboard():
    return {
        "inline_keyboard": [
            [
                {
                    "text": "⚽ Match Prediction",
                    "callback_data": "predict"
                }
            ],
            [
                {
                    "text": "📊 Team Form",
                    "callback_data": "form"
                },
                {
                    "text": "🏆 League Table",
                    "callback_data": "table"
                }
            ],
            [
                {
                    "text": "📅 Finished Matches",
                    "callback_data": "finished"
                }
            ],
            [
                {
                    "text": "📚 Prediction History",
                    "callback_data": "history"
                }
            ],
            [
                {
                    "text": "ℹ️ Help",
                    "callback_data": "help"
                }
            ]
        ]
    }


def competition_keyboard(action):
    buttons = []

    for code, name in COMPETITIONS.items():
        buttons.append([{
            "text": name,
            "callback_data": action + "|" + code
        }])

    buttons.append([{
        "text": "⬅️ Main Menu",
        "callback_data": "home"
    }])

    return {"inline_keyboard": buttons}


def team_keyboard(teams, action, page=0):
    per_page = 12
    start = page * per_page
    selected = teams[start:start + per_page]

    buttons = []

    for team in selected:
        buttons.append([{
            "text": team["name"][:55],
            "callback_data": action + "|" + str(team["id"])
        }])

    navigation = []

    if page > 0:
        navigation.append({
            "text": "⬅️ Previous",
            "callback_data": f"page|{action}|{page-1}"
        })

    if start + per_page < len(teams):
        navigation.append({
            "text": "Next ➡️",
            "callback_data": f"page|{action}|{page+1}"
        })

    if navigation:
        buttons.append(navigation)

    buttons.append([{
        "text": "🏠 Main Menu",
        "callback_data": "home"
    }])

    return {"inline_keyboard": buttons}


# ================= DATA FUNCTIONS =================

def get_teams(comp):
    data = fd_get(f"/competitions/{comp}/teams")

    if "_error" in data:
        return None, data["_error"]

    teams = []

    for team in data.get("teams", []):
        if team.get("id") and team.get("name"):
            teams.append({
                "id": team["id"],
                "name": team["name"]
            })

    return teams, None


def get_finished_matches(team_id):
    data = fd_get(
        f"/teams/{team_id}/matches",
        {
            "status": "FINISHED",
            "limit": 100
        }
    )

    if "_error" in data:
        return None, data["_error"]

    matches = []

    for match in data.get("matches", []):
        score = match.get("score", {}).get("fullTime", {})

        home = match.get("homeTeam", {})
        away = match.get("awayTeam", {})

        if score.get("home") is None:
            continue

        if score.get("away") is None:
            continue

        matches.append({
            "home": home.get("name", "Home"),
            "away": away.get("name", "Away"),
            "home_id": home.get("id"),
            "away_id": away.get("id"),
            "home_goals": int(score["home"]),
            "away_goals": int(score["away"]),
            "date": match.get("utcDate", "")[:10]
        })

    matches.sort(
        key=lambda x: x["date"],
        reverse=True
    )

    return matches, None


def team_form(team_id):
    matches, error = get_finished_matches(team_id)

    if error:
        return None, error

    if not matches:
        return None, "No finished matches available."

    matches = matches[:10]

    wins = 0
    draws = 0
    losses = 0
    gf = 0
    ga = 0

    for match in matches:
        is_home = str(match["home_id"]) == str(team_id)

        if is_home:
            scored = match["home_goals"]
            conceded = match["away_goals"]
        else:
            scored = match["away_goals"]
            conceded = match["home_goals"]

        gf += scored
        ga += conceded

        if scored > conceded:
            wins += 1
        elif scored == conceded:
            draws += 1
        else:
            losses += 1

    n = len(matches)

    return {
        "played": n,
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "gf": gf,
        "ga": ga,
        "avg_gf": gf / n,
        "avg_ga": ga / n
    }, None


# ================= PREDICTION ENGINE =================

def poisson(mean, goals):
    if mean <= 0:
        return 0

    return (
        math.exp(-mean)
        * mean ** goals
        / math.factorial(goals)
    )


def make_prediction(home_id, away_id):
    home_form, error = team_form(home_id)

    if error:
        return None, error

    away_form, error = team_form(away_id)

    if error:
        return None, error

    home_xg = (
        (home_form["avg_gf"] + away_form["avg_ga"]) / 2
    ) * 1.08

    away_xg = (
        (away_form["avg_gf"] + home_form["avg_ga"]) / 2
    ) * 0.92

    home_xg = max(0.15, min(home_xg, 4.5))
    away_xg = max(0.15, min(away_xg, 4.5))

    grid = []

    home_win = 0
    draw = 0
    away_win = 0

    over15 = 0
    over25 = 0
    over35 = 0
    btts = 0

    for h in range(9):
        for a in range(9):
            probability = (
                poisson(home_xg, h)
                * poisson(away_xg, a)
            )

            grid.append((h, a, probability))

            if h > a:
                home_win += probability
            elif h == a:
                draw += probability
            else:
                away_win += probability

            if h + a >= 2:
                over15 += probability

            if h + a >= 3:
                over25 += probability

            if h + a >= 4:
                over35 += probability

            if h > 0 and a > 0:
                btts += probability

    total = home_win + draw + away_win

    if total:
        home_win /= total
        draw /= total
        away_win /= total

    grid.sort(
        key=lambda x: x[2],
        reverse=True
    )

    return {
        "home_xg": home_xg,
        "away_xg": away_xg,
        "home": home_win,
        "draw": draw,
        "away": away_win,
        "over15": over15,
        "over25": over25,
        "over35": over35,
        "btts": btts,
        "scores": grid[:5]
    }, None


# ================= HISTORY =================

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return []

    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    except Exception:
        return []


def save_history(home, away, prediction):
    history = load_history()

    history.append({
        "date": datetime.now().isoformat(),
        "home": home,
        "away": away,
        "home_probability": prediction["home"],
        "draw_probability": prediction["draw"],
        "away_probability": prediction["away"],
        "home_xg": prediction["home_xg"],
        "away_xg": prediction["away_xg"],
        "top_score": [
            prediction["scores"][0][0],
            prediction["scores"][0][1]
        ]
    })

    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=2, ensure_ascii=False)

    except Exception as e:
        print("History save error:", e)


# ================= USER STATE =================

def set_state(chat_id, **kwargs):
    if chat_id not in USER_STATE:
        USER_STATE[chat_id] = {}

    USER_STATE[chat_id].update(kwargs)


# ================= COMMANDS =================

def start_command(chat_id):
    text = (
        "⚽ <b>SUPER FOOTBALL AI</b>\n\n"
        "Welcome to your football analysis assistant!\n\n"
        "📊 Match Predictions\n"
        "📈 Team Recent Form\n"
        "🏆 League Tables\n"
        "📅 Finished Matches\n"
        "📚 Prediction History\n\n"
        "Choose an option below:"
    )

    send_message(chat_id, text, main_keyboard())


def help_command(chat_id):
    text = (
        "⚽ <b>SUPER FOOTBALL AI HELP</b>\n\n"
        "/start - Main menu\n"
        "/predict - Predict a match\n"
        "/form - Team recent form\n"
        "/table - League table\n"
        "/finished - Finished matches\n"
        "/history - Prediction history\n"
        "/help - Help\n\n"
        "Predictions are statistical estimates, "
        "not guaranteed outcomes."
    )

    send_message(chat_id, text, main_keyboard())


def history_command(chat_id):
    history = load_history()

    if not history:
        send_message(chat_id, "No predictions saved yet.")
        return

    text = "📚 <b>RECENT PREDICTIONS</b>\n\n"

    for item in reversed(history[-5:]):
        home = html.escape(str(item["home"]))
        away = html.escape(str(item["away"]))

        text += (
            f"⚽ <b>{home} vs {away}</b>\n"
            f"Home: {item['home_probability']*100:.1f}%\n"
            f"Draw: {item['draw_probability']*100:.1f}%\n"
            f"Away: {item['away_probability']*100:.1f}%\n\n"
        )

    send_message(chat_id, text, main_keyboard())


def table_command(chat_id, comp):
    data = fd_get(f"/competitions/{comp}/standings")

    if "_error" in data:
        send_message(chat_id, data["_error"])
        return

    standings = data.get("standings", [])

    if not standings:
        send_message(chat_id, "No league table data available.")
        return

    table = standings[0].get("table", [])

    text = (
        f"🏆 <b>{html.escape(COMPETITIONS[comp])}</b>\n"
        "<b>LEAGUE TABLE</b>\n\n"
    )

    for row in table[:20]:
        team_name = html.escape(
            str(row.get("team", {}).get("name", "Team"))
        )

        text += (
            f"{row.get('position')}. {team_name}\n"
            f"   P:{row.get('playedGames')} "
            f"W:{row.get('won')} "
            f"D:{row.get('draw')} "
            f"L:{row.get('lost')} "
            f"Pts:{row.get('points')}\n\n"
        )

    send_message(chat_id, text, main_keyboard())


def finished_command(chat_id, comp):
    data = fd_get(
        f"/competitions/{comp}/matches",
        {
            "status": "FINISHED",
            "limit": 10
        }
    )

    if "_error" in data:
        send_message(chat_id, data["_error"])
        return

    matches = data.get("matches", [])

    if not matches:
        send_message(chat_id, "No finished matches returned.")
        return

    text = (
        f"📅 <b>{html.escape(COMPETITIONS[comp])}</b>\n"
        "<b>FINISHED MATCHES</b>\n\n"
    )

    for match in matches[-10:]:
        home = html.escape(
            str(match.get("homeTeam", {}).get("name", "Home"))
        )
        away = html.escape(
            str(match.get("awayTeam", {}).get("name", "Away"))
        )

        score = match.get("score", {}).get("fullTime", {})

        text += (
            f"⚽ {home}\n"
            f"   {score.get('home')} - {score.get('away')}\n"
            f"   {away}\n\n"
        )

    send_message(chat_id, text, main_keyboard())


# ================= INTERACTIVE PREDICTION =================

def begin_prediction(chat_id, comp):
    teams, error = get_teams(comp)

    if error:
        send_message(chat_id, error)
        return

    if len(teams) < 2:
        send_message(chat_id, "Not enough teams returned.")
        return

    set_state(
        chat_id,
        action="prediction",
        competition=comp,
        teams=teams
    )

    send_message(
        chat_id,
        f"⚽ <b>{html.escape(COMPETITIONS[comp])}</b>\n\n"
        "Choose HOME TEAM:",
        team_keyboard(teams, "home")
    )


def show_team_form(chat_id, comp):
    teams, error = get_teams(comp)

    if error:
        send_message(chat_id, error)
        return

    set_state(
        chat_id,
        action="form",
        competition=comp,
        teams=teams
    )

    send_message(
        chat_id,
        "📊 Choose a team:",
        team_keyboard(teams, "formteam")
    )


def process_team_selection(chat_id, team_id, action):
    state = USER_STATE.get(chat_id, {})
    teams = state.get("teams", [])

    selected = next(
        (
            t for t in teams
            if str(t["id"]) == str(team_id)
        ),
        None
    )

    if not selected:
        send_message(chat_id, "Team not found. Please start again.")
        return

    if action == "home":
        set_state(
            chat_id,
            home_id=team_id,
            home_name=selected["name"]
        )

        send_message(
            chat_id,
            f"🏠 Home: <b>{html.escape(selected['name'])}</b>\n\n"
            "Now choose AWAY TEAM:",
            team_keyboard(teams, "away")
        )

    elif action == "away":
        home_id = state.get("home_id")

        if str(home_id) == str(team_id):
            send_message(chat_id, "Choose a different away team.")
            return

        send_message(chat_id, "⏳ Analyzing match... Please wait.")

        prediction, error = make_prediction(home_id, team_id)

        if error:
            send_message(chat_id, error)
            return

        home_name = state.get("home_name", "Home")
        away_name = selected["name"]

        save_history(home_name, away_name, prediction)

        text = (
            "⚽ <b>SUPER FOOTBALL AI PREDICTION</b>\n\n"
            f"<b>{html.escape(home_name)} vs "
            f"{html.escape(away_name)}</b>\n\n"
            "📊 <b>EXPECTED GOALS</b>\n"
            f"{prediction['home_xg']:.2f} - "
            f"{prediction['away_xg']:.2f}\n\n"
            "🏆 <b>1X2 PROBABILITIES</b>\n"
            f"Home Win: {prediction['home']*100:.1f}%\n"
            f"Draw: {prediction['draw']*100:.1f}%\n"
            f"Away Win: {prediction['away']*100:.1f}%\n\n"
            "⚽ <b>GOAL MARKETS</b>\n"
            f"Over 1.5: {prediction['over15']*100:.1f}%\n"
            f"Over 2.5: {prediction['over25']*100:.1f}%\n"
            f"Over 3.5: {prediction['over35']*100:.1f}%\n"
            f"BTTS: {prediction['btts']*100:.1f}%\n\n"
            "🎯 <b>MOST LIKELY SCORES</b>\n"
        )

        for h, a, p in prediction["scores"]:
            text += f"{h} - {a}: {p*100:.2f}%\n"

        text += (
            "\n⚠️ <i>Statistical estimates only. "
            "Not guaranteed results.</i>"
        )

        USER_STATE.pop(chat_id, None)

        send_message(chat_id, text, main_keyboard())

    elif action == "formteam":
        form, error = team_form(team_id)

        if error:
            send_message(chat_id, error)
            return

        text = (
            "📊 <b>TEAM RECENT FORM</b>\n\n"
            f"<b>{html.escape(selected['name'])}</b>\n\n"
            f"Played: {form['played']}\n"
            f"Wins: {form['wins']}\n"
            f"Draws: {form['draws']}\n"
            f"Losses: {form['losses']}\n"
            f"Goals For: {form['gf']}\n"
            f"Goals Against: {form['ga']}\n"
            f"Average Scored: {form['avg_gf']:.2f}\n"
            f"Average Conceded: {form['avg_ga']:.2f}"
        )

        USER_STATE.pop(chat_id, None)

        send_message(chat_id, text, main_keyboard())


# ================= CALLBACK HANDLER =================

def callback_handler(callback):
    answer_callback(callback["id"])

    message = callback.get("message", {})
    chat_id = message.get("chat", {}).get("id")
    message_id = message.get("message_id")

    data = callback.get("data", "")

    if not chat_id:
        return

    if data == "home":
        start_command(chat_id)
        return

    if data == "help":
        help_command(chat_id)
        return

    if data == "history":
        history_command(chat_id)
        return

    if data == "predict":
        edit_message(
            chat_id,
            message_id,
            "⚽ <b>Choose Competition</b>",
            competition_keyboard("pred")
        )
        return

    if data == "form":
        edit_message(
            chat_id,
            message_id,
            "📊 <b>Choose Competition</b>",
            competition_keyboard("form")
        )
        return

    if data == "table":
        edit_message(
            chat_id,
            message_id,
            "🏆 <b>Choose Competition</b>",
            competition_keyboard("table")
        )
        return

    if data == "finished":
        edit_message(
            chat_id,
            message_id,
            "📅 <b>Choose Competition</b>",
            competition_keyboard("finished")
        )
        return

    if data.startswith("page|"):
        parts = data.split("|")

        if len(parts) != 3:
            return

        action = parts[1]

        try:
            page = int(parts[2])
        except ValueError:
            return

        state = USER_STATE.get(chat_id, {})
        teams = state.get("teams", [])

        edit_message(
            chat_id,
            message_id,
            "Choose a team:",
            team_keyboard(teams, action, page)
        )
        return

    if "|" in data:
        action, value = data.split("|", 1)

        if action == "pred" and value in COMPETITIONS:
            begin_prediction(chat_id, value)
            return

        if action == "form" and value in COMPETITIONS:
            show_team_form(chat_id, value)
            return

        if action == "table" and value in COMPETITIONS:
            table_command(chat_id, value)
            return

        if action == "finished" and value in COMPETITIONS:
            finished_command(chat_id, value)
            return

        if action in ["home", "away", "formteam"]:
            process_team_selection(chat_id, value, action)


# ================= MESSAGE HANDLER =================

def message_handler(message):
    chat_id = message["chat"]["id"]
    text = message.get("text", "").strip()

    if not text:
        return

    command = text.split()[0].lower().split("@")[0]

    if command == "/start":
        start_command(chat_id)

    elif command == "/help":
        help_command(chat_id)

    elif command == "/predict":
        send_message(
            chat_id,
            "⚽ Choose a competition:",
            competition_keyboard("pred")
        )

    elif command == "/form":
        send_message(
            chat_id,
            "📊 Choose a competition:",
            competition_keyboard("form")
        )

    elif command == "/table":
        send_message(
            chat_id,
            "🏆 Choose a competition:",
            competition_keyboard("table")
        )

    elif command == "/finished":
        send_message(
            chat_id,
            "📅 Choose a competition:",
            competition_keyboard("finished")
        )

    elif command == "/history":
        history_command(chat_id)

    else:
        send_message(
            chat_id,
            "Use /start to open the main menu.",
            main_keyboard()
        )


# ================= UPDATE LOOP =================

def process_updates():
    global offset

    print("Telegram polling started...")

    while True:
        try:
            result = tg_call(
                "getUpdates",
                {
                    "offset": offset,
                    "timeout": 25,
                    "allowed_updates": [
                        "message",
                        "callback_query"
                    ]
                }
            )

            if not result.get("ok"):
                print(
                    "Telegram polling error:",
                    result.get("description", "Unknown error")
                )
                time.sleep(5)
                continue

            for update in result.get("result", []):
                offset = update["update_id"] + 1

                if "message" in update:
                    message_handler(update["message"])

                elif "callback_query" in update:
                    callback_handler(update["callback_query"])

        except KeyboardInterrupt:
            print("\nBot stopped.")
            break

        except Exception as e:
            print("Polling error:", e)
            time.sleep(5)


# ================= START BOT =================

if __name__ == "__main__":

    print("=" * 55)
    print("SUPER FOOTBALL AI - TELEGRAM BOT V1.1")
    print("=" * 55)

    print("\nEnter credentials locally.")
    print("Never share API tokens in chat.\n")

    BOT_TOKEN = input(
        "Enter NEW Telegram Bot Token: "
    ).strip()

    FD_TOKEN = input(
        "Enter football-data.org API Token: "
    ).strip()

    if not BOT_TOKEN or not FD_TOKEN:
        print("Missing credentials. Closing.")
        raise SystemExit

    print("\nTesting Football API...")

    test = fd_get("/competitions")

    if "_error" in test:
        print("Football API connection failed:")
        print(test["_error"])
        raise SystemExit

    print("FOOTBALL API CONNECTED!")

    print("\nTesting Telegram Bot...")

    bot_info = tg_call("getMe")

    if not bot_info.get("ok"):
        print("Telegram connection failed.")
        print("Reason:", bot_info.get("description", "Unknown error"))
        print("HTTP:", bot_info.get("_http_status", "Not available"))
        raise SystemExit

    bot_username = bot_info.get("result", {}).get("username", "Unknown")

    print("BOT CONNECTED:", bot_username)

    print("\n" + "=" * 55)
    print("SUPER FOOTBALL AI BOT IS RUNNING!")
    print("Open your bot in Telegram and send /start")
    print("Keep Pydroid running.")
    print("=" * 55)

    process_updates()