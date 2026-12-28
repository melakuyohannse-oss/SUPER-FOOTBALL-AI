# ============================================================
# SUPER FOOTBALL AI
# COMPLETE ALL-IN-ONE FLASK WEB APP + ADMIN ANALYTICS\n# UPDATE 65 — SFAI OWN HISTORICAL DATA ARCHIVE
# UPDATE 71 — SFAI AUTOMATIC DATA COLLECTOR
# UPDATE 70 — SFAI FOOTBALL DATABASE CORE
# UPDATE 69 — SFAI LOCAL H2H + LICENSED PLAYER PHOTO ARCHIVE\n# PYDROID 3 COMPATIBLE
# ============================================================

import os
import json
import math
import time
import threading
import re
import html
import unicodedata
import sqlite3
import uuid
import hmac
import secrets
import requests
import xml.etree.ElementTree as ET

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import wraps, lru_cache
from flask import (
    Flask, request, render_template_string, jsonify,
    g, redirect, url_for, abort, session as login_session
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

# UPDATE 65: SFAI-owned historical football archive (independent of analytics DB).
SFAI_FOOTBALL_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sfai_football.db")

# API credentials (replace with newly rotated keys after testing)
FD_TOKEN = os.getenv("FD_TOKEN", "").strip()
API_FOOTBALL_KEY = os.getenv("API_FOOTBALL_KEY", "").strip()
ADMIN_PASSWORD = os.getenv("SUPER_FOOTBALL_ADMIN_PASSWORD", "SuperBetET@2026#Admin").strip()
app = Flask(__name__)

# Public canonical origin. Set SITE_URL in Render if the deployment domain changes.
SITE_URL = os.getenv("SITE_URL", "https://super-football-ai.onrender.com").strip().rstrip("/")
SFAI_PUBLIC_PAGES = {
    "/": ("SFAI | AI Football Predictions, Match Analysis & Live Scores", "SFAI (SUPER FOOTBALL AI) provides AI-powered football match predictions, league tables, upcoming fixtures, live scores, team analysis and football statistics."),
    "/multiple": ("Multiple Match Predictions | SFAI", "Analyze multiple football fixtures with AI-powered probabilities, goal markets and match insights."),
    "/team": ("Team Analysis & Statistics | SFAI", "Explore football team form, performance statistics and AI-powered team analysis."),
    "/h2h": ("Head-to-Head Football Analysis | SFAI", "Compare football teams with head-to-head records and match performance data."),
    "/table": ("Football League Tables | SFAI", "View football league standings, points, wins, draws, losses and goal statistics."),
    "/finished": ("Finished Football Matches | SFAI", "Review completed football matches, scores and results."),
    "/fixtures": ("Upcoming Football Fixtures | SFAI", "Discover upcoming football fixtures across supported leagues with kickoff times and team information."),
    "/live": ("Live Football Scores | SFAI", "Follow live football scores and match status from supported competitions."),
    "/history": ("Prediction History | SFAI", "Review saved SUPER FOOTBALL AI match predictions and historical performance."),
    "/accuracy": ("Prediction Accuracy | SFAI", "Track prediction performance, evaluated results and historical accuracy metrics."),
    "/intelligence": ("Global Football Intelligence | SFAI", "Explore SFAI match intelligence, team form, market comparison and verified prediction performance."),
    "/arena": ("SFAI Prediction Arena | SFAI", "Join the SUPER FOOTBALL AI Prediction Arena, submit score predictions and compare results."),
}

@app.context_processor
def inject_public_seo():
    path = request.path if request else "/"
    title, description = SFAI_PUBLIC_PAGES.get(
        path,
        ("SFAI | Football Intelligence", "SFAI (SUPER FOOTBALL AI): AI-powered football analysis, match predictions and football data.")
    )
    canonical = SITE_URL + path if path in SFAI_PUBLIC_PAGES else SITE_URL + "/"
    return {
        "seo_title": title,
        "seo_description": description,
        "seo_canonical": canonical,
        "seo_url": SITE_URL,
        "seo_is_public": path in SFAI_PUBLIC_PAGES,
    }


# ============================================================
# SFAI UPDATE 40 — INSTALLABLE PWA + SAFE OFFLINE APP SHELL
# ============================================================
import base64 as _sfai_base64

_SFAI_PWA_ICON = _sfai_base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAgAAAAIACAYAAAD0eNT6AAAmXklEQVR42u3deZBd53kf6N+9txvd2LuxL2wA3Y2FBNAkRIIkQFMLZVMkrZ0kaEWRPcl4ixM7KbkSV+KMnViOJ5U48TgznnjVeKSSEkmULZKiqYWiRYkcWiJIirJIgBt2Yl8bWwO93fkDoiXZMpe+vdy+53mqVCqVyIuL75zzvb/v/c49p1RpXVgNAFAoZUMAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAACAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAMD4ajIEjWvo4UMGAahZ5W2LDEIDKlVaF1YNgwIPICAIACj2AEKBAICCDyAQCAAo+gDCgACAog8gDAgAKPoAwoAAgMIPIAgIAIo+AMKAAKDwAyAICAAKPwCCgACg8AMgCAgACv8b1nrnJgcIqNmFz35DEBAAqLfCr8gDwoEgIAAUoPgr+IBAIAQIAAUo/Ao+IBAIAgJAQQq/og8IA4KAAFCQ4q/oA8KAECAAFKT4K/oAYx8GhAABQOEHEAQQAMa/+Cv8ABMbBIQAAWDcir+iD1BfYUAIEADGfNWv+APUb0eg6EGg8AHAqh9AN0AAUPwVfoCCBYGihoDCBoDRLP4KP8DkDgJFDAFlxV/xB5iMRnP+LeIr3QvXARitg6zwAzReN6BInYBCdQAUfwDdAJ2AggUAxR9ACBACvqcQWwCjcTAVfoDJYzS2BBp9O6DhOwCKP4BugE5AwQKA4g8gBAgBP1zDbgHUetAUfoDGUeuWQCNuBzRkB0DxB2A05/VG7AQ0XABQ/AEQAgoWABR/AISAggUAxR8AIaCgHQDFHwDzfoECQC1pzEkAIAQUsQsw6QOA4g+AEFCwAKD4AyAEFLQDoPgDoC4UKAAU6ZWNAKhHAkC0/gGory7AZAwBky4AKP4ACAEF7QAo/gCoFwUKAPb9AVCndACkOQDUjUYPACNNVYo/AONZPyZLF2BSBADFHwAhoKAdAACgQAHA6h8AXQAdAMUfAHWl0QOAn/0BMJnVcx1ruA6A1T8A6sskDgBW/wDoAugAWP0DoM40egCw+gdAF0AHwOofAPWm0QPASFKS4g9AvYeAeusCeBIgABSQAAAAAsDE0v4HYLKY7NsAOgAAoANg9Q8ARegC6AAAgA5AY6cu4Af1PfG/GAQoaD2qiwDgyX8AFEk91D1bAFDk1f/+u3UBoKAmZQDQ/gdAXZrkAUD7HyZu9Z9EFwAKWv9sAQBAAU26AKD9D6O4+n+FLgAUrj5NaADQ/gegyCayDtoCgKKv/nUBoJAmVQDQ/gdAndIBAEabLgDoAIw1+/8wvl61/Q9MmImqhzoAAKADUL/s/8M4rf5tA0Ah6pUOAADoAACFXv3rAoAAMJbcAAgAE1sXJ0UHwP4/jOPqXxcAClG3bAEAQAEJAGD1rwsAAgCMcUECXCcIAJjcANcHAgCNPrHtv1tLebzHezQ4Zq4RBABQUKDOAxvUawB4o7919BPABp3chIDJVUwcL9cHb9gbrV/j/SwAHQB0AsDKHx0AGOcJ7rshQBCYBAVFYBvV4/R6rw0YK02GgHroBLwyKU7d+DHjgZAGOgAUaqKz4qn/wuIYuSYQAECBASt/BAAYvclOCBDSXA/GGwEARQarS8cGBACKNOEJAbgWXAsIAOgEUEcrTMfFyh8BAMZ80lNscB24DhAA0AmgTlaZjomVPwIAjMvEp+DgGnANIACgE6DY1MFK0/Gw8kcAwOQ3bpOf9wdQZ+f+RJz/IABQ2E5AkSfCulptOg5W/ggAWP0rPjjvnfcIAGAyRPEHAQAToRDQsMXH+BtzBAAwIaL4gwCAyVAIKEoBMvbGHAEATIoo/iAAYEIUAopShIy7MUcAABMjij8IAJgUhQBjbsyNOQIAmBxR/EEAwMQ4TiFAEBC6Xuv8nuznOLxeTYaAIhWlVyb5qRs/JnRhnNEBgEJNkFZKOLdBAKC43YDJMFFO6sJkjEEAwApJgcJ57bxGAACTZVGKk/EFAQCrJEUK57RzGgEATJhFKVDGFgQArJQUKpzPzmcEADBpFqVIGVcQALBaUqxwLjuXEQDAxIniDwIAJs36CwHjGQQaetzHOVRN6uf6C7OMA+8CgNeYPF8pJpPp/QECrMIPOgCYPCfJKqoQ424cdQEQAMAkiuIPAgAm0EKHAL9PN4YCLAIAmEhR/EEAwCTa6CGgkONu/IRXBAAwmaL4gwCAiVQIMHbOWecsAgA09oSqiCn+IABgMrWqwvnqfEUAgEafVBUyYwYCAFZTDVbQrK5G/zx1ruoCIABA3U+srzW5KmavvxD9zVgZLxAAsPq3wnKO4hxFAIBJNcEqasYJBACsrKyycH46P5kQTYYAxnmSVdiMEegAYHVVrAKHcdIFQAAAxQ3jAwIAVv+ALgACAAAgAGD1D+gCIAAAAAIAVv+ALgACAAAgAGD1D+gCIAAAAAKA1T+ALoAAAAAIAFj9A7oACAAAgACA1T+gC4AAAAAIAACAAMA4m7rxY8nSLQYCqM3SLZfmEwQAAEAAAAAEAABAAGBCuQ8AqIn9fwEAABAAAAABgHpmGwAYEe1/AQAAEAAAAAEAABAAqEvuAwDeEPv/AgAAIAAAAAIAk4ltAOB10f4XAAAAAQAAEAAAAAGAScF9AMCrsv8vAAAAAgAAIAAAAAIAk4r7AIAfyv6/AAAACAAAgABAI7ANAPwA7X8BAAAQAAAAAQAAEACY1NwHACSx/y8AAAACAAAgANCYbANAwWn/CwAAgAAAAAgAAIAAQENxHwAUlP1/AcAQAIAAAAAIABSBbQAoGO1/BAAAEAAAAAEAABAAaGjuA4CCsP+PAAAAAgAAIABQRLYBoMFp/yMAAIAAAAAIAACAAEChuA8AGpT9fwQAAEAAAAABAGwDQMPR/kcAAAAEAAAQAAAAAYBCcx8ANAj7/wgAAIAAAAACAPxdtgFgktP+RwAAAAQAABAAAAABAL6P+wBgkrL/jwAAAAgAAIAAAAACAPwQ7gOAScb+PwIAACAAAAACAK+fbQCYJLT/EQAAAAEAABAAAEAAgNfBfQBQ5+z/IwAAAAIAACAAMHK2AaBOaf8jAAAAAgAAIAAAAAIAI+A+AKgz9v8ZgSZDQC2TDgACAEXrAgAwadkCAAABAAAQAACAhuQeAMZM373TDAKMgqnvPW8QEABQ+KGo15QggACAwg+CANTEPQAo/uB6QwAAkxG47hAAwCQErj8EAABAAMDqwyCA6xABAAAQALDqAFyPCAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgAAAAAgAAIAAAAAIAAAgAAAAAgAAIAAAAAIAACAAAAACAAAgANBwpr73vEEA1yMCAAAgAGDVAbgOEQAAAAEAqw/A9YcAgEkIcN0hAGAyAlxvjLkmQ8BoT0p9904zGKDwIwAgCAAKPwIAJi0AJpx7AABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAAAQAAEAAAAAEAABAAAAAJrUmQ0DdKpVSnX9Zhhdeluq8JanOWZDq9NmpzpiVtExLtakpaWpOqtVkoD+lwYFkoD8Z7E9poD8525vS6ZMpnTmZ0plTl/6791hKp45d+ncABACoD9XWaRlec3WGVm9IOlZl1aI5WT+3Natmt6RrVksWTmvO/NamzG6ppKVSSkullOFqcmGomguDw+kbGs6FwWrODQ7lyPnBHDw/kEPnB3Pw3EAOnh/I3jP92XfqXErHDqZ0dH9KR/enfPRASof2pnSud8z+XoPX35LBt9+elCZf063yncfS/Pk/Hb1jPGtO+v/Rr6Y6Y/bofs/tT6T5c384YeM0Wse4dOJwWj76kUthFgQAGt3w4hUZuv4daVm/Mbcub887l8/KjyyekfaWymtP/KWkuVzKzObXN/GeHxzOC6euyPMnL+S5Uxfy3MkL+fbxvvQePpTyvpdSfvmllPe9lNKxg0lGp1Mw3L0un7m1OzcunjGpjsvJi0NZ33d2VD9z6E1vyT/Z1J1f27h49D6zWs3GzzTl1NfvTen4oYk5h0fpGN98X2tenLMw5cP7TAwIADTwin/e4gz82F1ZdtXV+dm18/ITq9ozrWlsV8nTmsrZMG9qNsyb+r3vkeSl3u48fnhDth45n8ePnMueI6dSefwraXr08w7UqCllaP2m3NndPrqr/1Ipd3S35496Nqfp4c8ZZhAAqN86UM7gje/K9Le/J79+9eL81OVzUimVJrAsJatmt2TV7Jb8w9VzkiQ7ei/mLcNDAsBorpKXr87azqW5or111D/7zu62/P76TWl6+J6MVucGBAAYzVX/1OkZuOOf5sZNV+f/enNH5k+tz9NwTmtTMoGhpBEN9dyQLaO8+n/F5e2tWbdiaV5YsSbl3c8ZbHgNfgbI+Bb/GbPT/6FfyS+880fyP9/RWbfFnzHQPCW54pq8v6ttzP6Iu1a2Zahns7EGAYC60jI1/f/gw/k3t16df3vNolhbF2z1v+ZNualz3piGvvd1taV0xcakucWAgwBAveh/38/mH735yvxiz3yDUcQA0LM5d65sH9M/Y15rU27qnJuhNVcbcBAAqIvJf8Obc9X11+cj1y82GAVUndGWGat7ckvHrDH/s7Z0t9sGAAGAupj8p05Pbr4rv3Pj0gm9058JDIDrN+XdnW1pqYz98X9Hx6zMWL0u1ZntBh4EACZ08r/u5nxg/ZKsaWs1GEU9B3o25a6V41OQp1RKeW9XW4bWbzLwIAAwYZqak41vt+9fYMOLlmVZV2euXTBt3P7Mu1baBoDXnJ4NAWO68lt5ZW7onJ+OGVNG5fOO9g3msUNn883D57P7TH/2nulPb/9Q+gaHc2FoOM3lUlor5bS1VLJgalMWT2/OqtmtWdXWkivnTs2KmVMclHFf/d8w6k/+ey3XzJ+W5V3Lc2DxipQP7nYQQABg3Fd/l1+T93W21fw5205cyP/x7SP5wouHUtr1XMp7n0/pxOFLb/brO5fSQH+mDPYnlaZcaGrOoanTc3DG7Dw9a04emLs41XlLMrxkRdoXLMjG+dPy1iUz8pYlM9I928/FxlS5nOF11+XO7rZx/6O3dLfnd3o2CwAgADAhAWDZqppfjvLpl07mX3/1pQz/5Z9lyl8/9upvSRscuPRa4AvnUzp59O/83+emz85Xl63KQ51rM9y5Nis6luRdK2blXctnp2fu1Lofz5vvezHPnrgwrn9m5aW/Hvnx7+7JdZ2LsnwCOi93drflv669LvnKZ5LhIRcjCACMl+rsuVmwYH4um9E84s/YeuR8fuXB7Sn/6X9M5dTRmr9T6VxvKtufSGX7E0mS/QuX5fcvvzq/d8W1ubx7WT6wqj13dLVdegxwnZry0Y9MmjfFDfVszpYJWP0nSceMKbm+a2GeXNmT8gtPuyBBAGDcAsCchVlVY4v9vzx9OPnS/0xpFIr/D1M+vDflw3vT9LV7sqNjVT5y1Y3533uuz/tXz8vtY/jI2kIc/9Zpabr8TXnXitkj/ozT/UOZNaUy4n9/S3d7Hu/ZLACAAMC4FoC2eVlWQ+v33MBwHt1zPC3Pf2tcvm9534sp73sx1Yfuzmff9JZ8umdzynuedyBHaHjttbmts72mAv7x50/ktmWzRnyvxjtXzM6vrtmQ6tTpKfWdc1BAAGBcAsDUGZnbOvLJ/+D5geT0yWRocFy/d6nvbJoeeyBNjz3gINZgqGdzzb/9v3fXqfQPV/PLVy0Y0b8/s7mc27rm5P6116by5MMOCnz/oscQMGaap2Ra08hPsXIpXsc7WcNf+4LMXbkmb6nhBtAdvRfz7JEzuW/XqZq+y5butgz13OCggADAuKlU0lweeQHvmDEl0xcsTHXaTGM52Vb/V96Q27va0lTD8b93d28q3/p6XtxzIM+dHPkvH968ZEbmd69Kde4iBwYEAMbF4EAuDFVH3kAol7Jl1dwMvu39xnJSKWVo/aZsqfHhP/ftOpXKtq2pbH8i9+3uHXkOLZVyhxcEgQDAOLrQl96Ltf3++l9fvShX/tgtGXjvz6Y6fZYxnQSGl63K5SuWZu2ckb/74bmTF/Li3oMp79+Z8ratuXdXb03f6c7uV94NYEsJBADGfh145mT2n+uv6TNmNpfz2Vs78/M/8c7kn//nDLz7H2e4a11Scf9qvRqNm//u292byratSaopH9qT3XterukBSJe3t2bdiqUZXrHGAYLvMosyduny+KG8eOpizZ8ztamc/23jovxiz/x85qXL8hd7fixP7j+R7Hsp5X0vpXxgZ0oH96R04bxBn/AZpTm5YmPeX+MzFO7d1Zvytq1/878r27fm3l1rs27OyPfxt6xsy0d6Nqe8+znHCQQAxrQDcPRAdhw/U/PDXF7R1lLJz62bl59bNy8nL67I44fX5PEj5/LU0b48c6Iv548eTvngnpQO7kn50O6UDu1tyFDQ/9O/Pj7H7+SRtHz0I0n/6w9xQ2uuzls752fB1JFPLd853pfde/al5dCe7wWAbU/kvl3vy69eM/IA8P6utvzmFRuTL37y1R8nDQIA1Kg6nOx5IQ8fWJn31PA0uB+mvaWSW5bNyi3LLt0XMFxNdpxemb8+dnW+fbwvf328L88cP5++I4dS3r8j5Zd3pLzn0guEJrMH37Nq3P6s2+5/KdvnLn5DL9MZnd/+v9L+/74wcmRf9u3Zm6ePLcuGeSN7Z8O81qbc1Dk3D6+5OpVnvuH6RAAwBIylyvNP5d6dN4x6APjbyqVk1eyWrJrdkju+++z54Wry/KmVefLo1XniyPk8evBsDh44lPLOZ1J57lsp79meDA87SKOV92bMzvTV6/OOZbX9bPPzu3tT2b71755L27fmvl3rRxwAkuTO7vY81HODAAACAGMeALZtzZd3HM2B65dkyfTmcf2zy6XkivbWXNHemg+tnpMk2dHbma+8vD5/see2PLXnaErPfCNN334kpSP7HawaDa3blHd3tae1MvJ7i586ej4v796Tlh9yPCrbnsh9u2/Pr127eMT38t/SMSszVq/LxZltKZ055aBRaH4FwNjqv5DSE1+99FKfOtA9uyU/v25e7vvx7jz+U9fkwz/3wcz7F7+V/n/w4Qwvd4d4TQFgFN7898Pa/68oHTuQg7t358kjI7+vY0qllPd2vfKTQBAAYEw1PfZA7v723mw9Ul835C2Z3pxfvmpB/uqONfndn7olHf/036b/rl9Kdc5CB+0NGl64LB1dnblu4fQRf0Y1f3/7/3tdgK25t+ZHA3soEAgAjI+Lfan8xcfyi1/fl5M1PhhoTAJKuZQ7u9vyl+9dlX//wVvS9Au/kaGNb3fc3kgA6NmcLSvbanrMzuOHz+Xw7p0pHT/09weA7Vtz/+7eDI/8AZPZuGBalnetyPDiFQ4cAgCM+Yn24rdz8Eufy099ZXfODdTnjXfN5VJ+Zu28fOX2tVn/wZ/OwHv+Vw8cel0Ht5yhddfljq5aH/3bm8q2J171nymdOJKju3fmm4dre7WvLgAIAIznSvtr9+TpLz6QLV/ameMXBuv2ey6fOSV/fltXbn3nrem/4xeSssvkVVf/XeuzsXNRVsyaMuLPGKpWc/+ev3///wcmrW1b8/ndtT8auLr2uqRccQARAGBcVtlf+mSe+fNP5cfufTF/dehc3X7Plkopv//Wjrz9bT+SgVs+6MC9WvEehd/+/9Whczm+86WUTh19zX+2sv2J3L+7N0PVke8DdMyYkus6F2Z4ZY8DiAAA49YJePT+nPx/fjtbPvtU/tVj+3OiTrsBTeVS/vtbl6XjrTdnaM2bHLgfoto6LZXLN+TdNT7n4W8/+vfVlE4dy4mdtQfIu1baBkAAgPE/8XZty5Q//PV86pN35/q7t+U/PXU4x+owCMxoLue/3diRwZs/cOk59/yA4Ss25tbOuTU96nlwuJoH9pxKZfsTr//82V77GwLfuWJ2mtdsSHXqdAcSAWA8VN72xp7lfeGzntjVsC72pfnBT2Xw//w3+b2P/1mu+R/fyS89si+PHjxb013eo+3aBdPy4z2dGXrTWxyzv2Wo54bcWWP7/5GDZ9O744WUTp94/fPItifywJ5TGazhRJnZXM6tXXMyvPZaB5Ix8Ubr1xutjzoATHql3uNpfuDjKf+3f5l7/+iP8oGPfS3XfGZ7fuWx/fnyvtM5Uwe/Gvgn6+dl8Jq3x/vkv6faPj9zVq7J25bMqOlz7tv1+m7++4Fz5szJ9O54IY8cPFvTn31Xd1uGem5wMCkkv3GifoJA37k0ffPB5JsP5lT7gnxq1VX5H93rk46VWbtgdq5bOC0b50/LNQumpWPGlHH9btfMn5ZVXR3ZvXj5G3o5zmi7+b4X8+yJC+NzPE4eScvxg6+y+t+c27vb0lQeeSgaGK7mC3t6U97+5Bv+dyvbtua+XdfmpqUjf/fAm5fMyPzuVTk1d9GrPn8ABAAYrzBw8kiaHn8wefzBpFzJC4uW5bmOlfnY0u4ML+3K/AXzc813w8A186dlw7xpaamM7er8HR2z8gerrprQAJAkUz76kZQP75voI5Sh9Zuypbu29v9X95/J2Ze2Zcq5N76fX37uyXxhT2/+8w1L0zzCEFIplXJ7d1v+uGdzmh7+nAsPAQDqyvBQygd2pXxgV5IHkyS9M9vzlcu68+DSrgwv7U7zZZ3ZuHBGfmTxjNy6bFYub28d9a+xadH0/Pel3Y5HkuFlq7KmsyPr5tQ2zve+jof//L0R5Gxvzr60PQ/v78jNHbNG/B22dLfnD9ZvStPD9+TSA4lBAID67RCcOXnprvFX7hxvbsnWjpX5Zufa/Paaq9O5bGl+cs2cfHD1nMxsHp1bXa6cOzXVRR0GP6+8+Ke21f+FoeF8ed/pDNz2oQzc9qGaQkQtAeDy9tasW7E0Lyxfk/Ke5xxcBACYVAYuprzz2ZR3Ppumh+7Oy0s68x+u/dH87oZN+Y3rl9b8oJokmdfalKkzZ2V4SkvSf7HAs0ZzcsXG3F7jm/9aK+W8+A/X1cVfacvKtnzkys0CAIUyKX4F4KeAvOET+8CuNN/7J+n7g9/Ih+99Iv/3d46OyucunNac6oy2Qo/t0OoNeUvn/Cyc2jjrh/d3taV0xcakeYqLh8LUrQkJAOP9W0cKHAQO78uUT/yX/KdHd+S5k7XfPT+9qZxqc0uxA8CVN2RLjav/ejOvtSk3dc7N0JqrXTRMiImoi54DQMMrnetNvvnlfOKFEzV/VkulVOgnAlanz8701T25dfmshvu73dnd7pkAFGuBZAgoxIm+a1seP3y+5s/pH64mQwPFXf2vvz7v6mxLa6Xxpo5bOmZlxup1qc5sc8EgANQT9wFMTgPv/Zlc/PnfzND665PSxD1Fr3T21Ki8a6BvcDilgf7iBoCezdkyCjdU1qMplVLe29WWofWbXLgUol7pADC2BePya/LJD2zKVT/zz3Pxp/9dhldvyIQ8TrdlWmZNqf10P3VxKLnQV8hjObywI5d1deX6hY378pwt3d4QSHFM2G28lbctytDDHr1ZBDcsmpG3LZ2ZB3sW5L9esTLfeW5Hmr7xxVSefTwZHhqf4rVkRVbNru2hNReGhnPsbF9az50uZgDo2Zw7u9sa+m0IGxdMy/KuFTmweMWEP/GR4pioG+M9B4Bxc3PHzNzcMTOPblyU37tqdR55/uVUnv56Kk8/mtKZk2P3B5crGbr2R7NlZVtNH7Pv7MB331hXwKfFlcoZWnddzQ//mSxdgN/p2SwA0PAm1RaA+wAaw42LZ+RT7+jMQx+6Nj/5c/84Lb/82+m/65cu3ScwZZQf4VsuZ+C2D+Xma9fnHR213bn+7WN9KR/aW8zVf9e6XNO5OCtmNf7v5O/obkt17XVJueJipaHrlA4AE+by9tb81vVL8msbF+WBPZflvl035uG9JzL40rOp7NqW8u7tKR07OPKitWx1Bm+6Izdv3pDfe3Ptj/B96uj5lPfvKOSxuvTb//ZC/F2XzZiS6zoX5qmVPSm/8LQLlYY1oQHAfQAklx4Je3tXW27vasuZgY48vL8rjxy4KY8cPJu9h4+ndHhvyof2pXT8YEqnT6TUeyK5eP7S3fiDA0lTc6pTWpLpbRmeuzDVxSsytPLKdHatyIevWpDbR2nf+i9fPlPMR8W2TE3l8g15T+fswvyV71rZnq09mwUAxqUO6gC8Thc++4203ulnOo1qZnM5714xO+9ecanYHOkbzDMnevLM8b7sPN2f/Wf7s//cQE4PDKdvcDgXh4bTWilnWlM586c2pXt2S9a2t+ZHL5uZnrlTR+17PX2sL/v27E3Lkf3FW/1fsTG3ds7N7Cm1tcR/Y+vB/OGzx8blO//5bV3ZVMOvFd65YnZ+dc2GVKdOT6nvnAuT112fdABglCyY2pS3L52Zty+dOaHf4xMvnEjlmWLegzLUc0PurLH9X01y3+7etPzRv0vp2IEx/b6DN/x47r38Z2oKADOby7m1a07+Yu21qTz5sAuRhjThNwF6LwD17vD5gdy97VAqTxWvEFTb5qd91ZrctHRGTZ/zjUPncmjXrjEv/klS2fZ4Pr+7N4PDtf1aY0t3m0cD09D1b1I+CMivARhPv/XkoVS3PlTIVvBQz+a8v6s9TeXa7qK4Z9epS899GAelU8dyaueL+f8O1Xa83rJkRuZ3r0p1zkIXAQ1ZlzwJEF7F1w+czZ89tSNNj95fyL//0PpNuavG5ycMDldz/+5TqWx7fNy+d3nb1tyz61Rtq7NSKbd3t3kyIA2rLgKAbQDq0b6z/flnD+9J8/3/b1LA5/8Pd6zM6s6OrJ9T282UXztwNr07Xkyp9/j4zSnbtuYLu3vTP1TbNsCdf/No4JILgoare5O2A2AbgLF0pG8wP/mV3Tn9+U8U86d/uXTzX61PT0y+2/4fx9V/cunlT2d3PJeHD5yp6XOuaG/NuhVLM7x8jYuChqtHtgDgb9l9uj/ve2BHdt7zqVSe/GoxB6GpOdW1G3NHV20B4MLQcL6051TK27eO/wpr29bcs6u35s/ZstI2AI2pbgLASNohugD1r3ThfP5k+7EcPDcwKb7vn+88lXd8bnv2f/pP0vTYA4U9bkOrN+QtnQuycFpzTZ/z4L4zOf/isymdOzPuf4fyc0/my7tPpW9wuKbPeX9XW0prNybNU1zQjEodqpdtbx0AxlTzp343//FP7s61H38y7/vCzvzxtmPZfbr+9tO3n7yQn/jyrvzSn30zA3/8m6k8/Uihj9tQz+Zs6W6r+XPu2Tl+d///nfB5/kwu7Hg2D75cW/iY19qUmzrnZmjN1S5oGkpdPQhoJI8G9mTA+lY+vC/lBz6efPGTebpzbZ5c86b8+5U96V66MDctnZkbF0/P9QunZ9aU8X/xSjXJIwfO5qPbj+cvX9if8tc/n5ZvfS0ZHi70MatOn5Vpq3ty67LaXp50ZmA4D+09mcrz35q4OeXZrbl35+a8Z0VtjzG+s7s9D/VsLuzDoGi81X/dBQAa2PBQyju+k/KO7yQpZe+iZfnTrnX56PI1KXWsytqFs3L1/GnZMHdqrpw3NStnt6S5PPp3Xp/uH8rWI+fzlZfP5It7T+fI7p1peuKraX7mG5feK0CGL7867+xqz9Sm2hqEX9jTm6Hnv53yxb6JCwDPP5WH9p7M6f7LagqZt3TMyozV63Nx2oyUzp91kqADACNde5cP7Un50J7ksQeSciXPL16e55Z05hOLOzO8eHkqcxdm+ezWrJzdkuUzp2TJtOYsmd6c+VOb0tZSSduUSqY2ldNSKf9NUBgYrqZ/uJrzg8M5cWEwxy8M5kjfYHadvpgdp/uz7URfXjx6JqWDu1Pe+Wwqzz+VluPj8zKq8s5nc9cX1ySl2opq6cThtJw4PKbftXTiaD797KF8+sWTtX1Q/8VM2frQxJ5qF/sytPXhXJ5yav0pX+n4obS8ys9BJ9MxhiQpVVoXVuvtS43kDYG2ARpMuZLq3IUZnrso1dlzU501N5nZnur0mam2Tk+mTku1uSWpNF36T5IMDSZDgykN9ifnz6Z0/kxKZ0+ndPJISieOpHRsf8pHXi58ix+o3WRv/zdUABACAKjX4l+PAaAufwXgyYAANJJ6rGsN9TNAzwUAQJ2Z5AFAFwAAq38dAF0AANSXogQAXQAArP51AHQBAFBXihIARpqehAAAJrL413sX28uAAKCAJkUA0AUAwOq/oB0AIQAAxb+AAWAiDiIAin+jmlQBwM8CAVCndACkOQDUi6IEgFrSlRAAwFjVicnWpZ6UHQAhAADFv4ABYLIONgCNZ7LWo0I+CEgXAICi14VJHQBsBQAwkcV/MnejJ30HQAgAQPEvYAAQAgBQ/AsaACbyJADAvC8ATNIugJMBQPEv0uq/4ToAQgAAin8BA4AQAIDiX9AAIAQAoPi/tlKldWG1UQ/40MOHav6M1js3uXIAClr4G7X4N2wHYDQPmm4AgOIvAAgBACj+DaGhtwC+32hsByS2BAAavfAXofgXogMw2gdTNwBA8RcAhAAAFP9JqTBbAN9vtLYDElsCAI1Q+ItW/AvXARiLg6wbAKD46wAUuBOgGwAw+Qp/UYt/4QPAWIQAQQBgchT+Ihd/AWAMQ4AgAFC/hb/oxV8A0A0AsOoXABjLboAwADCxK37FXwCY0BAgCACMf+FX/AUAQQBA4UcAmPgQIAwAir7iLwAUPAQIA4Cir/gLAIKAMAAo+gq/AFD0ICAQAAq+wi8AFDwECASAgq/4CwCCgHAAFKLIK/wCgCAAUHAKvwAgCAAo/AgAggCAwo8AIAgAKPwIAMIAgKKPACAIACj8AgDCAICiLwAgDAAo+gIAwgCAoi8AIBAAKPgCAEIBoNgjACAgAAo8AgAAUG/KhgAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAEAAAAAEAAAQAAAAAQAAEAAAAAEAABAAAAABAAAQAAAAAQAAmFD/P3xA5aTO5+xgAAAAAElFTkSuQmCC")

@app.route("/manifest.webmanifest")
def sfai_pwa_manifest():
    manifest = {
        "id": "/",
        "name": "SFAI — SUPER FOOTBALL AI",
        "short_name": "SFAI",
        "description": "AI-powered football predictions, match analysis, fixtures and live scores.",
        "start_url": "/?source=pwa",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait-primary",
        "background_color": "#030817",
        "theme_color": "#030817",
        "categories": ["sports", "utilities"],
        "icons": [
            {"src": "/pwa-icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/pwa-icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"}
        ]
    }
    response = jsonify(manifest)
    response.headers["Content-Type"] = "application/manifest+json; charset=utf-8"
    response.headers["Cache-Control"] = "public, max-age=3600"
    return response

@app.route("/pwa-icon-192.png")
@app.route("/pwa-icon-512.png")
def sfai_pwa_icon():
    response = app.response_class(_SFAI_PWA_ICON, status=200, mimetype="image/png")
    response.headers["Cache-Control"] = "public, max-age=604800, immutable"
    return response

@app.route("/sw.js")
def sfai_service_worker():
    worker = r'''
const CACHE_NAME = "sfai-app-shell-v1";
const APP_SHELL = "/";
self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    try { await cache.add(new Request(APP_SHELL, {cache: "reload"})); } catch (_) {}
    await self.skipWaiting();
  })());
});
self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(key => key.startsWith("sfai-app-shell-") && key !== CACHE_NAME).map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});
self.addEventListener("fetch", event => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // Never cache APIs, admin pages, analytics, or dynamic match data.
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/admin") || url.pathname.startsWith("/auth")) return;
  if (req.mode === "navigate") {
    event.respondWith((async () => {
      try {
        const fresh = await fetch(req);
        if (fresh && fresh.ok && url.pathname === "/") {
          const cache = await caches.open(CACHE_NAME);
          cache.put(APP_SHELL, fresh.clone());
        }
        return fresh;
      } catch (_) {
        const cached = await caches.match(APP_SHELL);
        return cached || new Response("<h1>SFAI is offline</h1><p>Please reconnect to the internet to load live scores and predictions.</p>", {headers: {"Content-Type": "text/html; charset=utf-8"}, status: 503});
      }
    })());
    return;
  }
  if (url.pathname.startsWith("/static/")) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      const cached = await cache.match(req);
      if (cached) return cached;
      try {
        const fresh = await fetch(req);
        if (fresh && fresh.ok) cache.put(req, fresh.clone());
        return fresh;
      } catch (_) { return new Response("", {status: 504}); }
    })());
  }
});
'''
    response = app.response_class(worker, status=200, mimetype="application/javascript")
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.route("/robots.txt")
def sfai_robots_txt():
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /admin/\n"
        "Disallow: /api/\n"
        "Sitemap: " + SITE_URL + "/sitemap.xml\n"
    )
    response = app.response_class(body, status=200, mimetype="text/plain")
    response.headers["Cache-Control"] = "public, max-age=3600"
    return response

@app.route("/sitemap.xml")
def sfai_sitemap_xml():
    today = datetime.now(timezone.utc).date().isoformat()
    entries = []
    for path in SFAI_PUBLIC_PAGES:
        loc = html.escape(SITE_URL + path, quote=True)
        priority = "1.0" if path == "/" else "0.7"
        frequency = "daily" if path in ("/", "/live", "/fixtures") else "weekly"
        entries.append(
            "<url><loc>{}</loc><lastmod>{}</lastmod><changefreq>{}</changefreq><priority>{}</priority></url>".format(
                loc, today, frequency, priority
            )
        )
    xml = '<?xml version="1.0" encoding="UTF-8"?>' +           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +           "".join(entries) + "</urlset>"
    response = app.response_class(xml, status=200, mimetype="application/xml")
    response.headers["Cache-Control"] = "public, max-age=3600"
    return response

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
    # OpenFootball uses pt.1 for Portugal; por.1 is the ESPN competition ID.
    "PPL": "pt.1",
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

        # Public prediction arena. One anonymous signed-session player can
        # submit one editable pick per fixture until kickoff.
        connection.execute("""
            CREATE TABLE IF NOT EXISTS arena_profiles (
                player_id TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS arena_predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fixture_key TEXT NOT NULL,
                player_id TEXT NOT NULL,
                display_name TEXT NOT NULL,
                competition_code TEXT NOT NULL,
                competition_name TEXT NOT NULL,
                home_team TEXT NOT NULL,
                away_team TEXT NOT NULL,
                home_logo TEXT DEFAULT '',
                away_logo TEXT DEFAULT '',
                kickoff_utc TEXT NOT NULL,
                predicted_home INTEGER NOT NULL,
                predicted_away INTEGER NOT NULL,
                actual_home INTEGER,
                actual_away INTEGER,
                evaluated INTEGER NOT NULL DEFAULT 0,
                result_correct INTEGER NOT NULL DEFAULT 0,
                exact_correct INTEGER NOT NULL DEFAULT 0,
                points INTEGER NOT NULL DEFAULT 0,
                evaluation_source TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(fixture_key, player_id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_arena_fixture_kickoff
            ON arena_predictions(kickoff_utc, evaluated)
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_arena_player_points
            ON arena_predictions(player_id, points)
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS arena_ai_predictions (
                fixture_key TEXT PRIMARY KEY,
                competition_code TEXT NOT NULL,
                home_team TEXT NOT NULL,
                away_team TEXT NOT NULL,
                predicted_home INTEGER NOT NULL,
                predicted_away INTEGER NOT NULL,
                home_probability REAL,
                draw_probability REAL,
                away_probability REAL,
                confidence TEXT DEFAULT 'LOW',
                model_version TEXT DEFAULT 'SFAI-Arena-v1',
                evaluated INTEGER NOT NULL DEFAULT 0,
                actual_home INTEGER,
                actual_away INTEGER,
                result_correct INTEGER NOT NULL DEFAULT 0,
                exact_correct INTEGER NOT NULL DEFAULT 0,
                points INTEGER NOT NULL DEFAULT 0,
                evaluation_source TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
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

/* SFAI UPDATE 46 — PREMIUM HOME EXPERIENCE; existing APIs and page routes preserved */
body:has(.sfai-home-v46){background:radial-gradient(ellipse at 50% -12%,#14529a55,transparent 46%),linear-gradient(180deg,#040d20,#020713 70%,#01040c)}
body:has(.sfai-home-v46) .wrap{max-width:820px;padding:12px 14px 30px}
.sfai-home-v46{min-height:450px;padding:19px;border:1px solid #389dff77;border-radius:26px;background:linear-gradient(180deg,#030c1d22,#030b1bd9 52%,#030b1b),url('https://images.unsplash.com/photo-1522778119026-d647f0596c20?auto=format&fit=crop&w=1400&q=85') center/cover;box-shadow:0 18px 50px #005adc33,inset 0 1px #ffffff19}
.sfai-home-v46:before{background:radial-gradient(ellipse at 78% 58%,#00b5ff38,transparent 48%),linear-gradient(110deg,#020a1ae8,#020a1a1a 72%,#020a1a80)}
.home-brand-mark{width:43px;height:43px;display:grid;place-items:center;border-radius:14px;background:linear-gradient(145deg,#ffe27a,#c88a12);color:#09162c;font-size:29px;text-shadow:none;box-shadow:0 5px 18px #ffbe2348}
.home-brand-title{font-size:26px;letter-spacing:1.5px;font-style:normal;line-height:1}.home-brand-sub{font-size:9px;letter-spacing:1.7px;color:#b9d8f6;margin-top:4px}
.hero-bell{width:40px;height:40px;display:grid;place-items:center;border:1px solid #ffffff2a;border-radius:13px;background:#06172caa;font-size:20px}
.home-hero-content{position:relative;z-index:2;max-width:480px;margin-top:27px}
.home-live-label{display:inline-flex;align-items:center;gap:8px;padding:7px 10px;border:1px solid #40c8ff55;border-radius:30px;background:#062849aa;color:#a6eaff;font-size:9px;font-weight:900;letter-spacing:1.1px}
.home-live-pulse{width:7px;height:7px;border-radius:50%;background:#20e5a0;box-shadow:0 0 12px #20e5a0;animation:sfaiPulse46 1.8s infinite}
@keyframes sfaiPulse46{50%{opacity:.35;transform:scale(.78)}}
.home-tagline{text-align:left;margin-top:15px;font-size:10px;letter-spacing:1.5px;color:#ffd96b}
.home-hero-content h1{font-size:clamp(31px,7vw,48px);line-height:1.04;letter-spacing:-1.8px;margin:13px 0 10px;color:#fff;font-weight:950;text-shadow:0 5px 25px #0009}
.home-hero-content h1 em{font-style:normal;color:#72dcff}.home-hero-content p{max-width:355px;margin:0;color:#c1d5eb;font-size:12px;line-height:1.65}
.home-hero-actions{display:flex;gap:9px;flex-wrap:wrap;margin-top:19px}
.home-primary-action,.home-secondary-action{min-height:42px;display:inline-flex;align-items:center;justify-content:center;gap:12px;padding:0 15px;border-radius:12px;text-decoration:none;font-size:10px;font-weight:950;letter-spacing:.5px}
.home-primary-action{background:linear-gradient(100deg,#ffd34c,#ffb51b);color:#152033;box-shadow:0 7px 22px #e9a91e40}.home-primary-action span{font-size:16px}
.home-secondary-action{border:1px solid #8edfff70;background:#061b34bb;color:#d8f6ff}
.sfai-home-v46 .hero-player-art{height:105px;margin:0 -8px -3px;opacity:.4;mix-blend-mode:screen}.sfai-home-v46 .hero-bottom-copy{font-size:8px;letter-spacing:1.1px;color:#a8c6e5}
.home-stat-row{gap:9px;margin:13px 0 23px}.home-stat{position:relative;overflow:hidden;padding:14px 7px 12px 13px;border-radius:16px;border:1px solid #214b78;background:linear-gradient(145deg,#102846,#07152a);box-shadow:0 8px 22px #0004;text-align:left}
.home-stat:after{content:"";position:absolute;width:58px;height:58px;right:-23px;top:-25px;border-radius:50%;background:#168cff1b}
.home-stat strong{font-size:25px;color:#f5fbff;letter-spacing:-.7px}.home-stat small{font-size:9px;letter-spacing:1px;color:#83dfff}.home-stat span{display:block;margin-top:5px;font-size:8px;color:#8da8c7}
.section-head{margin:23px 2px 11px}.section-head h2{font-size:16px;letter-spacing:-.25px}.section-head>a{display:flex;align-items:center;gap:5px;color:#73dfff;font-size:9px}
.feature-match-card,.live-preview-card{border-radius:19px;border-color:#255783;background:linear-gradient(145deg,#102b4a,#071426);box-shadow:0 12px 30px #0005;padding:15px}
.feature-match-meta{font-size:9px;letter-spacing:1px}.feature-match-body{min-height:124px}.featured-team img{width:51px;height:51px}.featured-team b{font-size:12px}.featured-vs{font-size:17px}.featured-vs small{font-size:9px}
.feature-match-card .gold-cta{border-radius:12px;min-height:44px}
.global-board-home-link{min-height:76px;margin:14px 0 20px;padding:15px;border-radius:18px;border-color:#238bb9;background:linear-gradient(110deg,#0d3157,#07506b 58%,#10284a);box-shadow:0 12px 28px #007dff20}
.gbh-icon{width:42px;height:42px;display:grid;place-items:center;border-radius:13px;background:#ffffff12;color:#83eaff;font-size:25px}
.gbh-copy b{font-size:12px;letter-spacing:.65px}.gbh-copy small{font-size:9px;line-height:1.45}
.home-tools-grid{gap:9px}.home-tool{min-height:70px;padding:12px;border-radius:15px;border-color:#1b4774;background:linear-gradient(145deg,#102a48,#071426);transition:transform .18s,border-color .18s}
.home-tool:active{transform:scale(.98);border-color:#42caff}.home-tool .tool-icon{width:37px;height:37px;display:grid;place-items:center;border-radius:12px;background:#0c3a65;color:#7ce3ff;font-size:20px}
.home-tool b{font-size:11px}.home-tool small{font-size:9px}.live-preview-card{min-height:68px}
.home-bottom-links{gap:8px;margin:14px 0}.home-bottom-links a{border-radius:12px;border-color:#234a70;background:#0b1e35;color:#bcd6f1;padding:12px 4px;font-size:9px}
body:has(.sfai-home-v46) .app-bottom{background:#020814f5;border-top:1px solid #1a4774;backdrop-filter:blur(18px)}
body:has(.sfai-home-v46) .app-bottom a{font-size:9px;letter-spacing:.4px}
body:has(.sfai-home-v46) .app-bottom a.active{background:linear-gradient(180deg,#153b62,#0a1d34);color:#ffe078;box-shadow:inset 0 0 0 1px #3676a8}
@media(min-width:700px){body:has(.sfai-home-v46) .wrap{max-width:820px}.sfai-home-v46{min-height:470px;padding:23px 25px}.home-hero-content{margin-top:32px}.sfai-home-v46 .hero-player-art{height:125px}.home-stat{padding:17px}.home-tools-grid{grid-template-columns:repeat(4,1fr)}}
@media(max-width:390px){.sfai-home-v46{min-height:420px;padding:15px}.home-hero-content{margin-top:21px}.home-hero-content h1{font-size:30px}.home-primary-action,.home-secondary-action{font-size:9px;padding:0 11px}.home-stat{padding-left:9px}.home-stat strong{font-size:22px}}
/* Update 48 refinements */
.sfai-home-v46{isolation:isolate;display:flex;flex-direction:column;justify-content:flex-start}
.sfai-home-v46 .hero-player-art{pointer-events:none}
.home-stat{transition:transform .18s ease,border-color .18s ease}
.home-stat:active,.home-tool:active,.global-board-home-link:active{transform:translateY(1px) scale(.985)}
.feature-match-card{overflow:hidden}
.feature-match-body{display:flex;align-items:center;justify-content:space-around;gap:8px}
.featured-team{min-width:0;flex:1}
.featured-team b{overflow-wrap:anywhere}
.home-bottom-links a{flex:1;text-align:center;text-decoration:none}
@media(prefers-reduced-motion:reduce){.home-live-pulse{animation:none}.home-stat,.home-tool,.global-board-home-link{transition:none}}


/* SFAI UPDATE 48 — PREMIUM HOME DASHBOARD STYLES (public PAGE template) */
/* SFAI UPDATE 46 — PREMIUM HOME EXPERIENCE; existing APIs and page routes preserved */
body:has(.sfai-home-v46){background:radial-gradient(ellipse at 50% -12%,#14529a55,transparent 46%),linear-gradient(180deg,#040d20,#020713 70%,#01040c)}
body:has(.sfai-home-v46) .wrap{max-width:820px;padding:12px 14px 30px}
.sfai-home-v46{min-height:450px;padding:19px;border:1px solid #389dff77;border-radius:26px;background:linear-gradient(180deg,#030c1d22,#030b1bd9 52%,#030b1b),url('https://images.unsplash.com/photo-1522778119026-d647f0596c20?auto=format&fit=crop&w=1400&q=85') center/cover;box-shadow:0 18px 50px #005adc33,inset 0 1px #ffffff19}
.sfai-home-v46:before{background:radial-gradient(ellipse at 78% 58%,#00b5ff38,transparent 48%),linear-gradient(110deg,#020a1ae8,#020a1a1a 72%,#020a1a80)}
.home-brand-mark{width:43px;height:43px;display:grid;place-items:center;border-radius:14px;background:linear-gradient(145deg,#ffe27a,#c88a12);color:#09162c;font-size:29px;text-shadow:none;box-shadow:0 5px 18px #ffbe2348}
.home-brand-title{font-size:26px;letter-spacing:1.5px;font-style:normal;line-height:1}.home-brand-sub{font-size:9px;letter-spacing:1.7px;color:#b9d8f6;margin-top:4px}
.hero-bell{width:40px;height:40px;display:grid;place-items:center;border:1px solid #ffffff2a;border-radius:13px;background:#06172caa;font-size:20px}
.home-hero-content{position:relative;z-index:2;max-width:480px;margin-top:27px}
.home-live-label{display:inline-flex;align-items:center;gap:8px;padding:7px 10px;border:1px solid #40c8ff55;border-radius:30px;background:#062849aa;color:#a6eaff;font-size:9px;font-weight:900;letter-spacing:1.1px}
.home-live-pulse{width:7px;height:7px;border-radius:50%;background:#20e5a0;box-shadow:0 0 12px #20e5a0;animation:sfaiPulse46 1.8s infinite}
@keyframes sfaiPulse46{50%{opacity:.35;transform:scale(.78)}}
.home-tagline{text-align:left;margin-top:15px;font-size:10px;letter-spacing:1.5px;color:#ffd96b}
.home-hero-content h1{font-size:clamp(31px,7vw,48px);line-height:1.04;letter-spacing:-1.8px;margin:13px 0 10px;color:#fff;font-weight:950;text-shadow:0 5px 25px #0009}
.home-hero-content h1 em{font-style:normal;color:#72dcff}.home-hero-content p{max-width:355px;margin:0;color:#c1d5eb;font-size:12px;line-height:1.65}
.home-hero-actions{display:flex;gap:9px;flex-wrap:wrap;margin-top:19px}
.home-primary-action,.home-secondary-action{min-height:42px;display:inline-flex;align-items:center;justify-content:center;gap:12px;padding:0 15px;border-radius:12px;text-decoration:none;font-size:10px;font-weight:950;letter-spacing:.5px}
.home-primary-action{background:linear-gradient(100deg,#ffd34c,#ffb51b);color:#152033;box-shadow:0 7px 22px #e9a91e40}.home-primary-action span{font-size:16px}
.home-secondary-action{border:1px solid #8edfff70;background:#061b34bb;color:#d8f6ff}
.sfai-home-v46 .hero-player-art{height:105px;margin:0 -8px -3px;opacity:.4;mix-blend-mode:screen}.sfai-home-v46 .hero-bottom-copy{font-size:8px;letter-spacing:1.1px;color:#a8c6e5}
.home-stat-row{gap:9px;margin:13px 0 23px}.home-stat{position:relative;overflow:hidden;padding:14px 7px 12px 13px;border-radius:16px;border:1px solid #214b78;background:linear-gradient(145deg,#102846,#07152a);box-shadow:0 8px 22px #0004;text-align:left}
.home-stat:after{content:"";position:absolute;width:58px;height:58px;right:-23px;top:-25px;border-radius:50%;background:#168cff1b}
.home-stat strong{font-size:25px;color:#f5fbff;letter-spacing:-.7px}.home-stat small{font-size:9px;letter-spacing:1px;color:#83dfff}.home-stat span{display:block;margin-top:5px;font-size:8px;color:#8da8c7}
.section-head{margin:23px 2px 11px}.section-head h2{font-size:16px;letter-spacing:-.25px}.section-head>a{display:flex;align-items:center;gap:5px;color:#73dfff;font-size:9px}
.feature-match-card,.live-preview-card{border-radius:19px;border-color:#255783;background:linear-gradient(145deg,#102b4a,#071426);box-shadow:0 12px 30px #0005;padding:15px}
.feature-match-meta{font-size:9px;letter-spacing:1px}.feature-match-body{min-height:124px}.featured-team img{width:51px;height:51px}.featured-team b{font-size:12px}.featured-vs{font-size:17px}.featured-vs small{font-size:9px}
.feature-match-card .gold-cta{border-radius:12px;min-height:44px}
.global-board-home-link{min-height:76px;margin:14px 0 20px;padding:15px;border-radius:18px;border-color:#238bb9;background:linear-gradient(110deg,#0d3157,#07506b 58%,#10284a);box-shadow:0 12px 28px #007dff20}
.gbh-icon{width:42px;height:42px;display:grid;place-items:center;border-radius:13px;background:#ffffff12;color:#83eaff;font-size:25px}
.gbh-copy b{font-size:12px;letter-spacing:.65px}.gbh-copy small{font-size:9px;line-height:1.45}
.home-tools-grid{gap:9px}.home-tool{min-height:70px;padding:12px;border-radius:15px;border-color:#1b4774;background:linear-gradient(145deg,#102a48,#071426);transition:transform .18s,border-color .18s}
.home-tool:active{transform:scale(.98);border-color:#42caff}.home-tool .tool-icon{width:37px;height:37px;display:grid;place-items:center;border-radius:12px;background:#0c3a65;color:#7ce3ff;font-size:20px}
.home-tool b{font-size:11px}.home-tool small{font-size:9px}.live-preview-card{min-height:68px}
.home-bottom-links{gap:8px;margin:14px 0}.home-bottom-links a{border-radius:12px;border-color:#234a70;background:#0b1e35;color:#bcd6f1;padding:12px 4px;font-size:9px}
body:has(.sfai-home-v46) .app-bottom{background:#020814f5;border-top:1px solid #1a4774;backdrop-filter:blur(18px)}
body:has(.sfai-home-v46) .app-bottom a{font-size:9px;letter-spacing:.4px}
body:has(.sfai-home-v46) .app-bottom a.active{background:linear-gradient(180deg,#153b62,#0a1d34);color:#ffe078;box-shadow:inset 0 0 0 1px #3676a8}
@media(min-width:700px){body:has(.sfai-home-v46) .wrap{max-width:820px}.sfai-home-v46{min-height:470px;padding:23px 25px}.home-hero-content{margin-top:32px}.sfai-home-v46 .hero-player-art{height:125px}.home-stat{padding:17px}.home-tools-grid{grid-template-columns:repeat(4,1fr)}}
@media(max-width:390px){.sfai-home-v46{min-height:420px;padding:15px}.home-hero-content{margin-top:21px}.home-hero-content h1{font-size:30px}.home-primary-action,.home-secondary-action{font-size:9px;padding:0 11px}.home-stat{padding-left:9px}.home-stat strong{font-size:22px}}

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
<nav class="app-bottom" aria-label="App tabs">
 <a href="/" class="{% if request.path == '/' %}active{% endif %}"><span>⌂</span>HOME</a>
 <a href="/live" class="{% if request.path == '/live' %}active{% endif %}"><span>◉</span>LIVE</a>
 <a href="/prediction" class="{% if request.path == '/prediction' %}active{% endif %}"><span>⚽</span>PREDICT</a>
 <a href="/accuracy" class="{% if request.path == '/accuracy' %}active{% endif %}"><span>▥</span>ANALYTICS</a>
 <a href="/profile" class="{% if request.path == '/profile' %}active{% endif %}"><span>♙</span>PROFILE</a>
</nav>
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

/* UPDATE 52 — integrated Global AI Board home snapshot */
.home-global-preview{margin:12px 0 22px;padding:16px;border:1px solid #1b668e;border-radius:18px;background:radial-gradient(ellipse at 100% 0%,#12486a 0%,transparent 48%),linear-gradient(145deg,#0c2039,#071426 72%);box-shadow:0 12px 30px #00101f88;color:#edf7ff;overflow:hidden}
.home-global-head{display:flex;justify-content:space-between;align-items:flex-start;gap:10px}.home-global-kicker{font-size:9px;font-weight:900;letter-spacing:1.5px;color:#61dff4}.home-global-head h2{font-size:19px;margin:5px 0}.home-global-head p{font-size:11px;color:#9db8d2;margin:0;line-height:1.5}.home-global-live{white-space:nowrap;font-size:9px;font-weight:900;color:#9ff2d0;border:1px solid #287d68;background:#0c3c3a;padding:6px 8px;border-radius:20px}.home-global-live i{display:inline-block;width:6px;height:6px;border-radius:50%;background:#5ce6a6;margin-right:4px;box-shadow:0 0 8px #5ce6a6}
.home-global-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:14px 0}.home-global-stats>div{padding:10px 8px;border:1px solid #214461;border-radius:12px;background:#0a1b2e}.home-global-stats b{display:block;color:#4bd9ed;font-size:22px;font-weight:900}.home-global-stats small{display:block;margin-top:3px;color:#92abc3;font-size:8px;letter-spacing:.7px;font-weight:800}.home-board-picks{display:grid;gap:8px}.home-board-pick{display:flex;align-items:center;justify-content:space-between;gap:9px;padding:11px;border-radius:12px;background:#102943;border:1px solid #244b68}.home-board-pick>div{min-width:0}.home-board-pick b{display:block;font-size:11px;color:#f4f8ff}.home-board-pick b span{color:#f4c95f;padding:0 3px}.home-board-pick small{display:block;color:#94b0c9;font-size:9px;margin-top:4px}.home-board-pick>strong{text-align:right;color:#a7d9ef;font-size:9px;white-space:nowrap}.home-board-pick em{display:block;color:#ffd46c;font-size:15px;font-style:normal;margin-top:3px}.home-board-loading,.home-board-empty{padding:12px;border-radius:11px;background:#0a1b2e;color:#9eb9d2;font-size:10px;line-height:1.5}.home-board-foot{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:12px;color:#7796b2;font-size:9px}.home-board-foot a{color:#72e3f5;font-weight:900;text-decoration:none;white-space:nowrap}
@media(max-width:390px){.home-global-preview{padding:12px}.home-global-head h2{font-size:17px}.home-board-pick{align-items:flex-start;flex-direction:column}.home-board-pick>strong{text-align:left}.home-board-foot{align-items:flex-start;flex-direction:column}}

</style>
</head>

<body>
<div id="sfaiInstallBar" style="display:none;position:sticky;top:0;z-index:9999;background:#102746;border:1px solid #1c8db8;border-radius:12px;padding:10px 12px;margin:8px auto;max-width:900px;color:#eaf8ff;align-items:center;justify-content:space-between;gap:10px;font:13px Arial,sans-serif">
  <span><b>Install SFAI</b><br><small style="color:#b6d8ee">Add the football app to your home screen.</small></span>
  <span style="display:flex;gap:7px;align-items:center"><button id="sfaiInstallBtn" type="button" style="width:auto;margin:0;padding:9px 13px">INSTALL</button><button id="sfaiInstallClose" type="button" aria-label="Close" style="width:auto;margin:0;padding:9px 11px;background:#243b5a;color:white">×</button></span>
</div>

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

# Fast Brain: short cache for successful API reads. Failures are never cached.
FOOTBALL_API_CACHE = {}
FOOTBALL_API_CACHE_SECONDS = 90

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
<title>{{ seo_title|default('SFAI | AI Football Predictions') }}</title>
<meta name="description" content="{{ seo_description|default('SFAI (SUPER FOOTBALL AI) provides AI-powered football predictions, match analysis, fixtures and live scores.') }}">
<meta name="robots" content="{% if seo_is_public|default(true) %}index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1{% else %}noindex,nofollow{% endif %}">
<link rel="canonical" href="{{ seo_canonical|default('https://super-football-ai.onrender.com/') }}">
<meta name="application-name" content="SFAI">
<meta name="theme-color" content="#030817">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="icon" type="image/png" sizes="192x192" href="/pwa-icon-192.png">
<link rel="apple-touch-icon" href="/pwa-icon-192.png">
<meta property="og:locale" content="en_US">
<meta property="og:type" content="website">
<meta property="og:site_name" content="SFAI">
<meta property="og:title" content="{{ seo_title|default('SFAI | AI Football Predictions') }}">
<meta property="og:description" content="{{ seo_description|default('AI-powered football predictions, match analysis, fixtures and live scores.') }}">
<meta property="og:url" content="{{ seo_canonical|default('https://super-football-ai.onrender.com/') }}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{{ seo_title|default('SFAI | AI Football Predictions') }}">
<meta name="twitter:description" content="{{ seo_description|default('AI-powered football predictions, match analysis, fixtures and live scores.') }}">
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "{{ seo_url|default('https://super-football-ai.onrender.com') }}/#organization",
      "name": "SFAI",
      "alternateName": ["SUPER FOOTBALL AI", "Super Football AI"],
      "url": "{{ seo_url|default('https://super-football-ai.onrender.com') }}/"
    },
    {
      "@type": "WebSite",
      "@id": "{{ seo_url|default('https://super-football-ai.onrender.com') }}/#website",
      "name": "SFAI",
      "alternateName": ["SUPER FOOTBALL AI", "Super Football AI"],
      "url": "{{ seo_url|default('https://super-football-ai.onrender.com') }}/",
      "publisher": {
        "@id": "{{ seo_url|default('https://super-football-ai.onrender.com') }}/#organization"
      },
      "description": "SFAI (SUPER FOOTBALL AI) provides AI-powered football match analysis, predictions, fixtures, league tables and live scores.",
      "inLanguage": "en"
    }
  ]
}
</script>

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


.arena-hero{border-color:#5c4b20;background:linear-gradient(140deg,#102342,#07152b 65%,#182a45)}
.arena-score-rules{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:18px 0}
.arena-score-rules div{background:#07162c;border:1px solid #29466e;border-radius:12px;padding:12px 6px;text-align:center}
.arena-score-rules b{display:block;color:#ffd45d;font-size:21px}
.arena-score-rules span{display:block;color:#a9bfdc;font-size:11px;margin-top:4px}
.arena-profile-line,.arena-section-head{display:flex;align-items:center;justify-content:space-between;gap:10px}
.arena-tag{font-size:10px;color:#71e3ff;border:1px solid #24638a;border-radius:20px;padding:5px 9px}
.arena-edit-profile{margin-top:10px;color:#9fb2d0;font-size:12px}
.arena-edit-profile summary{cursor:pointer}
.arena-refresh{color:#67dfff;text-decoration:none;font-weight:bold;font-size:13px}
.arena-fixture{background:#07162c;border:1px solid #29466e;border-radius:14px;padding:13px;margin:13px 0}
.arena-fixture-meta{display:flex;justify-content:space-between;gap:8px;color:#9fb2d0;font-size:11px;margin-bottom:12px}
.arena-teams{display:grid;grid-template-columns:minmax(0,1fr) 34px minmax(0,1fr);align-items:center;gap:7px}
.arena-team{display:flex;align-items:center;gap:8px;min-width:0;font-size:13px}
.arena-team.away{justify-content:flex-end;text-align:right}
.arena-team img{width:29px;height:29px;object-fit:contain;flex:0 0 29px}
.arena-team b{overflow-wrap:anywhere}
.arena-vs{text-align:center;color:#ffd45d;font-size:11px;font-weight:900}
.arena-pick-form{margin-top:13px;padding-top:12px;border-top:1px solid #243b5a}
.arena-score-fields{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.arena-score-fields label{margin:0;font-size:11px;color:#aec3df}
.arena-score-fields input{margin-top:6px;text-align:center;font-size:18px;font-weight:bold}
.arena-pick-form button{margin-top:10px}
.arena-table{min-width:590px}
.arena-me{background:#12395a}
.arena-footnote{padding:8px 4px 16px}
@media(max-width:520px){.arena-score-rules b{font-size:18px}.arena-team{font-size:11px;gap:5px}.arena-team img{width:24px;height:24px;flex-basis:24px}}

.arena-stats-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px;margin:14px 0}
.arena-stat{background:#07162c;border:1px solid #29466e;border-radius:12px;padding:12px 8px;text-align:center;min-width:0}
.arena-stat b{display:block;color:#ffd45d;font-size:21px;overflow-wrap:anywhere}
.arena-stat span{display:block;color:#a9bfdc;font-size:10px;margin-top:5px;text-transform:uppercase;letter-spacing:.4px}
.arena-achievements{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin-top:12px}
.arena-achievement{border:1px solid #29466e;background:#0b1b34;border-radius:11px;padding:11px;font-size:12px}
.arena-achievement.earned{border-color:#9b7928;background:#1c2b3b}
.arena-achievement b{display:block;color:#ffd45d;margin-bottom:4px}
.arena-achievement.locked{opacity:.58}
.arena-achievement small{display:block;color:#8fe7ff;font-size:10px;margin-top:7px;font-weight:700}
.arena-month-label{color:#69e4ff;font-size:12px;font-weight:800;margin:8px 0}
@media(max-width:520px){.arena-stats-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.arena-achievements{grid-template-columns:1fr}}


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

/* UPDATE 43 — precision mobile app design */
:root{--gold:#ffd21f;--electric:#087cff;--cyan:#00c8ff;--bg:#020817;--panel:#07152c;--line:#164d91}
body{background:#020817;color:#f5f8ff;font-family:Inter,Arial,sans-serif;padding-bottom:88px}
.wrap{max-width:760px;padding:10px 14px 22px}
.topbar{position:sticky;top:0;z-index:50;margin:-10px -14px 14px;padding:12px 16px;background:rgba(2,8,23,.96);backdrop-filter:blur(14px);border-bottom:1px solid #12386a}
.brand{gap:10px}.crown{font-size:37px;text-shadow:0 0 18px #ffd21f88}.brandname{font-size:18px;letter-spacing:.7px}
.hero{display:none}
nav{display:none}
.app-bottom{position:fixed;z-index:999;left:0;right:0;bottom:0;display:grid;grid-template-columns:repeat(6,1fr);gap:2px;padding:8px 5px calc(8px + env(safe-area-inset-bottom));background:rgba(3,11,28,.97);border-top:1px solid #14519a;box-shadow:0 -8px 28px #0009;backdrop-filter:blur(16px)}
.app-bottom a{color:#91a9ca;text-decoration:none;text-align:center;font-size:10px;font-weight:800;padding:5px 1px;border-radius:10px;display:flex;flex-direction:column;align-items:center;gap:3px}
.app-bottom a span{font-size:20px;line-height:1.2}.app-bottom a.active{color:#ffd21f;background:#10294b}
.dash-hero{position:relative;overflow:hidden;border:1px solid #1685ff;border-radius:23px;min-height:225px;padding:22px 18px;background:linear-gradient(90deg,#03112b 0%,rgba(3,17,43,.88) 45%,rgba(3,17,43,.22) 100%),url('https://images.unsplash.com/photo-1522778119026-d647f0596c20?auto=format&fit=crop&w=1200&q=85') center/cover;box-shadow:0 12px 34px #006dff30}
.dash-hero:after{content:'SFAI';position:absolute;right:12px;bottom:-18px;font-size:90px;font-weight:1000;color:#ffffff0b;font-style:italic;pointer-events:none}
.dash-kicker{color:#ffe02b;font-weight:900;font-size:11px;letter-spacing:1.7px}.dash-hero h1{font-size:32px;line-height:1.03;margin:13px 0 8px;font-weight:1000;font-style:italic}.dash-hero h1 em{color:#00c8ff;font-style:normal}.dash-hero p{max-width:240px;color:#d4e8ff;font-size:12px;line-height:1.5;margin:0}
.dash-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:12px 0 20px}.dash-stat{background:linear-gradient(145deg,#0b2b55,#07162e);border:1px solid #15569a;border-radius:13px;text-align:center;padding:12px 5px;box-shadow:inset 0 1px #ffffff0d}.dash-stat b{display:block;color:#fff;font-size:21px;font-weight:1000}.dash-stat span{display:block;color:#a9c7e9;font-size:10px;margin-top:4px}
.section-head{display:flex;align-items:center;justify-content:space-between;margin:20px 2px 10px}.section-head h2{font-size:17px;margin:0;color:#f5f8ff}.section-head a{font-size:11px;color:#00c8ff;text-decoration:none;font-weight:800}
.quick-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}.quick-link{min-height:70px;text-decoration:none;color:#f4f8ff;border:1px solid #1c4777;border-radius:14px;background:linear-gradient(135deg,#102b4c,#08172e);padding:12px;display:flex;align-items:center;gap:10px;font-size:12px;font-weight:900}.quick-link i{font-style:normal;font-size:23px}.quick-link small{display:block;color:#91b0d5;font-size:10px;font-weight:500;margin-top:4px}
.dash-match{display:grid;grid-template-columns:minmax(0,1fr) 50px minmax(0,1fr);align-items:center;gap:6px;background:#07172f;border:1px solid #1b4779;border-radius:14px;padding:13px 9px;margin:8px 0}.dash-team{text-align:center;font-size:11px;font-weight:800;overflow-wrap:anywhere}.dash-team img{width:34px;height:34px;display:block;object-fit:contain;margin:0 auto 6px}.dash-vs{text-align:center;color:#ffd21f;font-weight:1000}.dash-vs small{display:block;color:#9db5d3;font-size:9px;font-weight:500;margin-top:5px}
.live-pill{display:inline-flex;align-items:center;gap:6px;color:#ff667b;font-size:10px;font-weight:900}.live-dot{width:7px;height:7px;background:#ff3455;border-radius:50%;box-shadow:0 0 10px #ff3455;display:inline-block}
.app-panel{background:linear-gradient(145deg,#0b2040,#061329);border:1px solid #19477c;border-radius:17px;padding:15px;margin:12px 0;box-shadow:0 8px 25px #0005}.app-panel h2{font-size:17px;margin:0 0 12px}.profile-row{display:flex;align-items:center;gap:13px;padding:12px 0;border-bottom:1px solid #1c3556}.profile-avatar{width:58px;height:58px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(145deg,#007bff,#00c8ff);font-size:28px;border:2px solid #80dfff}.setting-row{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:13px 2px;border-bottom:1px solid #1c3556;font-size:13px}.setting-row:last-child{border:0}.setting-row label{margin:0;display:flex;align-items:center;gap:9px;font-size:13px}.setting-row input[type=checkbox]{width:42px;height:23px;accent-color:#00aaff}
.ring-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.ring-stat{text-align:center;background:#07162e;border:1px solid #1c4778;border-radius:13px;padding:12px 4px}.ring{width:68px;height:68px;margin:0 auto 7px;border-radius:50%;display:grid;place-items:center;font-weight:1000;font-size:15px;border:5px solid #08d66a;box-shadow:0 0 13px #08d66a44}.ring.blue{border-color:#00baff;box-shadow:0 0 13px #00baff44}.ring.red{border-color:#ff3455;box-shadow:0 0 13px #ff345544}.ring-stat small{color:#a8c0de;font-size:10px}
@media(min-width:700px){.wrap{max-width:1050px}.dash-hero{min-height:300px;padding:32px}.dash-hero h1{font-size:46px}.quick-grid{grid-template-columns:repeat(3,1fr)}.app-bottom{max-width:760px;left:50%;transform:translateX(-50%);border:1px solid #14519a;border-bottom:0;border-radius:16px 16px 0 0}}
@media(max-width:370px){.dash-hero h1{font-size:27px}.ring{width:58px;height:58px;font-size:13px}.dash-stat b{font-size:18px}}

/* SFAI UPDATE 43 — FINAL DESIGN SYSTEM: six-screen mobile experience */
body{background:radial-gradient(ellipse at 50% -10%,#123c7b 0,#030b1c 42%,#010611 100%);padding-bottom:105px}
body:has(.home-hero) .topbar{display:none}
.wrap{max-width:720px;padding:10px 13px 28px}
.topbar{padding:9px 5px 13px}.brandname{font-size:18px}.crown{font-size:38px}
.hero{display:none}nav[aria-label="Primary app navigation"]{display:none}
.app-bottom{position:fixed;z-index:999;left:0;right:0;bottom:0;display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:3px;padding:8px 7px calc(8px + env(safe-area-inset-bottom));background:rgba(2,9,24,.97);border-top:1px solid #1765b7;box-shadow:0 -8px 30px #000b;backdrop-filter:blur(18px)}
.app-bottom a{color:#91aacb;text-decoration:none;text-align:center;font-size:9px;letter-spacing:.35px;font-weight:900;padding:5px 1px;border-radius:11px;display:flex;flex-direction:column;align-items:center;gap:3px}.app-bottom a span{font-size:21px;line-height:1.1}.app-bottom a.active{color:#ffd52b;background:linear-gradient(180deg,#123764,#0a1c36);box-shadow:inset 0 0 0 1px #1a5c9b}
#sfaiNotifyWidget{bottom:92px!important;right:12px!important}#sfaiNotifyOpen{box-shadow:0 5px 22px #000b,0 0 0 3px #087cff22}
.home-hero{position:relative;overflow:hidden;min-height:360px;border:1px solid #167be0;border-radius:23px;padding:17px 17px 14px;background:linear-gradient(180deg,rgba(3,14,36,.28),rgba(2,10,26,.93)),url('https://images.unsplash.com/photo-1522778119026-d647f0596c20?auto=format&fit=crop&w=1200&q=85') center/cover;box-shadow:0 12px 35px #006dff32}

.global-board-home-link{display:flex;align-items:center;gap:12px;margin:13px 0 17px;padding:15px 14px;border:1px solid #1689d5;border-radius:16px;text-decoration:none;color:#f5fbff;background:linear-gradient(115deg,#102e58,#07516a 65%,#12345b);box-shadow:0 8px 24px #007dff24;position:relative;overflow:hidden}
.global-board-home-link:after{content:"";position:absolute;inset:0;transform:translateX(-120%);background:linear-gradient(100deg,transparent,#ffffff13,transparent);animation:sfaiBoardShimmer 5s infinite}
@keyframes sfaiBoardShimmer{0%,65%{transform:translateX(-120%)}100%{transform:translateX(120%)}}
.gbh-icon{font-size:28px}.gbh-copy{display:flex;flex-direction:column;gap:4px;min-width:0}.gbh-copy b{font-size:13px;letter-spacing:.5px;color:#75e7ff}.gbh-copy small{font-size:10px;color:#c0d5ee}.gbh-arrow{margin-left:auto;font-size:23px;color:#ffd52b}
.home-hero:before{content:"";position:absolute;inset:0;background:radial-gradient(ellipse at 50% 65%,#087cff35,transparent 55%),linear-gradient(90deg,#06142e99,#06142e22,#06142e99);pointer-events:none}
.home-hero-top,.home-tagline,.hero-player-art,.hero-bottom-copy{position:relative;z-index:1}.home-hero-top{display:flex;align-items:center;gap:9px}.home-brand-mark{font-size:36px;color:#ffd21f;text-shadow:0 0 18px #ffd21f88}.home-brand-title{font-size:27px;font-weight:1000;letter-spacing:1px;font-style:italic}.home-brand-sub{font-size:10px;letter-spacing:1.1px;font-weight:900;color:#dbeaff}.hero-bell{margin-left:auto;color:#fff;text-decoration:none;font-size:24px;padding:8px}.home-tagline{text-align:center;color:#ffe12d;font-size:12px;letter-spacing:1.4px;font-weight:1000;margin-top:13px}.home-tagline i{color:#fff;font-style:normal}.hero-player-art{height:195px;margin:7px -8px 0;background:linear-gradient(180deg,#0b2e5c88,#06152b33),url('https://images.unsplash.com/photo-1574629810360-7efbbe195018?auto=format&fit=crop&w=1000&q=85') center 38%/cover no-repeat;mix-blend-mode:screen;opacity:.96;mask-image:linear-gradient(to bottom,#000 0%,#000 68%,transparent 100%);-webkit-mask-image:linear-gradient(to bottom,#000 0%,#000 68%,transparent 100%)}
.hero-bottom-copy{display:flex;justify-content:center;gap:8px;flex-wrap:wrap;font-size:10px;font-weight:1000;letter-spacing:.7px;color:#8deaff;margin-top:-2px}.hero-bottom-copy b{color:#ffd52b}
.home-stat-row{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:12px 0 21px}.home-stat{min-width:0;text-decoration:none;text-align:center;padding:13px 5px 11px;border-radius:14px;border:1px solid #1b5b9d;background:linear-gradient(145deg,#102e56,#07162e);box-shadow:inset 0 1px #ffffff12}.home-stat strong{display:block;font-size:22px;color:#fff;font-weight:1000}.home-stat small{display:block;margin-top:4px;color:#a9c7e8;font-size:9px;font-weight:900;letter-spacing:.7px}
.section-head{display:flex;align-items:center;justify-content:space-between;margin:19px 2px 10px}.section-head h2{font-size:16px;margin:0;font-weight:1000}.section-head>a{font-size:10px;color:#00c8ff;text-decoration:none;font-weight:1000;letter-spacing:.4px}
.feature-match-card,.live-preview-card,.live-screen-card,.settings-card{background:linear-gradient(145deg,#0b2141,#061329);border:1px solid #1c548b;border-radius:17px;padding:13px;box-shadow:0 8px 24px #0005}.feature-match-meta,.live-screen-top{display:flex;justify-content:space-between;gap:8px;color:#9fc4e8;font-size:9px;font-weight:900;letter-spacing:.7px}.feature-match-meta span:first-child{color:#ffd52b}.feature-match-body{display:grid;grid-template-columns:minmax(0,1fr) 65px minmax(0,1fr);align-items:center;gap:5px;min-height:110px}.featured-team{text-align:center;min-width:0;color:#f4f8ff;font-size:12px}.featured-team img{width:48px;height:48px;display:block;object-fit:contain;margin:0 auto 7px;filter:drop-shadow(0 3px 6px #0008)}.featured-team b{display:block;overflow-wrap:anywhere}.fallback-ball{display:block;font-size:37px;margin-bottom:5px}.featured-vs{text-align:center;font-size:20px;color:#ffd52b;font-weight:1000}.featured-vs small{display:block;color:#a8bfdc;font-size:9px;font-weight:600;margin-top:7px;line-height:1.35}.feature-loading{grid-column:1/-1;text-align:center;color:#9db6d4;font-size:12px;padding:18px 5px}.gold-cta{display:flex;justify-content:center;align-items:center;gap:9px;width:100%;border:0;border-radius:30px;padding:13px 15px;background:linear-gradient(100deg,#ffbf00,#ffe52c);color:#172033;text-decoration:none;font-size:12px;font-weight:1000;letter-spacing:.4px;box-shadow:0 5px 17px #ffcc0033;cursor:pointer}.gold-cta span{font-size:17px}.home-tools-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}.home-tool{display:flex;align-items:center;gap:9px;min-width:0;padding:12px 10px;border:1px solid #1b4776;border-radius:13px;background:linear-gradient(140deg,#102a4b,#08172d);color:#f4f8ff;text-decoration:none}.home-tool .tool-icon{font-size:22px}.home-tool span:nth-child(2){min-width:0;flex:1}.home-tool b{display:block;font-size:11px}.home-tool small{display:block;color:#91accb;font-size:9px;margin-top:4px}.home-tool>i{font-style:normal;color:#64dfff;font-size:20px}.live-preview-row{display:grid;grid-template-columns:minmax(0,1fr) 62px minmax(0,1fr);align-items:center;gap:4px;padding:9px 0;border-bottom:1px solid #1b3554}.live-preview-row:last-child{border-bottom:0}.live-preview-row>strong{text-align:center;color:#fff;font-size:15px}.live-preview-row .featured-team{font-size:10px}.live-preview-row .featured-team img{width:27px;height:27px;margin-bottom:4px}.home-bottom-links{display:grid;grid-template-columns:repeat(3,1fr);gap:7px;margin:14px 0}.home-bottom-links a{text-align:center;text-decoration:none;color:#b8d4f3;font-size:10px;font-weight:800;background:#0b1d36;border:1px solid #1b416a;border-radius:10px;padding:11px 3px}
.screen-heading{padding:8px 2px 14px}.screen-kicker{color:#ffd52b;font-size:10px;font-weight:1000;letter-spacing:1.4px}.screen-heading h1{font-size:25px;line-height:1.1;margin:7px 0;color:#fff}.screen-heading p{margin:0;color:#9db6d4;font-size:12px;line-height:1.5}.live-screen-top{margin-bottom:12px}.live-screen-top b{color:#ff6578;font-size:12px}.live-screen-top span{color:#91aac9;font-size:10px}.live-screen-list{margin-top:9px}.live-screen-list .live-match-card{padding:13px 8px;border-bottom:1px solid #203b5b}.live-match-card:last-child{border-bottom:0}.live-match-meta{display:flex;justify-content:space-between;color:#8da9ca;font-size:9px;margin-bottom:10px}.live-match-teams{display:grid;grid-template-columns:minmax(0,1fr) 70px minmax(0,1fr);align-items:center;gap:4px}.live-match-teams .featured-team img{width:39px;height:39px}.live-score{text-align:center;font-size:22px;font-weight:1000;color:#fff}.live-score small{display:block;color:#ff667c;font-size:9px;margin-top:4px}.outline-action{width:100%;padding:11px;border:1px solid #1684d8;border-radius:11px;background:#0b2442;color:#75dfff;font-weight:900;font-size:11px}.live-disclaimer{padding:10px 4px}
.live-detail-button{width:100%;margin:10px 0 0;padding:9px;border:1px solid #1b6aa7;border-radius:9px;background:#0b2442;color:#75dfff;font-size:10px;font-weight:900}.live-detail-content{padding:10px 2px 2px}.detail-title{display:block;color:#ffd52b;font-size:10px;letter-spacing:.7px;margin:9px 0}.detail-stat{display:flex;justify-content:space-between;gap:8px;padding:7px 0;border-bottom:1px solid #1a3555;font-size:10px}.detail-stat span{color:#9eb8d7}.detail-lineup{padding:8px 0;border-bottom:1px solid #1a3555}.detail-lineup b,.detail-lineup small{display:block}.detail-lineup small{font-size:10px;color:#a9bfdc;line-height:1.5;margin-top:4px}
.profile-hero{display:flex;align-items:center;gap:13px;padding:16px;border:1px solid #1764a8;border-radius:17px;background:linear-gradient(110deg,#063e7a,#0b1b37);margin:8px 0 13px}.profile-avatar{width:62px;height:62px;border-radius:50%;display:grid;place-items:center;background:linear-gradient(140deg,#03aaff,#0752b7);border:2px solid #8beaff;color:#06152a;font-size:34px}.profile-hero b{display:block;font-size:15px}.profile-hero small{display:block;color:#b4d4f2;font-size:9px;letter-spacing:1px;margin-top:5px}.profile-crown{margin-left:auto;color:#ffd52b;font-size:29px}.settings-card{padding:4px 13px}.settings-item{display:flex;align-items:center;gap:11px;min-height:66px;padding:10px 2px;border-bottom:1px solid #1c3556;text-decoration:none;color:#f2f7ff}.settings-item:last-child{border-bottom:0}.settings-icon{width:36px;height:36px;display:grid;place-items:center;border-radius:11px;background:#102f55;font-size:18px}.settings-item>span:nth-child(2){flex:1;min-width:0}.settings-item b{display:block;font-size:12px}.settings-item small{display:block;color:#91abc9;font-size:10px;margin-top:4px}.settings-item i{font-style:normal;color:#75dfff;font-size:22px}.settings-item select{width:auto;max-width:105px;padding:8px;font-size:11px}
.notification-card{padding:5px 13px 14px}.notify-choice{display:flex;align-items:center;gap:10px;padding:13px 0;border-bottom:1px solid #1c3556}.notify-icon{width:36px;height:36px;flex:0 0 36px;display:grid;place-items:center;border-radius:11px;background:#102f55;font-size:18px}.notify-choice>span:nth-child(2){flex:1;min-width:0}.notify-choice b{display:block;font-size:12px}.notify-choice small{display:block;color:#91abc9;font-size:10px;line-height:1.35;margin-top:4px}.switch{position:relative;width:43px;height:24px;flex:0 0 43px}.switch input{opacity:0;width:0;height:0}.switch span{position:absolute;inset:0;background:#30435d;border:1px solid #58708e;border-radius:30px;transition:.2s}.switch span:before{content:"";position:absolute;width:16px;height:16px;left:3px;top:3px;background:#fff;border-radius:50%;transition:.2s}.switch input:checked+span{background:#087cff;border-color:#45caff;box-shadow:0 0 12px #087cff66}.switch input:checked+span:before{transform:translateX(19px)}.notification-card .gold-cta{margin-top:15px}.notification-card #alertStatus{text-align:center;margin:10px 0 0}
@media(min-width:700px){.wrap{max-width:760px}.home-hero{min-height:410px}.hero-player-art{height:235px}.app-bottom{max-width:520px;left:50%;transform:translateX(-50%);border:1px solid #14519a;border-bottom:0;border-radius:16px 16px 0 0}}

.analytics-hero{display:grid;grid-template-columns:1fr 1fr;align-items:center;gap:12px;padding:17px;border:1px solid #1b548b;border-radius:17px;background:linear-gradient(140deg,#0d2d55,#061329);margin:10px 0 13px}.accuracy-donut{width:142px;height:142px;border-radius:50%;margin:auto;display:grid;place-items:center;background:conic-gradient(#14e76d calc(var(--rate)*1%),#183453 0);position:relative;box-shadow:0 0 22px #00e86b22}.accuracy-donut:before{content:"";position:absolute;inset:11px;border-radius:50%;background:#07162e}.accuracy-donut>div{position:relative;text-align:center}.accuracy-donut strong{display:block;font-size:26px}.accuracy-donut small{display:block;font-size:8px;color:#9db8d7;letter-spacing:.7px}.analytics-side{display:grid;grid-template-columns:1fr;gap:8px}.analytics-side>div{padding:8px 10px;border-left:2px solid #00bfff;background:#0b1d37;border-radius:0 9px 9px 0}.analytics-side b{display:block;font-size:19px;color:#fff}.analytics-side small{font-size:10px;color:#9eb8d7}.analytics-markets{padding:14px}.analytics-markets h3{margin:3px 0 14px}.market-performance{margin:13px 0}.market-performance>div:first-child{display:flex;justify-content:space-between;font-size:12px}.market-performance b{color:#76eaff}.market-performance small{font-size:9px;color:#8fa9c9}.market-track{height:7px;background:#1b3454;border-radius:9px;overflow:hidden;margin:7px 0 4px}.market-track i{display:block;height:100%;border-radius:9px;background:linear-gradient(90deg,#087cff,#00d7b0)}.analytics-actions{padding:14px}.score-input-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}.score-input-grid label{font-size:11px}.prediction-section-title{display:flex;align-items:center;gap:9px;margin:20px 0 12px}.prediction-section-title>span{font-size:22px}.prediction-section-title h3{margin:0;font-size:16px}.prediction-section-title small{display:block;color:#8fa9c9;font-size:10px;margin-top:3px}.prediction-rings{margin:8px 0 17px}.prob-donut{width:76px;height:76px;margin:0 auto 7px;border-radius:50%;display:grid;place-items:center;position:relative;background:conic-gradient(var(--donut-color) calc(var(--value)*1%),#1a3455 0)}.prob-donut:before{content:"";position:absolute;inset:6px;border-radius:50%;background:#08182f}.prob-donut b{position:relative;font-size:14px}.prob-donut.green{--donut-color:#13df69}.prob-donut.blue{--donut-color:#00baff}.prob-donut.red{--donut-color:#ff405e}.ring-stat>strong{font-size:12px;display:block}.ring-stat>small{display:block;font-size:9px;letter-spacing:.7px}.goal-market-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:10px 0 18px}.goal-market{padding:12px;border:1px solid #1c4778;border-radius:12px;background:#07172e}.goal-market small{display:block;color:#a4bddb;font-size:10px}.goal-market b{display:block;color:#3ef28a;font-size:20px;margin:5px 0}.goal-market .market-track{margin-bottom:0}

@media(max-width:380px){.home-hero{min-height:325px;padding:13px}.hero-player-art{height:165px}.home-brand-title{font-size:24px}.home-stat strong{font-size:19px}.home-tool{padding:10px 7px;gap:7px}.home-tool b{font-size:10px}.screen-heading h1{font-size:22px}}


/* UPDATE 49 — FORCE PUBLIC HOME PREMIUM VISUAL SYSTEM
   Loaded last in PAGE so older legacy rules cannot silently override it. */
body:has(.sfai-home-v46){
  background:
    radial-gradient(ellipse at 85% 5%,rgba(0,191,255,.18),transparent 35%),
    radial-gradient(ellipse at 5% 30%,rgba(18,89,190,.22),transparent 38%),
    linear-gradient(180deg,#030b1a 0%,#06142a 48%,#020814 100%) !important;
  color:#f5f9ff !important;
}
body:has(.sfai-home-v46) .wrap{
  width:min(100% - 22px,900px) !important;
  max-width:900px !important;
  padding:12px 0 112px !important;
}
body:has(.sfai-home-v46) .home-hero.sfai-home-v46{
  position:relative !important; isolation:isolate !important; overflow:hidden !important;
  min-height:0 !important; display:flex !important; flex-direction:column !important;
  justify-content:space-between !important; gap:12px !important;
  padding:19px !important; margin:4px 0 15px !important;
  border:1px solid rgba(92,190,255,.55) !important; border-radius:27px !important;
  background:
    linear-gradient(115deg,rgba(2,10,26,.98) 0%,rgba(3,20,45,.91) 48%,rgba(4,26,53,.52) 100%),
    url('https://images.unsplash.com/photo-1522778119026-d647f0596c20?auto=format&fit=crop&w=1400&q=85') center/cover !important;
  box-shadow:0 22px 55px rgba(0,91,210,.24),inset 0 1px 0 rgba(255,255,255,.12) !important;
}
body:has(.sfai-home-v46) .home-hero.sfai-home-v46:before{
  content:"" !important; position:absolute !important; inset:0 !important; z-index:-1 !important;
  background:
    radial-gradient(ellipse at 82% 45%,rgba(0,196,255,.25),transparent 42%),
    linear-gradient(90deg,rgba(1,8,22,.38),transparent 75%) !important;
}
body:has(.sfai-home-v46) .home-hero-top{
  display:flex !important; align-items:center !important; gap:10px !important;
  min-height:42px !important;
}
body:has(.sfai-home-v46) .home-brand-mark{
  width:44px !important;height:44px !important;display:grid !important;place-items:center !important;
  border:1px solid rgba(255,216,91,.5) !important;border-radius:14px !important;
  background:linear-gradient(145deg,#5a4311,#171d2c) !important;
  color:#ffe17a !important;font-size:29px !important;
}
body:has(.sfai-home-v46) .home-brand-title{font-size:25px !important;line-height:1 !important;letter-spacing:1.5px !important;color:#fff !important}
body:has(.sfai-home-v46) .home-brand-sub{font-size:9px !important;letter-spacing:1.8px !important;color:#8ecfff !important}
body:has(.sfai-home-v46) .hero-bell{
  margin-left:auto !important;width:38px !important;height:38px !important;display:grid !important;
  place-items:center !important;border:1px solid #ffffff2c !important;border-radius:12px !important;
  background:#ffffff0c !important;font-size:19px !important;
}
body:has(.sfai-home-v46) .home-hero-content{
  position:relative !important;z-index:2 !important;max-width:570px !important;
  margin:20px 0 0 !important;
}
body:has(.sfai-home-v46) .home-live-label{
  display:inline-flex !important;align-items:center !important;gap:8px !important;
  padding:7px 10px !important;border:1px solid #00c8ff55 !important;border-radius:99px !important;
  background:#00a9ed18 !important;color:#8ceaff !important;font-size:9px !important;
  font-weight:900 !important;letter-spacing:1.3px !important;
}
body:has(.sfai-home-v46) .home-live-pulse{
  width:7px !important;height:7px !important;border-radius:50% !important;background:#22e6a2 !important;
  box-shadow:0 0 12px #22e6a2 !important;
}
body:has(.sfai-home-v46) .home-tagline{
  margin:13px 0 8px !important;text-align:left !important;color:#ffd76b !important;
  font-size:10px !important;letter-spacing:1.6px !important;font-weight:950 !important;
}
body:has(.sfai-home-v46) .home-hero-content h1{
  margin:8px 0 11px !important;max-width:560px !important;
  font-size:clamp(34px,8vw,59px) !important;line-height:.99 !important;
  letter-spacing:-2px !important;font-weight:1000 !important;color:#fff !important;
  text-shadow:0 8px 28px #0009 !important;
}
body:has(.sfai-home-v46) .home-hero-content h1 em{
  color:#69dcff !important;font-style:normal !important;
  text-shadow:0 0 25px #00bfff55 !important;
}
body:has(.sfai-home-v46) .home-hero-content p{
  max-width:390px !important;margin:0 !important;color:#c5d8ef !important;
  font-size:12px !important;line-height:1.7 !important;
}
body:has(.sfai-home-v46) .home-hero-actions{
  display:flex !important;gap:9px !important;flex-wrap:wrap !important;margin-top:18px !important;
}
body:has(.sfai-home-v46) .home-primary-action,
body:has(.sfai-home-v46) .home-secondary-action{
  min-height:43px !important;display:inline-flex !important;align-items:center !important;
  justify-content:center !important;padding:0 15px !important;border-radius:12px !important;
  font-size:10px !important;font-weight:950 !important;letter-spacing:.6px !important;
  text-decoration:none !important;
}
body:has(.sfai-home-v46) .home-primary-action{
  color:#071323 !important;background:linear-gradient(110deg,#ffe58b,#ffc83d) !important;
  box-shadow:0 8px 22px #ffca3b35 !important;border:1px solid #fff0b2 !important;
}
body:has(.sfai-home-v46) .home-secondary-action{
  color:#e7f7ff !important;background:#ffffff0d !important;
  border:1px solid #80cfff66 !important;backdrop-filter:blur(10px) !important;
}
body:has(.sfai-home-v46) .sfai-home-v46 .hero-player-art,
body:has(.sfai-home-v46) .hero-player-art{
  height:100px !important;margin:0 -5px -8px !important;opacity:.46 !important;
  background-position:center 42% !important;
}
body:has(.sfai-home-v46) .hero-bottom-copy{
  display:flex !important;justify-content:center !important;gap:9px !important;
  flex-wrap:wrap !important;margin:0 !important;color:#b4d8f5 !important;
  font-size:8px !important;letter-spacing:1.2px !important;
}
body:has(.sfai-home-v46) .home-stat-row{
  display:grid !important;grid-template-columns:repeat(3,minmax(0,1fr)) !important;
  gap:9px !important;margin:0 0 23px !important;
}
body:has(.sfai-home-v46) .home-stat{
  min-width:0 !important;padding:14px 8px !important;border:1px solid #28629a !important;
  border-radius:16px !important;background:linear-gradient(145deg,#102b4c,#07162b) !important;
  box-shadow:inset 0 1px #ffffff12,0 8px 20px #0003 !important;
}
body:has(.sfai-home-v46) .home-stat strong{font-size:21px !important;color:#fff !important}
body:has(.sfai-home-v46) .home-stat small{font-size:9px !important;color:#82dfff !important;letter-spacing:1px !important}
body:has(.sfai-home-v46) .home-stat span{display:block !important;margin-top:5px !important;color:#a9bfd9 !important;font-size:9px !important}
body:has(.sfai-home-v46) .section-head{
  display:flex !important;align-items:center !important;justify-content:space-between !important;
  margin:22px 2px 11px !important;
}
body:has(.sfai-home-v46) .section-head h2{font-size:16px !important;font-weight:950 !important;color:#f4f8ff !important}
body:has(.sfai-home-v46) .section-head a{color:#70dfff !important;font-size:9px !important;letter-spacing:.8px !important}
body:has(.sfai-home-v46) .feature-match-card,
body:has(.sfai-home-v46) .live-preview-card{
  padding:15px !important;margin:0 0 13px !important;border:1px solid #24517f !important;
  border-radius:18px !important;background:linear-gradient(145deg,#0c203b,#061327) !important;
  box-shadow:0 12px 28px #0004 !important;
}
body:has(.sfai-home-v46) .feature-match-meta{
  display:flex !important;justify-content:space-between !important;gap:8px !important;
  color:#8bb6dc !important;font-size:9px !important;font-weight:900 !important;letter-spacing:1px !important;
}
body:has(.sfai-home-v46) .feature-match-body{
  display:grid !important;grid-template-columns:minmax(0,1fr) 62px minmax(0,1fr) !important;
  align-items:center !important;gap:7px !important;min-height:90px !important;
}
body:has(.sfai-home-v46) .featured-team{
  min-width:0 !important;display:flex !important;flex-direction:column !important;
  align-items:center !important;justify-content:center !important;gap:7px !important;
  text-align:center !important;color:#fff !important;font-size:11px !important;
}
body:has(.sfai-home-v46) .featured-team img{width:35px !important;height:35px !important;object-fit:contain !important}
body:has(.sfai-home-v46) .featured-vs{text-align:center !important;color:#ffd76b !important;font-weight:1000 !important;font-size:14px !important}
body:has(.sfai-home-v46) .featured-vs small{display:block !important;margin-top:5px !important;color:#8eabc9 !important;font-size:8px !important;font-weight:600 !important}
body:has(.sfai-home-v46) .gold-cta{
  display:flex !important;align-items:center !important;justify-content:space-between !important;
  margin-top:8px !important;padding:12px 13px !important;border-radius:11px !important;
  background:linear-gradient(100deg,#f8d875,#f2b933) !important;color:#111d2c !important;
  font-size:10px !important;font-weight:1000 !important;text-decoration:none !important;
}
body:has(.sfai-home-v46) .global-board-home-link{
  margin:14px 0 20px !important;padding:16px !important;border-radius:17px !important;
  border:1px solid #1689d5 !important;background:linear-gradient(110deg,#102d55,#07536b 68%,#102c50) !important;
  box-shadow:0 10px 26px #007dff22 !important;
}
body:has(.sfai-home-v46) .gbh-copy b{font-size:12px !important;letter-spacing:.7px !important}
body:has(.sfai-home-v46) .home-tools-grid{
  display:grid !important;grid-template-columns:repeat(2,minmax(0,1fr)) !important;gap:9px !important;
}
body:has(.sfai-home-v46) .home-tool{
  min-width:0 !important;min-height:75px !important;padding:12px !important;
  border:1px solid #204a76 !important;border-radius:15px !important;
  background:linear-gradient(145deg,#0d2544,#07162a) !important;
}
body:has(.sfai-home-v46) .home-tool b{font-size:11px !important;color:#f3f8ff !important}
body:has(.sfai-home-v46) .home-tool small{font-size:9px !important;color:#93b3d3 !important}
body:has(.sfai-home-v46) .home-tool .tool-icon{font-size:22px !important}
body:has(.sfai-home-v46) .live-pill{color:#ff8395 !important}
body:has(.sfai-home-v46) .home-bottom-links{
  display:flex !important;justify-content:center !important;gap:17px !important;
  flex-wrap:wrap !important;margin:18px 0 5px !important;
}
body:has(.sfai-home-v46) .home-bottom-links a{color:#8bb6dc !important;font-size:10px !important}
body:has(.sfai-home-v46) .app-bottom{
  background:rgba(2,8,20,.96) !important;border-top:1px solid #1a4774 !important;
  backdrop-filter:blur(18px) !important;
}
@media(min-width:700px){
 body:has(.sfai-home-v46) .wrap{max-width:900px !important}
 body:has(.sfai-home-v46) .home-hero.sfai-home-v46{min-height:430px !important;padding:27px 30px !important}
 body:has(.sfai-home-v46) .home-hero-content{margin-top:30px !important}
 body:has(.sfai-home-v46) .home-stat{padding:17px !important}
 body:has(.sfai-home-v46) .home-tools-grid{grid-template-columns:repeat(4,minmax(0,1fr)) !important}
}
@media(max-width:390px){
 body:has(.sfai-home-v46) .wrap{width:calc(100% - 18px) !important}
 body:has(.sfai-home-v46) .home-hero.sfai-home-v46{padding:15px !important;border-radius:21px !important}
 body:has(.sfai-home-v46) .home-hero-content h1{font-size:34px !important}
 body:has(.sfai-home-v46) .home-primary-action,body:has(.sfai-home-v46) .home-secondary-action{font-size:9px !important;padding:0 10px !important}
 body:has(.sfai-home-v46) .home-stat{padding:11px 5px !important}
 body:has(.sfai-home-v46) .home-stat strong{font-size:18px !important}
}
@media(prefers-reduced-motion:reduce){
 body:has(.sfai-home-v46) *,body:has(.sfai-home-v46) *:before,body:has(.sfai-home-v46) *:after{animation:none !important;transition:none !important;scroll-behavior:auto !important}
}

</style>
</head>

<body>
<div id="sfaiNotifyWidget" style="position:fixed;right:14px;bottom:16px;z-index:10000;font-family:Arial,sans-serif">
  <button id="sfaiNotifyOpen" type="button" aria-label="Notification settings"
    style="width:48px;height:48px;border-radius:50%;border:1px solid #168dbb;background:#102746;color:#fff;font-size:20px;box-shadow:0 4px 18px #0008">🔔</button>
  <section id="sfaiNotifyPanel" aria-label="SFAI notification settings"
    style="display:none;position:absolute;right:0;bottom:58px;width:min(310px,calc(100vw - 36px));padding:15px;background:#08172b;color:#eaf6ff;border:1px solid #168dbb;border-radius:14px;box-shadow:0 8px 28px #0009">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px">
      <b style="font-size:15px">SFAI Notifications</b>
      <button id="sfaiNotifyClose" type="button" style="width:auto;margin:0;padding:4px 9px;background:#243b5a;color:white">×</button>
    </div>
    <p style="font-size:12px;color:#b8d1e6;margin:8px 0 12px">Choose the alerts you want. Browser permission is requested only when you enable notifications.</p>
    <label style="display:flex;gap:9px;align-items:center;margin:10px 0;font-size:13px"><input id="sfaiUpcomingToggle" type="checkbox"> Upcoming match reminders (within 24 hours)</label>
    <label style="display:flex;gap:9px;align-items:center;margin:10px 0;font-size:13px"><input id="sfaiSoonToggle" type="checkbox"> Match starting soon (15 minutes)</label>
    <label style="display:flex;gap:9px;align-items:center;margin:10px 0;font-size:13px"><input id="sfaiLiveToggle" type="checkbox"> Match goes live</label>
    <label style="display:flex;gap:9px;align-items:center;margin:10px 0;font-size:13px"><input id="sfaiPredictionToggle" type="checkbox"> New match prediction generated</label>
    <label style="display:flex;gap:9px;align-items:center;margin:10px 0;font-size:13px"><input id="sfaiLeagueToggle" type="checkbox"> Important league match reminders</label>
    <label style="display:flex;gap:9px;align-items:center;margin:10px 0;font-size:13px"><input id="sfaiConfidenceToggle" type="checkbox"> High-confidence predictions (70%+)</label>
    <button id="sfaiNotifyEnable" type="button" style="width:100%;margin:10px 0 0;padding:10px;background:#087eaa;color:white;border:0;border-radius:8px;font-weight:bold">ENABLE BROWSER ALERTS</button>
    <p id="sfaiNotifyStatus" role="status" style="font-size:11px;color:#b8d1e6;margin:9px 0 0">Notifications are off.</p>
  </section>
</div>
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

<nav aria-label="Primary app navigation">
<a href="/">Home</a><a href="/live">Live</a><a href="/prediction">Predictions</a><a href="/accuracy">Analytics</a><a href="/profile">Profile</a>
</nav>

{% if error %}
<div class="error">⚠️ {{error}}</div>
{% endif %}

{% if message %}
<div class="notice">{{message}}</div>
{% endif %}

{% if page == "home" %}
<section class="home-hero sfai-home-v46">
 <div class="home-hero-top"><div class="home-brand-mark">♛</div><div><div class="home-brand-title">SFAI</div><div class="home-brand-sub">SUPER FOOTBALL AI</div></div><a class="hero-bell" href="/notifications" aria-label="Notification settings">♧</a></div>
 <div class="home-hero-content">
  <div class="home-live-label"><span class="home-live-pulse"></span> GLOBAL FOOTBALL INTELLIGENCE</div>
  <div class="home-tagline">SMART PREDICTIONS <i>•</i> BIGGER VICTORY</div>
  <h1>See The Game.<br><em>Know The Numbers.</em></h1>
  <p>AI-powered match insights, team data and football intelligence — all in one place.</p>
  <div class="home-hero-actions"><a href="/prediction" class="home-primary-action">ANALYZE A MATCH <span>↗</span></a><a href="/smart-board" class="home-secondary-action">GLOBAL AI BOARD</a></div>
 </div>
 <div class="hero-player-art" role="img" aria-label="Football stadium atmosphere"></div>
 <div class="hero-bottom-copy"><span>AI ANALYSIS</span><b>FOOTBALL DATA</b><span>GLOBAL INTELLIGENCE</span></div>
</section>
<div class="home-stat-row">
 <a class="home-stat" href="/table"><strong>GLOBAL</strong><small>LEAGUES</small><span>Explore competitions</span></a>
 <a class="home-stat" href="/accuracy"><strong>AI</strong><small>ANALYSIS</small><span>Data-led insights</span></a>
 <a class="home-stat" href="/live"><strong>LIVE</strong><small>MATCH CENTER</small><span>Follow match action</span></a>
</div>
<div class="section-head"><h2>Upcoming Matches</h2><a href="/fixtures">VIEW ALL ↗</a></div>
<div class="feature-match-card"><div class="feature-match-meta"><span>FEATURED FIXTURE</span><span id="homeFixtureLeague">GLOBAL</span></div><div id="homeFeaturedMatch" class="feature-match-body"><div class="feature-loading">Loading upcoming matches…</div></div><a id="homePredictLink" class="gold-cta" href="/prediction">VIEW MATCH ANALYSIS <span>→</span></a></div>
<a href="/smart-board" class="global-board-home-link"><span class="gbh-icon">✦</span><span class="gbh-copy"><b>SFAI GLOBAL AI BOARD</b><small>Global fixtures · Deep market analysis · AI intelligence</small></span><span class="gbh-arrow">→</span></a>
<!-- UPDATE 55: Snapshot text removed; the SFAI GLOBAL AI BOARD navigation card remains above. -->
<div class="section-head"><h2>SFAI Intelligence</h2><a href="/intelligence">EXPLORE ↗</a></div>
<div class="home-tools-grid">
 <a class="home-tool" href="/prediction"><span class="tool-icon">⚽</span><span><b>Match Prediction</b><small>Deep AI analysis</small></span><i>›</i></a>
 <a class="home-tool" href="/multiple"><span class="tool-icon">▦</span><span><b>Multiple Matches</b><small>Compare fixtures</small></span><i>›</i></a>
 <a class="home-tool" href="/team"><span class="tool-icon">↗</span><span><b>Team Form</b><small>Recent performance</small></span><i>›</i></a>
 <a class="home-tool" href="/h2h"><span class="tool-icon">⚔</span><span><b>Head to Head</b><small>Team comparison</small></span><i>›</i></a>
</div>
<div class="section-head"><h2><span class="live-pill"><span class="live-dot"></span> LIVE MATCH CENTER</span></h2><a href="/live">VIEW ALL ↗</a></div>
<div class="live-preview-card"><div id="homeLiveStatus" class="small">Checking live matches…</div><div id="homeLiveMatches"></div></div>
<div class="home-bottom-links"><a href="/accuracy">Accuracy</a><a href="/arena">Prediction Arena</a><a href="/notifications">Alerts</a></div>
<script>
(async()=>{
 const safe=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const team=(name,logo)=>`<div class="featured-team">${logo?`<img src="${safe(logo)}" alt="" loading="lazy" onerror="this.style.display='none'">`:'<span class="fallback-ball">⚽</span>'}<b>${safe(name||'Team')}</b></div>`;
 try{const r=await fetch('/api/fixtures',{headers:{'Accept':'application/json'}});const d=await r.json();if(!r.ok)throw Error();const ms=d.matches||[];const m=ms[0];const box=document.getElementById('homeFeaturedMatch');if(m){box.innerHTML=`${team(m.home,m.home_logo)}<div class="featured-vs">VS<small>${safe(m.date||'Kickoff TBD')}</small></div>${team(m.away,m.away_logo)}`;document.getElementById('homeFixtureLeague').textContent=safe(m.league||m.competition||'UPCOMING');}else{box.innerHTML='<div class="feature-loading">No upcoming fixture data is available right now.</div>';}}
 catch(e){document.getElementById('homeFeaturedMatch').innerHTML='<div class="feature-loading">Fixtures are temporarily unavailable. Try again shortly.</div>';}
 try{const r=await fetch('/api/live',{headers:{'Accept':'application/json'}});const d=await r.json();if(!r.ok)throw Error();const ms=(d.matches||[]).slice(0,2);document.getElementById('homeLiveStatus').textContent=ms.length?`${ms.length} live match(es) right now`:'No live matches at this moment';document.getElementById('homeLiveMatches').innerHTML=ms.map(m=>`<div class="live-preview-row">${team(m.home,m.home_logo)}<strong>${safe(m.home_score??'–')} : ${safe(m.away_score??'–')}</strong>${team(m.away,m.away_logo)}</div>`).join('');}
 catch(e){document.getElementById('homeLiveStatus').textContent='Live scores are temporarily unavailable.';}

})();
</script>

{% elif page == "profile" %}
<div class="screen-heading"><span class="screen-kicker">PERSONAL CONTROL</span><h1>Profile & Settings</h1><p>Manage your SFAI app preferences on this device.</p></div>
<div class="profile-hero"><div class="profile-avatar">♟</div><div><b>SFAI User</b><small>FOOTBALL FAN</small></div><span class="profile-crown">♛</span></div>
<div class="settings-card">
 <a class="settings-item" href="/notifications"><span class="settings-icon">🔔</span><span><b>Notification Settings</b><small>Choose your match alerts</small></span><i>›</i></a>
 <a class="settings-item" href="/team"><span class="settings-icon">⭐</span><span><b>Favorite Teams</b><small>Manage team interests</small></span><i>›</i></a>
 <a class="settings-item" href="/history"><span class="settings-icon">🕘</span><span><b>Prediction History</b><small>Review saved analysis</small></span><i>›</i></a>
 <a class="settings-item" href="/accuracy"><span class="settings-icon">🎯</span><span><b>Performance Center</b><small>Verified model results</small></span><i>›</i></a>
 <a class="settings-item" href="/intelligence"><span class="settings-icon">🧠</span><span><b>About SFAI</b><small>Global Football Intelligence · v43</small></span><i>›</i></a>
</div>

{% elif page == "notifications" %}
<div class="screen-heading"><span class="screen-kicker">PERSONAL ALERTS</span><h1>Notification Settings</h1><p>Choose which football updates SFAI can notify you about.</p></div>
<div class="settings-card notification-card">
 <div class="notify-choice"><span class="notify-icon">⚽</span><span><b>Upcoming Match</b><small>Reminder up to 24 hours before kickoff</small></span><label class="switch"><input id="nUpcoming" type="checkbox"><span></span></label></div>
 <div class="notify-choice"><span class="notify-icon">⏱️</span><span><b>15-Minute Alert</b><small>Before the match starts</small></span><label class="switch"><input id="n15" type="checkbox"><span></span></label></div>
 <div class="notify-choice"><span class="notify-icon">🔴</span><span><b>Live Match Alert</b><small>When a match goes live</small></span><label class="switch"><input id="nLive" type="checkbox"><span></span></label></div>
 <div class="notify-choice"><span class="notify-icon">🧠</span><span><b>Prediction Updates</b><small>When new analysis becomes available</small></span><label class="switch"><input id="nPrediction" type="checkbox"><span></span></label></div>
 <div class="notify-choice"><span class="notify-icon">🏆</span><span><b>Important League Matches</b><small>Selected major competitions</small></span><label class="switch"><input id="nLeague" type="checkbox"><span></span></label></div>
 <div class="notify-choice"><span class="notify-icon">🎯</span><span><b>High Confidence Alerts</b><small>Model confidence 70/100 or higher</small></span><label class="switch"><input id="nConfidence" type="checkbox"><span></span></label></div>
 <button type="button" id="saveAlerts" class="gold-cta">SAVE MY ALERT SETTINGS</button><p id="alertStatus" class="small" role="status">Your choices are stored on this device.</p>
</div>
<script>
(()=>{const ids=['nUpcoming','n15','nLive','nPrediction','nLeague','nConfidence'];const map={nUpcoming:'upcoming',n15:'soon',nLive:'live',nPrediction:'prediction',nLeague:'league',nConfidence:'confidence'};const key='sfai_notification_preferences_v2';let saved={};try{saved=JSON.parse(localStorage.getItem(key)||'{}')}catch(e){}ids.forEach(id=>document.getElementById(id).checked=!!saved[map[id]]);document.getElementById('saveAlerts').addEventListener('click',async()=>{const prefs={};ids.forEach(id=>prefs[map[id]]=document.getElementById(id).checked);try{localStorage.setItem(key,JSON.stringify(prefs));}catch(e){}const widgetMap={upcoming:'sfaiUpcomingToggle',soon:'sfaiSoonToggle',live:'sfaiLiveToggle',prediction:'sfaiPredictionToggle',league:'sfaiLeagueToggle',confidence:'sfaiConfidenceToggle'};Object.entries(widgetMap).forEach(([key,id])=>{const el=document.getElementById(id);if(el){el.checked=!!prefs[key];el.dispatchEvent(new Event('change',{bubbles:true}));}});const any=Object.values(prefs).some(Boolean);let status='Settings saved on this device.';if(any&&'Notification'in window&&Notification.permission==='default'){try{const permission=await Notification.requestPermission();status=permission==='granted'?'Settings saved. Browser notifications are permitted.':'Settings saved, but browser permission was not granted.';}catch(e){status='Settings saved. Notification permission could not be checked.';}}else if(any&&'Notification'in window&&Notification.permission==='denied'){status='Settings saved, but notifications are blocked in browser settings.';}else if(any){status='Settings saved. Alerts are active while SFAI is open; background delivery requires push-service configuration.';}document.getElementById('alertStatus').textContent=status;});})();
</script>

{% elif page == "predict" %}

<div class="screen-heading"><span class="screen-kicker">SFAI BRAIN</span><h1>Match Prediction</h1><p>Choose two teams to generate a data-led match assessment.</p></div>
<div class="card">
<h2>⚽ Build Your Analysis</h2>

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
<h3>🧠 SFAI Match Intelligence Engine</h3>
<p><b>Recent-form comparison:</b> {{prediction.intelligence.momentum_summary}}</p>
<div class="small">
<b>{{home_name}}</b> · {{prediction.intelligence.home_form.label}}
· Momentum {{prediction.intelligence.home_form.score}}/100
· Form {{prediction.intelligence.home_form.form or 'N/A'}}
· PPG {{prediction.intelligence.home_form.points_per_game if prediction.intelligence.home_form.points_per_game is not none else 'N/A'}}
</div>
<div class="small">
<b>{{away_name}}</b> · {{prediction.intelligence.away_form.label}}
· Momentum {{prediction.intelligence.away_form.score}}/100
· Form {{prediction.intelligence.away_form.form or 'N/A'}}
· PPG {{prediction.intelligence.away_form.points_per_game if prediction.intelligence.away_form.points_per_game is not none else 'N/A'}}
</div>
<p><b>Match-related news:</b> {{prediction.intelligence.news_count}} reports
· <b>Coverage:</b> {{prediction.intelligence.evidence_quality}}</p>
{% if prediction.intelligence.categories %}
{% for category in prediction.intelligence.categories %}
<div class="small"><b>{{category.name}}</b> — {{category.status}} ({{category.independent_sources}} publisher(s): {{category.publishers|join(', ')}})</div>
{% endfor %}
{% else %}
<p class="small">No recent match-specific reports were matched to these teams.</p>
{% endif %}
{% if prediction.intelligence['items'] %}
{% for article in prediction.intelligence['items'] %}
<div class="row"><b>{{article.title}}</b></div>
<p class="small">{{article.source}} · {{article.freshness}} · {{article.matched_teams|join(', ')}}</p>
{% if article.description %}<p class="small">{{article.description}}</p>{% endif %}
<a href="{{article.link}}" target="_blank" rel="noopener noreferrer">Read source →</a>
{% endfor %}
{% endif %}
<p class="small"><b>Model decision:</b> {{prediction.intelligence.decision_note}}</p>
<p class="small">{{prediction.intelligence.disclaimer}}</p>
</div>

<div class="notice">
<h3>🧠 SFAI BRAIN — FIVE-LAYER ANALYSIS</h3>
<div class="small"><b>Fast Brain:</b> {{prediction.sfai_brain.fast.status}} — {{prediction.sfai_brain.fast.note}}</div>
<div class="small"><b>Smart Brain:</b> {{prediction.sfai_brain.smart.status}} — {{prediction.sfai_brain.smart.note}}</div>
<div class="small"><b>Global Brain:</b> {{prediction.sfai_brain.global.status}} · {{prediction.sfai_brain.global.competition}} · Samples {{prediction.sfai_brain.global.home_sample}} / {{prediction.sfai_brain.global.away_sample}} · Sources {{prediction.sfai_brain.global.source_count}}</div>
<p class="small">{{prediction.sfai_brain.global.note}}</p>
<div class="small"><b>Learning Brain:</b> {{prediction.sfai_brain.learning.learning_status}} · Evaluated {{prediction.sfai_brain.learning.evaluated}} · 1X2 accuracy {{prediction.sfai_brain.learning.accuracy if prediction.sfai_brain.learning.accuracy is not none else 'N/A'}}% · Brier {{prediction.sfai_brain.learning.brier_score if prediction.sfai_brain.learning.brier_score is not none else 'N/A'}}</div>
<p class="small">{{prediction.sfai_brain.learning.note}}</p>
<div class="row"><b>Decision Brain: {{prediction.sfai_brain.decision.status}}</b></div>
<p><b>{{prediction.sfai_brain.decision.selection}}</b> · Model probability {{prediction.sfai_brain.decision.probability}}% · Required threshold {{prediction.sfai_brain.decision.threshold}}%</p>
<div class="small">Top model signals: {% for signal in prediction.sfai_brain.decision.top_signals %}{{signal.market}} {{signal.probability}}%{% if not loop.last %} · {% endif %}{% endfor %}</div>
<p class="small">{{prediction.sfai_brain.decision.rule}}</p>
<hr>
<div class="small"><b>Statistical matchup:</b> {{prediction.sfai_brain.context.tactical_proxy.summary}}</div>
<div class="small"><b>Weather:</b> {{prediction.sfai_brain.context.weather.status}} — {{prediction.sfai_brain.context.weather.note}}</div>
<div class="small"><b>Referee:</b> {{prediction.sfai_brain.context.referee.status}} — {{prediction.sfai_brain.context.referee.note}}</div>
<div class="small"><b>Lineups:</b> {{prediction.sfai_brain.context.lineups.status}} — {{prediction.sfai_brain.context.lineups.note}}</div>
</div>

<div class="notice">
<h3>Sports Mole Source Feed</h3>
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

<div class="prediction-section-title"><span>📊</span><div><h3>Match Outcome Probabilities</h3><small>SFAI statistical model estimate</small></div></div>
<div class="ring-grid prediction-rings">
 <div class="ring-stat"><div class="prob-donut green" style="--value:{{'%.1f'|format(prediction.home*100)}}"><b>{{'%.1f'|format(prediction.home*100)}}%</b></div><strong>1</strong><small>HOME</small></div>
 <div class="ring-stat"><div class="prob-donut blue" style="--value:{{'%.1f'|format(prediction.draw*100)}}"><b>{{'%.1f'|format(prediction.draw*100)}}%</b></div><strong>X</strong><small>DRAW</small></div>
 <div class="ring-stat"><div class="prob-donut red" style="--value:{{'%.1f'|format(prediction.away*100)}}"><b>{{'%.1f'|format(prediction.away*100)}}%</b></div><strong>2</strong><small>AWAY</small></div>
</div>
<div class="prediction-section-title"><span>⚽</span><div><h3>Goal Markets</h3><small>Probability estimates, not guarantees</small></div></div>
<div class="goal-market-grid">
{% for label,key in [('Over 1.5','over15'),('Over 2.5','over25'),('Over 3.5','over35'),('BTTS','btts')] %}
<div class="goal-market"><small>{{label}}</small><b>{{'%.1f'|format(prediction[key]*100)}}%</b><div class="market-track"><i style="width:{{prediction[key]*100}}%"></i></div></div>
{% endfor %}
</div>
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

{% elif page == "table" %}
<style>
.sfai-table-shell{padding:0;overflow:hidden;border:1px solid #234b76;background:linear-gradient(155deg,#0b1d36,#071326 65%,#06101f);border-radius:22px;box-shadow:0 16px 38px #0005}
.sfai-table-hero{padding:19px 17px 15px;background:radial-gradient(ellipse at 90% 0%,#087fbd44,transparent 48%),linear-gradient(120deg,#102d50,#0a1c35);border-bottom:1px solid #27517b}
.sfai-table-kicker{font-size:9px;font-weight:900;letter-spacing:1.7px;color:#78dfff}.sfai-table-hero h2{margin:8px 0 5px;color:#fff;font-size:23px;letter-spacing:-.5px}.sfai-table-hero p{margin:0;color:#9db9d8;font-size:11px;line-height:1.5}
.sfai-table-form{display:flex;gap:9px;align-items:end;padding:14px 15px;border-bottom:1px solid #1b3859}.sfai-table-form label{display:block;margin:0 0 6px;color:#8fb0d2;font-size:10px;font-weight:800;letter-spacing:.7px}.sfai-table-form .sfai-select-wrap{flex:1;min-width:0}.sfai-table-form select{width:100%;min-height:43px;margin:0;padding:0 12px;border:1px solid #31577f;border-radius:11px;background:#07172c;color:#f1f7ff;font-size:12px}.sfai-table-form button{width:auto;min-height:43px;margin:0;padding:0 15px;border:0;border-radius:11px;background:linear-gradient(100deg,#ffd45d,#f3a91d);color:#18243a;font-size:10px;font-weight:950;white-space:nowrap}
.sfai-table-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;padding:13px 14px}.sfai-table-metric{padding:11px;border:1px solid #1f456c;border-radius:13px;background:linear-gradient(145deg,#102a49,#09182d)}.sfai-table-metric span{display:block;color:#83a6c9;font-size:9px;letter-spacing:.7px}.sfai-table-metric b{display:block;margin-top:5px;color:#f5fbff;font-size:20px;line-height:1.1}.sfai-table-metric small{display:block;margin-top:4px;color:#6f91b6;font-size:8px}
.sfai-table-caption{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:4px 15px 11px;color:#91accb;font-size:10px}.sfai-table-caption strong{color:#d8eaff}.sfai-table-scroll{overflow-x:auto;padding:0 10px 12px;scrollbar-width:thin;scrollbar-color:#31577f #071326}.sfai-standings{width:100%;min-width:570px;border-collapse:separate;border-spacing:0;font-size:11px}.sfai-standings th{padding:11px 8px;background:#102846;color:#86b7df;text-align:center;font-size:9px;letter-spacing:.7px;border-top:1px solid #24496f;border-bottom:1px solid #24496f}.sfai-standings th:nth-child(2){text-align:left}.sfai-standings td{padding:10px 8px;text-align:center;color:#d5e4f5;border-bottom:1px solid #1b3452;font-variant-numeric:tabular-nums}.sfai-standings tbody tr{background:#0a1a30}.sfai-standings tbody tr:nth-child(even){background:#0d2039}.sfai-standings tbody tr:hover{background:#153556}.sfai-standings tbody tr:first-child td:first-child{color:#ffd45d;font-weight:950}.sfai-standings td:first-child{width:38px;color:#91abc8;font-weight:800}.sfai-standings td:last-child{color:#ffe083;font-weight:950}.sfai-team-cell{display:flex;align-items:center;gap:9px;min-width:170px;text-align:left}.sfai-team-cell img{width:25px;height:25px;object-fit:contain;flex:0 0 25px}.sfai-team-fallback{width:25px;height:25px;display:grid;place-items:center;border-radius:50%;background:#17385a;color:#9bdfff;font-size:13px}.sfai-team-cell b{color:#f1f6ff;font-size:11px;font-weight:750}.sfai-gd-positive{color:#50dba5!important}.sfai-gd-negative{color:#ff9a9a!important}.sfai-table-foot{padding:0 15px 15px;color:#6f8eaf;font-size:9px;line-height:1.5}
.sfai-table-empty{margin:15px;padding:16px;border:1px dashed #31577f;border-radius:13px;color:#a9c1dc;font-size:12px;line-height:1.6;background:#09182b}
@media(max-width:430px){.sfai-table-form{align-items:stretch;flex-direction:column}.sfai-table-form button{width:100%}.sfai-table-hero h2{font-size:21px}.sfai-table-metric{padding:9px}.sfai-table-metric b{font-size:18px}}
</style>
<section class="sfai-table-shell">
 <header class="sfai-table-hero"><div class="sfai-table-kicker">SFAI • OFFICIAL COMPETITION DATA</div><h2>🏆 League Standings</h2><p>Track the race for the title with verified team positions, points and goal statistics.</p></header>
 <form method="post" class="sfai-table-form"><div class="sfai-select-wrap"><label for="sfaiLeagueSelect">SELECT COMPETITION</label><select id="sfaiLeagueSelect" name="competition">{% for c,n in competitions.items() %}<option value="{{c}}" {% if selected==c %}selected{% endif %}>{{n}}</option>{% endfor %}</select></div><button type="submit">LOAD TABLE ↗</button></form>
 {% if rows %}
 <div class="sfai-table-metrics"><div class="sfai-table-metric"><span>TEAMS</span><b>{{rows|length}}</b><small>In this table</small></div><div class="sfai-table-metric"><span>LEADER</span><b style="font-size:14px;overflow-wrap:anywhere">{{rows[0][1]}}</b><small>Current top position</small></div><div class="sfai-table-metric"><span>TOP POINTS</span><b>{{rows[0][9]}}</b><small>Points earned</small></div></div>
 <div class="sfai-table-caption"><span><strong>{{competitions.get(selected, selected)}}</strong> · Standings</span><span>Updated from data provider</span></div>
 <div class="sfai-table-scroll"><table class="sfai-standings"><thead><tr><th>POS</th><th>CLUB</th><th>P</th><th>W</th><th>D</th><th>L</th><th>GF</th><th>GA</th><th>GD</th><th>PTS</th></tr></thead><tbody>
 {% for row in rows %}<tr><td>{% if row[0] == 1 %}♛{% else %}{{row[0]}}{% endif %}</td><td><div class="sfai-team-cell">{% if row|length > 10 and row[10] %}<img src="{{row[10]}}" alt="" loading="lazy" onerror="this.style.display='none';this.nextElementSibling.style.display='grid'">{% endif %}<span class="sfai-team-fallback" {% if row|length > 10 and row[10] %}style="display:none"{% endif %}>⚽</span><b>{{row[1]}}</b></div></td><td>{{row[2]}}</td><td>{{row[3]}}</td><td>{{row[4]}}</td><td>{{row[5]}}</td><td>{{row[6]}}</td><td>{{row[7]}}</td><td class="{% if row[8] > 0 %}sfai-gd-positive{% elif row[8] < 0 %}sfai-gd-negative{% endif %}">{% if row[8] > 0 %}+{% endif %}{{row[8]}}</td><td>{{row[9]}}</td></tr>{% endfor %}
 </tbody></table></div><div class="sfai-table-foot">P: Played · W: Won · D: Drawn · L: Lost · GF: Goals For · GA: Goals Against · GD: Goal Difference · PTS: Points. Official provider positions are preserved; incomplete tables are not displayed.</div>
 {% else %}<div class="sfai-table-empty">Select a competition and tap <b>LOAD TABLE</b> to view its latest verified standings. Knockout cups do not have a regular league table.</div>{% endif %}
</section>

{% elif page == "finished" %}
<div class="card"><h2>{{title}}</h2><form method="post"><label>Competition</label><select name="competition">{% for c,n in competitions.items() %}<option value="{{c}}" {% if selected==c %}selected{% endif %}>{{n}}</option>{% endfor %}</select><button>LOAD DATA</button></form>{% if rows %}<div class="table-wrap"><table><thead><tr>{% for h in headers %}<th>{{h}}</th>{% endfor %}</tr></thead><tbody>{% for row in rows %}<tr>{% for cell in row %}<td>{{cell}}</td>{% endfor %}</tr>{% endfor %}</tbody></table></div>{% endif %}</div>

{% elif page == "match_center" %}
<style>
.mc-shell{overflow:hidden;border:1px solid #214b75;border-radius:20px;background:#07172b;box-shadow:0 14px 36px #0005}
.mc-hero{padding:20px 14px 17px;text-align:center;background:radial-gradient(ellipse at 50% 0%,#087fbd55,transparent 65%),linear-gradient(135deg,#102b4b,#071426);border-bottom:1px solid #24496d}
.mc-league{font-size:10px;letter-spacing:1.2px;font-weight:900;color:#79cfff;text-transform:uppercase}.mc-date{margin-top:6px;color:#8eaaca;font-size:11px}
.mc-scoreline{display:grid;grid-template-columns:1fr auto 1fr;gap:10px;align-items:center;margin:19px 0 8px}.mc-team{min-width:0;color:#f2f7ff;font-weight:850;font-size:13px}.mc-team small{display:block;margin-top:8px;color:#91abc8;font-size:10px;font-weight:600}.mc-team.right{text-align:right}.mc-team.left{text-align:left}.mc-score{font-size:28px;font-weight:950;color:#fff;white-space:nowrap;font-variant-numeric:tabular-nums}.mc-status{color:#69d7ff;font-size:10px;font-weight:900;letter-spacing:1px}
.mc-tabs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;padding:10px;background:#091a30;border-bottom:1px solid #1b3a5b;position:sticky;top:0;z-index:5}.mc-tab{width:100%;min-width:0;border:1px solid #294d72;border-radius:10px;background:#0c2340;color:#a9bfd8;padding:11px 4px;font-size:10px;font-weight:950;letter-spacing:.25px;min-height:43px;white-space:nowrap;transition:background .15s,border-color .15s}.mc-tab.active{background:linear-gradient(135deg,#07517c,#123b61);border-color:#20b8ed;color:#9ceaff;box-shadow:inset 0 -2px #29c7f4}.mc-tab:focus-visible{outline:2px solid #ffd45c;outline-offset:2px}@media(min-width:600px){.mc-tabs{grid-template-columns:repeat(5,minmax(0,1fr))}}
.mc-panel{padding:14px;min-height:190px}.mc-section-title{margin:5px 0 12px;color:#ffd45c;font-size:12px;font-weight:950;letter-spacing:1px}.mc-card{padding:13px;margin:9px 0;border:1px solid #24496d;border-radius:14px;background:linear-gradient(145deg,#0d2542,#091a30)}.mc-muted{color:#9bb3ce;font-size:11px;line-height:1.65}.mc-row{display:flex;justify-content:space-between;gap:12px;padding:11px 3px;border-bottom:1px solid #1e3b5c;color:#c0d1e4;font-size:11px}.mc-row b{color:#f3f7ff;text-align:right}.mc-form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px}.mc-player{padding:10px;border-radius:9px;background:#102b49;margin:5px 0;color:#e0efff;font-size:11px}.mc-result{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:8px;align-items:center;padding:12px 8px;border-bottom:1px solid #1b3553;color:#dcecff;font-size:11px}.mc-result>span:last-child{text-align:right}.mc-result .score{font-weight:950;color:#fff;white-space:nowrap}.mc-result .date{display:block;color:#86a5c5;font-size:9px;margin-top:4px}.mc-back{display:inline-block;margin:12px 0;color:#7bdfff;font-size:11px;font-weight:850;text-decoration:none}.mc-loading{display:flex;align-items:center;gap:10px;padding:18px;color:#a9c2dd;font-size:12px}.mc-spinner{width:17px;height:17px;border:2px solid #315477;border-top-color:#32c9f5;border-radius:50%;animation:mcspin .7s linear infinite;flex:0 0 auto}@keyframes mcspin{to{transform:rotate(360deg)}}.mc-status-chip{display:inline-flex;align-items:center;gap:6px;padding:5px 9px;border-radius:20px;background:#0b3150;color:#8ce5ff;font-size:9px;font-weight:900}.mc-metric-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:10px 0}.mc-metric{padding:10px 7px;border:1px solid #214568;border-radius:11px;background:#0b2039;text-align:center}.mc-metric b{display:block;color:#fff;font-size:17px}.mc-metric small{display:block;color:#8da9c8;font-size:9px;margin-top:4px}@media(max-width:380px){.mc-form-grid{grid-template-columns:1fr}.mc-tab{min-width:70px;padding:11px 9px;font-size:9px}}
.sfai-fixture-open{display:grid!important;grid-template-columns:1fr auto 1fr;gap:8px;text-decoration:none;color:inherit;cursor:pointer}.sfai-fixture-open:active{background:#17395c}.sfai-open-hint{display:block;color:#69d7ff;font-size:8px;font-weight:900;margin-top:5px;letter-spacing:.5px}


/* UPDATE 62 — fix UPDATE 61 CSS placement: keep premium styles inside the Match Center style element */
/* UPDATE 61 — premium visual Match Center */
.mc-hero{position:relative;overflow:hidden;padding:22px 14px 18px;background:radial-gradient(ellipse at 15% 0%,#00b7ff33,transparent 42%),radial-gradient(ellipse at 85% 5%,#9b5cff2b,transparent 42%),linear-gradient(135deg,#102b4b,#071426 70%)}
.mc-scoreline{max-width:680px;margin:20px auto 10px}.mc-team{display:flex;flex-direction:column;align-items:center;gap:7px;font-size:12px}.mc-team.right,.mc-team.left{text-align:center}.mc-team-logo{width:48px;height:48px;object-fit:contain;filter:drop-shadow(0 5px 9px #0008)}
.mc-score{font-size:clamp(28px,7vw,38px);letter-spacing:2px;text-shadow:0 3px 18px #28b9ff55}.mc-status{display:inline-block;padding:5px 10px;border:1px solid #2b719a;border-radius:30px;background:#092b47}
.mc-tabs{grid-template-columns:repeat(5,minmax(0,1fr))!important;gap:5px;padding:10px 7px}.mc-tab{font-size:9px;letter-spacing:.4px;border-radius:12px}.mc-tab[data-tab="lineups"].active{background:linear-gradient(135deg,#087b55,#0c4a50);border-color:#39e0a0;color:#a8ffdb;box-shadow:inset 0 -2px #39e0a0}.mc-tab[data-tab="h2h"].active{background:linear-gradient(135deg,#6742a4,#352c69);border-color:#b99aff;color:#e4d7ff;box-shadow:inset 0 -2px #b99aff}.mc-tab[data-tab="comparison"].active{background:linear-gradient(135deg,#8b5b13,#5a3b15);border-color:#f6c75a;color:#ffe8a5;box-shadow:inset 0 -2px #f6c75a}.mc-tab[data-tab="stats"].active{background:linear-gradient(135deg,#075b87,#123b61);border-color:#20b8ed;color:#9ceaff}
.mc-panel{background:linear-gradient(180deg,#081a30,#071426)}.mc-section-title{display:flex;align-items:center;gap:8px;margin:8px 0 13px;font-size:12px}.mc-section-title:before{content:"";width:4px;height:15px;border-radius:5px;background:linear-gradient(#36d6ff,#8e7bff)}
.mc-card{box-shadow:0 7px 18px #0002}.mc-team-lineup{overflow:hidden;padding:0;border-color:#236b58;background:linear-gradient(155deg,#0d493c,#082b2b 75%)}.mc-team-lineup-head{display:flex;align-items:center;gap:10px;padding:13px 14px;background:#ffffff09;border-bottom:1px solid #ffffff17}.mc-team-lineup-head img{width:34px;height:34px;object-fit:contain}.mc-team-lineup-head b{color:#eafff5;font-size:13px}.mc-formation{margin-left:auto;color:#9af3ce;font-size:10px;font-weight:900}.mc-pitch{position:relative;margin:12px;border:1px solid #ffffff20;border-radius:10px;padding:12px 8px;background:linear-gradient(145deg,#103b35,#102b34);overflow:hidden}.mc-player-grid{position:relative;z-index:1;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px 5px}.mc-player{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;min-width:0;margin:0;padding:5px 2px;background:#061b24a8;border:1px solid #ffffff20;border-radius:9px;text-align:center}.mc-player-photo{width:34px;height:34px;object-fit:cover;border-radius:50%;border:2px solid #c8ffe5;background:#143c34}.mc-player-photo-credit{display:block;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#82d9ff;font-size:6px;text-decoration:none;letter-spacing:.2px}.mc-player-number{font-size:8px;color:#a8f6d3;font-weight:900}.mc-player-name{max-width:100%;overflow-wrap:anywhere;color:#f2fff8;font-size:9px;font-weight:800;line-height:1.2}.mc-player-position{color:#b6d9ca;font-size:8px}.mc-squad-list{padding:0 12px 12px}.mc-squad-title{padding:8px 2px;color:#a5e9ce;font-size:9px;font-weight:900;letter-spacing:.8px}.mc-squad-row{display:grid;grid-template-columns:32px 1fr auto;gap:8px;align-items:center;padding:7px 5px;border-bottom:1px solid #ffffff12;color:#e6fff3;font-size:10px}.mc-squad-row img{width:28px;height:28px;border-radius:50%;object-fit:cover;background:#173c35}.mc-squad-row small{color:#a3d1bd}.mc-stat-card{padding:12px;border:1px solid #214568;border-radius:13px;background:#0b2039;margin:9px 0}.mc-stat-head{display:flex;justify-content:space-between;gap:12px;color:#e7f4ff;font-size:10px;font-weight:850}.mc-stat-values{display:flex;justify-content:space-between;margin-top:7px;color:#b8d3ed;font-size:10px;font-weight:900}.mc-stat-track{height:7px;display:flex;overflow:hidden;border-radius:10px;background:#263c56;margin-top:7px}.mc-stat-home{background:linear-gradient(90deg,#16b8e8,#4fddff)}.mc-stat-away{background:linear-gradient(90deg,#b38cff,#8054df)}
.mc-form-card{border-color:#755c28;background:linear-gradient(145deg,#302712,#171f2c)}.mc-form-dots{display:flex;gap:5px;margin:11px 0 4px;flex-wrap:wrap}.mc-form-dot{width:25px;height:25px;border-radius:8px;display:grid;place-items:center;font-size:10px;font-weight:950;color:#071426}.mc-form-dot.W{background:#42d69a}.mc-form-dot.D{background:#f4c65b}.mc-form-dot.L{background:#ff777d}.mc-result{grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);padding:13px 8px}.mc-result .score{padding:5px 9px;border-radius:8px;background:#173653;border:1px solid #315b7e}.mc-h2h-card{border-color:#4a3a78;background:linear-gradient(145deg,#211b3e,#101c34)}.mc-h2h-card .score{background:#493675;border-color:#8064b6}.mc-event-row{display:grid;grid-template-columns:48px 1fr;gap:10px;align-items:center;padding:11px 8px;border-bottom:1px solid #1e3b5c}.mc-event-time{color:#4fd6ff;font-weight:950;font-size:11px}.mc-event-copy{color:#e6f3ff;font-size:11px}.mc-event-type{display:block;color:#9bb3ce;font-size:9px;margin-bottom:3px}
@media(max-width:390px){.mc-tabs{gap:3px;padding:8px 4px}.mc-tab{font-size:8px;padding:10px 1px}.mc-team-logo{width:38px;height:38px}.mc-player-photo{width:30px;height:30px}}
</style>

<section class="mc-shell" id="sfaiMatchCenter" data-event="{{event_id}}">
 <header class="mc-hero"><div class="mc-league" id="mcLeague">{{league or 'FOOTBALL MATCH CENTER'}}</div><div class="mc-date" id="mcDate">{{match_date or 'Match information'}}</div>
 <div class="mc-scoreline"><div class="mc-team left" id="mcHome"><span>{{home or 'Home Team'}}</span></div><div><div class="mc-score" id="mcScore">— : —</div><div class="mc-status" id="mcStatus">{{'MATCH DETAILS' if event_id else 'FIXTURE PREVIEW'}}</div></div><div class="mc-team right" id="mcAway"><span>{{away or 'Away Team'}}</span></div></div>
 <div class="mc-muted" id="mcSourceNote">Provider data will appear when available.</div></header>
 <nav class="mc-tabs" role="tablist" aria-label="Match information"><button type="button" class="mc-tab active" role="tab" aria-selected="true" data-tab="summary">SUMMARY</button><button type="button" class="mc-tab" role="tab" aria-selected="false" data-tab="stats">STATS</button><button type="button" class="mc-tab" role="tab" aria-selected="false" data-tab="lineups">LINEUPS</button><button type="button" class="mc-tab" role="tab" aria-selected="false" data-tab="h2h">H2H</button><button type="button" class="mc-tab" role="tab" aria-selected="false" data-tab="comparison">FORM</button></nav>
 <div class="mc-panel" id="mcPanel"><div class="mc-card mc-muted">Loading match information…</div></div>
</section><a class="mc-back" href="/fixtures">← BACK TO FIXTURES</a>
<script>
(()=>{const root=document.getElementById('sfaiMatchCenter');if(!root)return;const id=root.dataset.event;const params=new URLSearchParams(location.search);const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));let data=null,tab='summary';
const panel=document.getElementById('mcPanel');function empty(t){return '<div class="mc-card mc-muted">'+esc(t)+'</div>';}
function logo(url,name){return url?'<img class="mc-team-logo" src="'+esc(url)+'" alt="" onerror="this.style.display=\'none\'">':'';}
function resultRow(m,kind){return '<div class="mc-result '+(kind==='h2h'?'mc-h2h-card':'')+'"><span>'+esc(m.home)+'</span><span class="score">'+esc(m.score)+'</span><span>'+esc(m.away)+'<small class="date">'+esc(m.date||'')+'</small></span></div>';}
function render(){if(!data){panel.innerHTML=empty('Match data is not available yet.');return;}let h='';
if(tab==='summary'){h+='<div class="mc-section-title">MATCH OVERVIEW</div><div class="mc-card mc-muted">'+esc(data.note||'Verified match information from the provider.')+'</div>';if(data.events?.length){h+='<div class="mc-section-title">MATCH EVENTS</div><div class="mc-card">'+data.events.map(x=>'<div class="mc-event-row"><span class="mc-event-time">'+esc(x.time||'—')+'</span><span class="mc-event-copy"><small class="mc-event-type">'+esc(x.type||'MATCH EVENT')+'</small>'+esc(x.text||'')+'</span></div>').join('')+'</div>';}else h+=empty('No verified match events supplied for this fixture.');}
if(tab==='stats'){h+='<div class="mc-section-title">LIVE MATCH STATISTICS</div>';if(data.statistics?.length){const groups={};data.statistics.forEach(x=>{const k=x.name||'Statistic';(groups[k]||(groups[k]=[])).push(x);});h+=Object.entries(groups).map(([name,items])=>{const home=items.find(x=>x.team===data.home)||items[0],away=items.find(x=>x.team===data.away)||items[1];const parse=v=>{const n=parseFloat(String(v??'').replace('%','').replace(',','.'));return Number.isFinite(n)?Math.max(0,n):null;};const a=parse(home?.value),b=parse(away?.value),valid=a!==null&&b!==null&&!String(home?.value||'').includes('/')&&!String(away?.value||'').includes('/'),total=(a??0)+(b??0),pct=valid&&total>0?(a/total*100):50;return '<div class="mc-stat-card"><div class="mc-stat-head"><span>'+esc(name)+'</span><span>'+esc(home?.team||'')+' · '+esc(away?.team||'')+'</span></div><div class="mc-stat-values"><span>'+esc(home?.value??'—')+'</span><span>'+esc(away?.value??'—')+'</span></div>'+(valid&&total>0?'<div class="mc-stat-track"><span class="mc-stat-home" style="width:'+pct+'%"></span><span class="mc-stat-away" style="width:'+(100-pct)+'%"></span></div>':'')+'</div>';}).join('');}else h+=empty('Statistics are published by the provider during or after the match. Not available yet.');}
if(tab==='lineups'){h+='<div class="mc-section-title">SQUAD & PLAYER DETAILS</div>';if(data.lineups?.length){h+='<div class="mc-form-grid">'+data.lineups.map(team=>{const players=team.players||[];return '<article class="mc-card mc-team-lineup"><div class="mc-team-lineup-head">'+logo(team.logo,team.team)+'<b>'+esc(team.team)+'</b><span class="mc-formation">'+esc(team.formation||'SQUAD')+'</span></div><div class="mc-pitch"><div class="mc-player-grid">'+players.map(p=>'<div class="mc-player" data-player-name="'+esc(p.name)+'" data-player-team="'+esc(team.team)+'">'+(p.headshot?'<img class="mc-player-photo" src="'+esc(p.headshot)+'" alt="'+esc(p.name)+'" loading="lazy" onerror="this.style.display=\'none\'">':'<span class="mc-player-photo mc-player-photo-placeholder">⚽</span>')+'<span class="mc-player-number">'+esc(p.jersey||'')+'</span><span class="mc-player-name">'+esc(p.name)+'</span><span class="mc-player-position">'+esc(p.position||'Player')+'</span></div>').join('')+'</div></div></article>';}).join('')+'</div><div class="mc-muted">Player photos are displayed only when supplied by the provider or matched to a freely licensed Commons file. Photo credits link to the original file and license. Squad lists are not presented as a confirmed starting XI or tactical formation.</div>';}else h+=empty('The provider has not supplied player names or confirmed lineups for this match.');}
if(tab==='h2h'){h+='<div class="mc-section-title">HEAD-TO-HEAD · PREVIOUS MEETINGS</div>';h+=data.h2h?.length?data.h2h.map(m=>resultRow(m,'h2h')).join(''):empty(data.note||'No verified head-to-head results were found in the SFAI historical archive.');if(data.archive_league_matches!==undefined)h+='<div class="mc-muted">SFAI archive: '+esc(data.archive_league_matches)+' verified league matches · '+esc(data.archive_league||'league not mapped')+'</div>';}
if(tab==='comparison'){h+='<div class="mc-section-title">TEAM FORM · LAST 5–10 MATCHES</div>';if(data.comparison?.length){h+='<div class="mc-form-grid">'+data.comparison.map(team=>'<article class="mc-card mc-form-card"><b>'+esc(team.team)+'</b><div class="mc-muted">'+esc(team.played)+' verified matches · W '+esc(team.wins)+' · D '+esc(team.draws)+' · L '+esc(team.losses)+'</div><div class="mc-form-dots">'+(team.form||[]).map(x=>'<span class="mc-form-dot '+esc(x.result)+'" title="'+esc(x.opponent)+' · '+esc(x.score)+'">'+esc(x.result)+'</span>').join('')+'</div><div class="mc-muted">Goals '+esc(team.gf)+':'+esc(team.ga)+' · Avg scored '+esc(team.avg_gf)+'</div></article>').join('')+'</div>'; }else h+=empty('Recent result comparison is not available from the current provider.');h+='<div class="mc-section-title">LATEST COMPLETED RESULTS</div>'+(data.recent?.length?data.recent.map(m=>resultRow(m,'form')).join(''):empty('No recent completed results available.'));}
panel.innerHTML=h;if(tab==='lineups')hydratePlayerImages();}
async function hydratePlayerImages(){
 const cards=[...panel.querySelectorAll('.mc-player[data-player-name]')].filter(el=>!el.querySelector('img.mc-player-photo'));
 if(!cards.length)return;
 const players=cards.map(el=>({name:el.dataset.playerName||'',team:el.dataset.playerTeam||''}));
 try{const response=await fetch('/api/sfai/player-images',{method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({players})});if(!response.ok)return;const payload=await response.json();
  cards.forEach((card,index)=>{const item=(payload.images||[])[index];if(!item||!item.image_url)return;const placeholder=card.querySelector('.mc-player-photo-placeholder');if(!placeholder)return;const img=document.createElement('img');img.className='mc-player-photo';img.loading='lazy';img.alt=players[index].name;img.src=item.image_url;img.title=(item.artist||'')+' · '+(item.license||'');img.onerror=()=>{img.remove();};placeholder.replaceWith(img);if(item.file_page){const credit=document.createElement('a');credit.className='mc-player-photo-credit';credit.href=item.file_page;credit.target='_blank';credit.rel='noopener';credit.textContent='PHOTO · '+(item.artist?item.artist+' · ':'')+(item.license||'LICENSE');card.appendChild(credit);}});
 }catch(e){console.log('SFAI player image lookup unavailable',e);}
}
const loadedSections={core:false,h2h:false,comparison:false};const sectionBusy={h2h:false,comparison:false};
function showLoading(message){panel.innerHTML='<div class="mc-loading"><span class="mc-spinner"></span><span>'+esc(message||'Loading verified match data…')+'</span></div>';}
async function loadSection(section){if(!id||!['h2h','comparison'].includes(section)||loadedSections[section]||sectionBusy[section])return;sectionBusy[section]=true;if(tab===section)showLoading(section==='h2h'?'Loading head-to-head results…':'Loading recent team form…');try{const r=await fetch('/api/sfai/match-history/'+encodeURIComponent(id)+'?section='+section+'&home='+encodeURIComponent(params.get('home')||'')+'&away='+encodeURIComponent(params.get('away')||'')+'&league='+encodeURIComponent(params.get('league')||''),{headers:{'Accept':'application/json'}});const d=await r.json();if(!r.ok||d.ok===false)throw Error(d.note||d.error||'SFAI archive unavailable');data={...data,...d};loadedSections[section]=true;document.getElementById('mcSourceNote').textContent=d.note||document.getElementById('mcSourceNote').textContent;if(tab===section)render();}catch(e){if(tab===section)panel.innerHTML=empty('SFAI could not load this section: '+(e.message||'Unknown error')+'. Tap to retry.');}finally{sectionBusy[section]=false;}}
document.querySelectorAll('.mc-tab').forEach(b=>b.addEventListener('click',()=>{tab=b.dataset.tab;document.querySelectorAll('.mc-tab').forEach(x=>{const active=x===b;x.classList.toggle('active',active);x.setAttribute('aria-selected',active?'true':'false');});render();if(tab==='h2h'||tab==='comparison')loadSection(tab);}));
async function load(){if(!id){data={statistics:[],lineups:[],h2h:[],comparison:[],recent:[],note:'Fixture preview. Detailed provider event ID is not available; team names and kickoff information are shown without fabricated data.'};loadedSections.core=true;document.getElementById('mcSourceNote').textContent='Fixture preview · event detail ID unavailable';render();return;}showLoading('Loading match score and core details…');try{const r=await fetch('/api/match-center/'+encodeURIComponent(id)+'?section=core&home='+encodeURIComponent(params.get('home')||'')+'&away='+encodeURIComponent(params.get('away')||'')+'&league='+encodeURIComponent(params.get('league')||''),{headers:{'Accept':'application/json'}});const d=await r.json();if(!r.ok)throw Error(d.error||'Provider unavailable');data=d;loadedSections.core=true;document.getElementById('mcHome').innerHTML=(d.home_logo?'<img class=\"mc-team-logo\" src=\"'+esc(d.home_logo)+'\" alt=\"\">':'')+'<span>'+esc(d.home||params.get('home')||'Home')+'</span>';document.getElementById('mcAway').innerHTML=(d.away_logo?'<img class=\"mc-team-logo\" src=\"'+esc(d.away_logo)+'\" alt=\"\">':'')+'<span>'+esc(d.away||params.get('away')||'Away')+'</span>';document.getElementById('mcLeague').textContent=d.league||params.get('league')||'FOOTBALL';document.getElementById('mcDate').textContent=d.date||params.get('date')||'';document.getElementById('mcScore').textContent=(d.home_score??'—')+' : '+(d.away_score??'—');document.getElementById('mcStatus').textContent=d.status||'MATCH DETAILS';document.getElementById('mcSourceNote').textContent=d.note||'Verified provider data';render();}catch(e){panel.innerHTML=empty('Match information is temporarily unavailable. Check your connection and reload this page.');}}
load();
})();
</script>

{% elif page == "fixtures" %}
<style>.fixture-match.sfai-fixture-open{display:grid!important;grid-template-columns:1fr auto 1fr;gap:8px;text-decoration:none;color:inherit;cursor:pointer}.sfai-fixture-open:active{background:#17395c}.sfai-open-hint{display:block;color:#69d7ff;font-size:8px;font-weight:900;margin-top:5px;letter-spacing:.5px}</style>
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
<div class="screen-heading"><span class="live-pill"><span class="live-dot"></span> LIVE NOW</span><h1>Match Intelligence</h1><p>Live scores and match status from the available football data feed.</p></div>
<div class="live-screen-card"><div class="live-screen-top"><b>🔴 LIVE MATCHES</b><span>Display refresh · 30 sec | Provider sync · 15 min</span></div><div id="liveStatus" class="small">Loading live matches…</div><div id="liveMatches" class="live-screen-list"></div><button type="button" class="outline-action" onclick="loadLiveScores()">↻ REFRESH SCORES</button></div>
<div class="small live-disclaimer">Live statistics such as possession, shots, momentum and confirmed lineups are shown only when the provider supplies them. SFAI will not invent missing match data.</div>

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

{% elif page == "intelligence" %}
<div class="card">
  <h2>🧠 SFAI GLOBAL FOOTBALL INTELLIGENCE</h2>
  <p class="small">A live overview built from SFAI's available fixtures, saved predictions and verified completed results. Missing provider data is shown as unavailable, never invented.</p>
  <div class="grid">
    <div class="notice"><b>{{ intelligence_stats.total_predictions }}</b><div class="small">Saved Predictions</div></div>
    <div class="notice"><b>{{ intelligence_stats.evaluated }}</b><div class="small">Verified Evaluations</div></div>
    <div class="notice"><b>{{ intelligence_stats.accuracy }}%</b><div class="small">Verified 1X2 Accuracy</div></div>
    <div class="notice"><b>{{ intelligence_stats.pending }}</b><div class="small">Pending Evaluation</div></div>
  </div>
</div>

<div class="card">
  <h3>⚽ Upcoming Match Intelligence</h3>
  <p class="small">Upcoming fixtures are refreshed automatically from the same SFAI fixtures service.</p>
  <div id="sfaiIntelFixtureStatus" class="loading">Loading upcoming fixtures…</div>
  <div id="sfaiIntelFixtures"></div>
</div>

<div class="card">
  <h3>📈 Team Form & Match Intelligence</h3>
  <p class="small">Select a saved prediction to review its recorded xG, probabilities, competition and model confidence. For fresh team form, open the full Match Prediction analysis.</p>
  {% if intelligence_recent %}
    {% for item in intelligence_recent %}
      <div class="notice">
        <div class="row"><b>{{ item.home }} vs {{ item.away }}</b><span>{{ item.competition }}</span></div>
        <div class="row"><span>Expected goals</span><b>{{ item.home_xg if item.home_xg is not none else 'N/A' }} – {{ item.away_xg if item.away_xg is not none else 'N/A' }}</b></div>
        <div class="row"><span>1X2 probabilities</span><b>{{ item.home_probability }}% / {{ item.draw_probability }}% / {{ item.away_probability }}%</b></div>
        <div class="row"><span>Model confidence</span><b>{{ item.confidence }} · {{ item.confidence_score }}/100</b></div>
        <div class="small">{{ item.date_saved }} · {{ 'Evaluated' if item.evaluated else 'Awaiting verified result' }}</div>
      </div>
    {% endfor %}
  {% else %}
    <p class="small">No saved predictions yet. Analyze a match on the home page to populate this section.</p>
  {% endif %}
  <a href="/">Open Match Prediction →</a>
</div>

<div class="card">
  <h3>📊 Smart Market Comparison</h3>
  <p class="small">Market hit rates are calculated only from saved predictions that have verified final scores and stored probabilities.</p>
  {% if intelligence_markets %}
    {% for market in intelligence_markets %}
      <div class="row"><span>{{ market.label }} · {{ market.count }} evaluated</span><b>{{ market.accuracy }}%</b></div>
      <div class="bar"><div class="fill" style="width:{{ market.accuracy }}%"></div></div>
    {% endfor %}
  {% else %}
    <p class="small">Not enough verified market data yet. Market performance will appear automatically as predictions are evaluated.</p>
  {% endif %}
  <a href="/accuracy">View detailed accuracy →</a>
</div>

<div class="card">
  <h3>🎯 Prediction Performance & Model Calibration</h3>
  <div class="grid">
    <div class="notice"><b>{{ intelligence_stats.brier if intelligence_stats.brier is not none else 'N/A' }}</b><div class="small">1X2 Brier Score (lower is better)</div></div>
    <div class="notice"><b>{{ intelligence_stats.exact_rate }}%</b><div class="small">Exact Score Accuracy</div></div>
  </div>
  <p class="small">Confidence is not a guarantee. SFAI reports performance only on records with verified outcomes; pending or missing results are excluded.</p>
  <a href="/accuracy">Open Performance Tracker →</a>
</div>

<script>
(function(){
  const status=document.getElementById("sfaiIntelFixtureStatus");
  const host=document.getElementById("sfaiIntelFixtures");
  if(!status||!host)return;
  const safe=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  async function refresh(){
    try{
      const r=await fetch("/api/fixtures",{credentials:"same-origin",cache:"no-store"});
      if(!r.ok)throw new Error("Fixture service returned "+r.status);
      const d=await r.json(), matches=Array.isArray(d.matches)?d.matches:[];
      if(!matches.length){status.textContent="No upcoming fixtures currently available.";host.innerHTML="";return;}
      status.textContent=matches.length+" upcoming fixture(s) available · auto refresh every 5 minutes.";
      host.innerHTML=matches.slice(0,18).map(m=>'<div class="notice"><div class="row"><b>'+safe(m.home)+' vs '+safe(m.away)+'</b><span>'+safe(m.league||"Football")+'</span></div><div class="small">'+safe(m.date||"Kickoff time unavailable")+' · '+safe(m.status||"Scheduled")+'</div></div>').join("");
    }catch(e){status.textContent="Fixture feed temporarily unavailable. Saved SFAI analysis remains available."; }
  }
  refresh();setInterval(refresh,300000);
})();
</script>

{% elif page == "arena" %}

<div class="card arena-hero">
<h2>🏟️ SFAI Prediction Arena</h2>
<p class="small">Predict upcoming matches, challenge SFAI and compete on the global leaderboard.</p>
<div class="arena-score-rules">
<div><b>5 PTS</b><span>Exact score</span></div>
<div><b>2 PTS</b><span>Correct result</span></div>
<div><b>0 PTS</b><span>Incorrect result</span></div>
</div>
<p class="small">Free to play. Predictions lock automatically at kickoff. Results count only after a verified full-time score is found.</p>
</div>

<div class="card">
<h3>PLAYER PROFILE</h3>
{% if arena_profile %}
<div class="arena-profile-line"><b>{{arena_profile.display_name}}</b><span class="arena-tag">PLAYER</span></div>
<details class="arena-edit-profile">
<summary>Change display name</summary>
<form method="post" action="/arena/profile">
<input type="hidden" name="csrf_token" value="{{arena_csrf}}">
<label>Display name</label>
<input name="display_name" maxlength="24" minlength="2" value="{{arena_profile.display_name}}" required>
<button type="submit">UPDATE PROFILE</button>
</form>
</details>
{% else %}
<p class="small">Create a display name to enter the Arena. No password or payment is required.</p>
<form method="post" action="/arena/profile">
<input type="hidden" name="csrf_token" value="{{arena_csrf}}">
<label>Choose your display name</label>
<input name="display_name" maxlength="24" minlength="2" placeholder="Your football name" required>
<button type="submit">JOIN THE ARENA</button>
</form>
{% endif %}
</div>

{% if arena_profile %}
<div class="card">
<h3>📊 MY PERFORMANCE DASHBOARD</h3>
<p class="small">Your statistics update only after match results are verified.</p>
<div class="arena-stats-grid">
<div class="arena-stat"><b>{{arena_dashboard.points}}</b><span>Total Points</span></div>
<div class="arena-stat"><b>{{arena_dashboard.accuracy}}%</b><span>Result Accuracy</span></div>
<div class="arena-stat"><b>{{arena_dashboard.evaluated}}</b><span>Scored Picks</span></div>
<div class="arena-stat"><b>{{arena_dashboard.correct}}</b><span>Correct Results</span></div>
<div class="arena-stat"><b>{{arena_dashboard.exact}}</b><span>Exact Scores</span></div>
<div class="arena-stat"><b>{{arena_dashboard.current_streak}}</b><span>Current Win Streak</span></div>
<div class="arena-stat"><b>{{arena_dashboard.best_streak}}</b><span>Best Win Streak</span></div>
<div class="arena-stat"><b>{{arena_dashboard.predictions}}</b><span>Total Predictions</span></div>
<div class="arena-stat"><b>{{arena_dashboard.earned_achievements}}/{{arena_dashboard.achievements|length}}</b><span>Achievements</span></div>
</div>
<h3>📅 WEEKLY & MONTHLY PERFORMANCE</h3>
<div class="arena-stats">
<div class="arena-stat"><b>{{arena_dashboard.weekly.accuracy}}%</b><span>Weekly Accuracy</span></div>
<div class="arena-stat"><b>{{arena_dashboard.weekly.points}}</b><span>Weekly Points</span></div>
<div class="arena-stat"><b>{{arena_dashboard.monthly.accuracy}}%</b><span>Monthly Accuracy</span></div>
<div class="arena-stat"><b>{{arena_dashboard.monthly.points}}</b><span>Monthly Points</span></div>
</div>
<h3>🏅 PLAYER ACHIEVEMENTS</h3>
<div class="arena-achievements">
{% for achievement in arena_dashboard.achievements %}
<div class="arena-achievement {{'earned' if achievement.earned else 'locked'}}"><b>{{'🏆' if achievement.earned else '🔒'}} {{achievement.name}}</b>{{achievement.detail}}<small>{{'REWARD UNLOCKED' if achievement.earned else 'REWARD: BADGE'}}</small></div>
{% endfor %}
</div>
</div>
{% endif %}

{% if arena_message %}<div class="notice">{{arena_message}}</div>{% endif %}
{% if arena_error %}<div class="error">{{arena_error}}</div>{% endif %}

<div class="card">
<div class="arena-section-head"><h3>UPCOMING ARENA FIXTURES</h3><a href="/arena?refresh=1" class="arena-refresh">↻ Refresh</a></div>
<p class="small">Choose the exact score you expect. You can edit your pick until kickoff.</p>
{% if arena_fixtures %}
{% for fixture in arena_fixtures %}
<div class="arena-fixture">
<div class="arena-fixture-meta"><span>{{fixture.league}}</span><span class="arena-kickoff" data-utc="{{fixture.date}}">{{fixture.date}}</span></div>
<div class="arena-teams">
<div class="arena-team">{% if fixture.home_logo %}<img src="{{fixture.home_logo}}" alt="" onerror="this.style.display='none'">{% endif %}<b>{{fixture.home}}</b></div>
<span class="arena-vs">VS</span>
<div class="arena-team away">{% if fixture.away_logo %}<img src="{{fixture.away_logo}}" alt="" onerror="this.style.display='none'">{% endif %}<b>{{fixture.away}}</b></div>
</div>
{% if arena_profile %}
<form method="post" action="/arena/predict" class="arena-pick-form">
<input type="hidden" name="csrf_token" value="{{arena_csrf}}">
<input type="hidden" name="fixture_key" value="{{fixture.fixture_key}}">
<div class="arena-score-fields">
<label>{{fixture.home}} goals<input type="number" name="predicted_home" min="0" max="15" step="1" value="{{fixture.my_home if fixture.my_home is not none else ''}}" placeholder="0" required></label>
<label>{{fixture.away}} goals<input type="number" name="predicted_away" min="0" max="15" step="1" value="{{fixture.my_away if fixture.my_away is not none else ''}}" placeholder="0" required></label>
</div>
<button type="submit">{{'UPDATE MY PICK' if fixture.my_home is not none else 'SAVE MY PREDICTION'}}</button>
</form>
{% else %}
<p class="small">Join the Arena above to submit a prediction.</p>
{% endif %}
</div>
{% endfor %}
{% else %}
<div class="fixture-empty">No upcoming Arena fixtures are available from the connected data providers right now. Please check again later.</div>
{% endif %}
</div>

<div class="card">
<h3>🌍 GLOBAL LEADERBOARD</h3>
<p class="small">Ranked by verified points: 5 for an exact score and 2 for the correct 1X2 result.</p>
{% if arena_leaderboard %}
<div class="table-wrap"><table class="arena-table">
<thead><tr><th>Rank</th><th>Player</th><th>Points</th><th>Accuracy</th><th>Correct</th><th>Exact</th><th>Scored</th></tr></thead>
<tbody>
{% for player in arena_leaderboard %}
<tr{% if arena_profile and player.player_id == arena_player_id %} class="arena-me"{% endif %}>
<td>{{loop.index}}</td><td>{{player.display_name}}</td><td><b>{{player.points}}</b></td><td>{{(player.correct / player.evaluated * 100)|round(1) if player.evaluated else 0}}%</td><td>{{player.correct}}</td><td>{{player.exact}}</td><td>{{player.evaluated}}</td>
</tr>
{% endfor %}
</tbody></table></div>
{% else %}<p class="small">The leaderboard will appear after players submit predictions and match results are verified.</p>{% endif %}
</div>

<div class="card">
<h3>🤖 SFAI VS ARENA PLAYERS</h3>
<p class="small">SFAI generates its independent score forecast after a player submits a pick. The AI forecast is hidden until kickoff so players cannot copy it before predictions lock.</p>
<div class="row"><span>SFAI average points per scored match</span><b>{{arena_ai_comparison.ai.average_points if arena_ai_comparison.ai else 0}}</b></div>
<div class="row"><span>SFAI result accuracy</span><b>{{arena_ai_comparison.ai.accuracy if arena_ai_comparison.ai else 0}}%</b></div>
<div class="row"><span>Players average points per scored pick</span><b>{{arena_ai_comparison.users.average_points if arena_ai_comparison.users else 0}}</b></div>
<div class="row"><span>Players result accuracy</span><b>{{arena_ai_comparison.users.accuracy if arena_ai_comparison.users else 0}}%</b></div>
<div class="row"><span>Head-to-head status</span><b>{{arena_ai_comparison.leader}}</b></div>
<div class="small">SFAI scored matches: {{arena_ai_comparison.ai.evaluated if arena_ai_comparison.ai else 0}} · Player picks scored: {{arena_ai_comparison.users.evaluated if arena_ai_comparison.users else 0}}</div>
</div>

<div class="card">
<h3>🧠 SFAI PREDICTION INTELLIGENCE</h3>
<p class="small">Performance is measured only against uniquely matched, verified full-time results. This tracker reports model performance; it does not silently change prediction weights.</p>
<div class="arena-stats-grid">
<div class="arena-stat"><b>{{arena_intelligence.accuracy}}%</b><span>Verified 1X2 Accuracy</span></div>
<div class="arena-stat"><b>{{arena_intelligence.exact_accuracy}}%</b><span>Exact Score Accuracy</span></div>
<div class="arena-stat"><b>{{arena_intelligence.recent_accuracy}}%</b><span>Last {{arena_intelligence.recent_count}} Accuracy</span></div>
<div class="arena-stat"><b>{{arena_intelligence.evaluated}}</b><span>Verified AI Forecasts</span></div>
</div>
<div class="row"><span>Average goal error per team</span><b>{{arena_intelligence.mean_goal_error if arena_intelligence.mean_goal_error is not none else 'N/A'}}</b></div>
<div class="row"><span>1X2 Brier score (lower is better)</span><b>{{arena_intelligence.brier_score if arena_intelligence.brier_score is not none else 'N/A'}}</b></div>
<div class="row"><span>Tracking status</span><b>{{arena_intelligence.status}}</b></div>
{% if arena_intelligence.confidence %}
<h4>CONFIDENCE PERFORMANCE</h4>
{% for item in arena_intelligence.confidence %}
<div class="row"><span>{{item.label}} · {{item.count}} matches</span><b>{{item.accuracy}}%</b></div>
{% endfor %}
{% endif %}
<p class="small">Market-by-market accuracy (corners, cards, shots, BTTS and totals) will only be shown when those markets have stored forecasts and verified settlement data. No missing data is treated as a correct pick.</p>
</div>

<div class="card">
<h3>🏅 WEEKLY CHAMPIONS</h3>
{% if arena_weekly_leaderboard %}
<div class="table-wrap"><table class="arena-table"><thead><tr><th>Rank</th><th>Player</th><th>Points</th><th>Accuracy</th><th>Correct</th></tr></thead><tbody>
{% for player in arena_weekly_leaderboard %}<tr><td>{{loop.index}}</td><td>{{player.display_name}}</td><td><b>{{player.points}}</b></td><td>{{(player.correct / player.evaluated * 100)|round(1) if player.evaluated else 0}}%</td><td>{{player.correct}}</td></tr>{% endfor %}
</tbody></table></div>
{% else %}<p class="small">Weekly rankings will appear after players make predictions.</p>{% endif %}
</div>

<div class="card">
<h3>👑 MONTHLY CHAMPIONS</h3>
<p class="small">Current-month rankings include verified results only. Standings update as completed matches are confirmed.</p>
{% if arena_monthly_champions %}
<div class="arena-month-label">{{arena_month_label}}</div>
<div class="table-wrap"><table class="arena-table"><thead><tr><th>Rank</th><th>Player</th><th>Points</th><th>Correct</th><th>Exact</th><th>Scored</th></tr></thead><tbody>
{% for player in arena_monthly_champions %}
<tr{% if arena_profile and player.player_id == arena_player_id %} class="arena-me"{% endif %}><td>{{loop.index}}</td><td>{{player.display_name}}</td><td><b>{{player.points}}</b></td><td>{{player.correct}}</td><td>{{player.exact}}</td><td>{{player.evaluated}}</td></tr>
{% endfor %}
</tbody></table></div>
{% else %}<p class="small">Monthly champions will appear after at least one Arena prediction receives a verified result this month.</p>{% endif %}
</div>

<div class="card">
<h3>🔥 WINNING STREAKS</h3>
<p class="small">Players are ranked by consecutive correct results from their latest verified matches.</p>
{% if arena_streak_leaderboard %}
<div class="table-wrap"><table class="arena-table"><thead><tr><th>Rank</th><th>Player</th><th>Current Streak</th></tr></thead><tbody>
{% for player in arena_streak_leaderboard %}<tr{% if arena_profile and player.player_id == arena_player_id %} class="arena-me"{% endif %}><td>{{loop.index}}</td><td>{{player.display_name}}</td><td><b>{{player.streak}} wins</b></td></tr>{% endfor %}
</tbody></table></div>
{% else %}<p class="small">Winning streaks will appear after verified results are recorded.</p>{% endif %}
</div>

<div class="card">
<h3>MY PREDICTION RECORD</h3>
{% if arena_predictions %}
<div class="table-wrap"><table class="arena-table">
<thead><tr><th>Match</th><th>Your pick</th><th>SFAI pick</th><th>Actual</th><th>Your status</th><th>Points</th></tr></thead>
<tbody>
{% for pick in arena_predictions %}
<tr><td>{{pick.home_team}} vs {{pick.away_team}}</td><td>{{pick.predicted_home}} - {{pick.predicted_away}}</td><td>{% if pick.ai_visible %}{{pick.ai_home}} - {{pick.ai_away}}{% else %}Hidden until kickoff{% endif %}</td><td>{% if pick.evaluated %}{{pick.actual_home}} - {{pick.actual_away}}{% else %}—{% endif %}</td><td>{% if pick.evaluated %}{% if pick.exact_correct %}EXACT{% elif pick.result_correct %}CORRECT RESULT{% else %}MISSED{% endif %}{% else %}PENDING{% endif %}</td><td>{{pick.points}}</td></tr>
{% endfor %}
</tbody></table></div>
{% else %}<p class="small">Your submitted predictions will appear here.</p>{% endif %}
</div>

<div class="small arena-footnote">Arena profiles are anonymous and tied to this browser session. Clearing browser data or switching devices creates a separate player identity. Match results are scored only when a connected provider confirms the full-time score.</div>

{% elif page == "accuracy" %}
<div class="screen-heading"><span class="screen-kicker">MODEL PERFORMANCE</span><h1>Analytics & Accuracy</h1><p>Verified results from predictions evaluated by SFAI. Pending matches are not counted as correct or incorrect.</p></div>
<div class="analytics-hero"><div class="accuracy-donut" style="--rate:{{rate}}"><div><strong>{{rate}}%</strong><small>1X2 ACCURACY</small></div></div><div class="analytics-side"><div><b>{{total}}</b><small>Evaluated</small></div><div><b>{{correct}}</b><small>Correct 1X2</small></div><div><b>{{exact}}</b><small>Exact scores</small></div></div></div>
<div class="settings-card analytics-markets"><h3>Performance by Market</h3>
{% for label,values in market_rates.items() %}
<div class="market-performance"><div><span>{{label}}</span><b>{{values[2] if values[1] else '—'}}{% if values[1] %}%{% endif %}</b></div><div class="market-track"><i style="width:{{values[2] if values[1] else 0}}%"></i></div><small>{{values[0]}} correct from {{values[1]}} evaluated</small></div>
{% else %}<p class="small">Market performance will appear after completed matches are evaluated.</p>{% endfor %}
</div>
<div class="settings-card analytics-markets"><h3>Confidence Performance</h3>
{% if confidence_stats %}{% for label,values in confidence_stats.items() %}<div class="setting-row"><span>{{label}}</span><b>{{values[0]}} / {{values[1]}}</b></div>{% endfor %}{% else %}<p class="small">Confidence performance will appear after predictions are evaluated.</p>{% endif %}
<div class="setting-row"><span>Exact score rate</span><b>{{exact_rate}}%</b></div>
<div class="setting-row"><span>1X2 Brier score</span><b>{% if brier_score is not none %}{{brier_score}}{% else %}N/A{% endif %}</b></div>
</div>
<div class="settings-card analytics-actions"><h3>Verified Result Management</h3><form method="post"><button name="action" value="auto_check" class="gold-cta">CHECK VERIFIED COMPLETED RESULTS</button></form>
<p class="small">SFAI evaluates only verified completed results. Predictions without a confirmed result remain pending.</p>
{% if pending %}<form method="post"><label>Pending Prediction</label><select name="index">{% for i,p in pending %}<option value="{{i}}">{{p.home}} vs {{p.away}}</option>{% endfor %}</select><div class="score-input-grid"><label>Actual Home Goals<input type="number" min="0" name="actual_home" required></label><label>Actual Away Goals<input type="number" min="0" name="actual_away" required></label></div><button>SAVE VERIFIED SCORE</button></form>{% else %}<p class="small">No pending predictions to evaluate manually.</p>{% endif %}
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
<nav class="app-bottom" aria-label="Main app navigation">
 <a href="/" class="{% if page == 'home' %}active{% endif %}"><span>⌂</span>HOME</a>
 <a href="/live" class="{% if page == 'live' %}active{% endif %}"><span>◉</span>LIVE</a>
 <a href="/prediction" class="{% if page == 'predict' %}active{% endif %}"><span>⚽</span>PREDICT</a>
 <a href="/accuracy" class="{% if page == 'accuracy' %}active{% endif %}"><span>▥</span>ANALYTICS</a>
 <a href="/smart-board" class=""><span>🧠</span>AI BOARD</a>
 <a href="/profile" class="{% if page == 'profile' or page == 'notifications' %}active{% endif %}"><span>♙</span>PROFILE</a>
</nav>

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
        html+='<a class="fixture-match sfai-fixture-open" href="/match-center/'+encodeURIComponent(m.id||'preview')+'?home='+encodeURIComponent(m.home||'')+'&away='+encodeURIComponent(m.away||'')+'&league='+encodeURIComponent(m.league||'')+'&date='+encodeURIComponent(m.date||'')+'"><div class="fixture-team">'+homeImg+'<span>'+safeFixtureText(m.home)+'</span></div><div class="fixture-time">'+safeFixtureText(fixtureClock(m.date))+'<small class="fixture-status">'+safeFixtureText(m.status||'Scheduled')+'</small><small class="sfai-open-hint">MATCH CENTER ↗</small></div><div class="fixture-team away"><span>'+safeFixtureText(m.away)+'</span>'+awayImg+'</div></a>';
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

function formatArenaKickoffs(){
 document.querySelectorAll(".arena-kickoff[data-utc]").forEach(el=>{
  const d=new Date(el.dataset.utc);
  if(!Number.isNaN(d.getTime())) el.textContent=d.toLocaleString(undefined,{weekday:"short",day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"});
 });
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
    status.textContent="Refreshing live match feed…";
    const esc=value=>String(value??"").replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
    const team=(name,logo)=>`<div class="featured-team">${logo?`<img src="${esc(logo)}" alt="" loading="lazy" onerror="this.style.display='none'">`:'<span class="fallback-ball">⚽</span>'}<b>${esc(name||"Team")}</b></div>`;
    try{
        const response=await fetch("/api/live",{headers:{"Accept":"application/json"}});
        const data=await response.json();
        if(!response.ok) throw new Error(data.error||"Unable to load scores.");
        const matches=data.matches||[];
        box.innerHTML="";
        if(!matches.length){status.textContent="No live matches at this moment.";box.innerHTML='<div class="feature-loading">No matches are currently live. Visit Fixtures to see upcoming games.</div>';return;}
        status.textContent=matches.length+" match(es) in the live feed · "+(data.provider||"verified provider")+(data.cached?" · cached":"");
        matches.forEach(match=>{
            const card=document.createElement("article");
            card.className="live-match-card";
            card.innerHTML=`<div class="live-match-meta"><span>${esc(match.league||"FOOTBALL")}</span><span>${esc(match.status||"LIVE")}</span></div><div class="live-match-teams">${team(match.home,match.home_logo)}<div class="live-score">${esc(match.home_score??"–")} : ${esc(match.away_score??"–")}<small>● ${esc(match.state==="in"?"LIVE":match.status||"MATCH")}</small></div>${team(match.away,match.away_logo)}</div>${match.provider==="API-Football"?'':`<button type="button" class="live-detail-button" data-event="${esc(match.id||"")}">MATCH DETAILS ＋</button>`}<a class="live-detail-button" style="display:block;text-align:center;text-decoration:none" href="/match-center/${encodeURIComponent(match.id||'preview')}?home=${encodeURIComponent(match.home||'')}&away=${encodeURIComponent(match.away||'')}&league=${encodeURIComponent(match.league||'')}&date=${encodeURIComponent(match.date||'')}">OPEN MATCH CENTER ↗</a><div class="live-detail-content" hidden></div>`;
            const detailButton=card.querySelector('button.live-detail-button');
            if(detailButton) detailButton.addEventListener('click',async()=>{
                const panel=card.querySelector('.live-detail-content');
                if(!match.id){panel.hidden=false;panel.textContent='Detailed match data is not available for this fixture.';return;}
                if(!panel.hidden){panel.hidden=true;detailButton.textContent='MATCH DETAILS ＋';return;}
                panel.hidden=false;panel.innerHTML='<p class="small">Loading provider match details…</p>';detailButton.textContent='HIDE DETAILS −';
                try{const detailResponse=await fetch('/api/live/'+encodeURIComponent(match.id));const detail=await detailResponse.json();if(!detailResponse.ok)throw Error();
                    let html='';if(detail.statistics&&detail.statistics.length){html+='<b class="detail-title">MATCH STATISTICS</b>'+detail.statistics.map(x=>'<div class="detail-stat"><span>'+esc(x.team)+' · '+esc(x.name)+'</span><b>'+esc(x.value)+'</b></div>').join('');}
                    if(detail.lineups&&detail.lineups.length){html+='<b class="detail-title">AVAILABLE LINEUPS</b>'+detail.lineups.map(x=>'<div class="detail-lineup"><b>'+esc(x.team)+'</b><small>'+x.players.map(p=>esc(p.name)+(p.position?' ('+esc(p.position)+')':'')).join(' · ')+'</small></div>').join('');}
                    panel.innerHTML=html||'<p class="small">The provider has not supplied detailed statistics or confirmed lineups for this match.</p>';
                }catch(e){panel.innerHTML='<p class="small">Match details are temporarily unavailable.</p>';}
            });
            box.appendChild(card);
        });
    }catch(e){status.textContent="Live scores are temporarily unavailable.";box.innerHTML='<div class="feature-loading">The live data provider did not respond. Please try again shortly.</div>';}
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
    formatArenaKickoffs();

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

    // Installable PWA support (Android/desktop Chromium).
    if ("serviceWorker" in navigator && location.protocol === "https:") {
        navigator.serviceWorker.register("/sw.js").catch(()=>{});
    }
    const installBar = document.getElementById("sfaiInstallBar");
    const installBtn = document.getElementById("sfaiInstallBtn");
    const closeBtn = document.getElementById("sfaiInstallClose");
    let installPromptEvent = null;
    const isStandalone = window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;
    if (installBar && !isStandalone && !sessionStorage.getItem("sfaiInstallDismissed")) {
        window.addEventListener("beforeinstallprompt", event => {
            event.preventDefault(); installPromptEvent = event; installBar.style.display = "flex";
        });
        // iPhone/iPad users can install through Safari's Share menu.
        if (/iphone|ipad|ipod/i.test(navigator.userAgent) && !window.navigator.standalone) {
            installBar.style.display = "flex";
            installBtn.textContent = "HOW TO ADD";
        }
    }
    if (installBtn) installBtn.addEventListener("click", async () => {
        if (installPromptEvent) {
            installPromptEvent.prompt();
            try { await installPromptEvent.userChoice; } catch (_) {}
            installPromptEvent = null; installBar.style.display = "none";
        } else if (/iphone|ipad|ipod/i.test(navigator.userAgent)) {
            alert("To install SFAI: tap the Share button in Safari, then choose Add to Home Screen.");
        }
    });
    if (closeBtn) closeBtn.addEventListener("click", () => {
        installBar.style.display = "none"; sessionStorage.setItem("sfaiInstallDismissed", "1");
    });

    // SFAI opt-in browser notifications. These are page-active reminders;
    // background push delivery requires a separately configured push server.
    const notifyPanel = document.getElementById("sfaiNotifyPanel");
    const notifyOpen = document.getElementById("sfaiNotifyOpen");
    const notifyClose = document.getElementById("sfaiNotifyClose");
    const notifyEnable = document.getElementById("sfaiNotifyEnable");
    const notifyStatus = document.getElementById("sfaiNotifyStatus");
    const upcomingToggle = document.getElementById("sfaiUpcomingToggle");
    const soonToggle = document.getElementById("sfaiSoonToggle");
    const liveToggle = document.getElementById("sfaiLiveToggle");
    const predictionToggle = document.getElementById("sfaiPredictionToggle");
    const leagueToggle = document.getElementById("sfaiLeagueToggle");
    const confidenceToggle = document.getElementById("sfaiConfidenceToggle");
    const notifyPrefsKey = "sfai_notification_preferences_v2";
    let notifyPrefs = {upcoming:false, soon:false, live:false, prediction:false, league:false, confidence:false};
    try { notifyPrefs = Object.assign(notifyPrefs, JSON.parse(localStorage.getItem(notifyPrefsKey) || "{}")); } catch (_) {}
    const toggles = [
        ["upcoming", upcomingToggle], ["soon", soonToggle], ["live", liveToggle],
        ["prediction", predictionToggle], ["league", leagueToggle], ["confidence", confidenceToggle]
    ];
    toggles.forEach(([key, el]) => { if (el) el.checked = !!notifyPrefs[key]; });

    const saveNotifyPrefs = () => {
        toggles.forEach(([key, el]) => { notifyPrefs[key] = !!(el && el.checked); });
        try { localStorage.setItem(notifyPrefsKey, JSON.stringify(notifyPrefs)); } catch (_) {}
        updateNotifyStatus();
        if (notificationSupported && Notification.permission === "granted" && anyNotifyPreference()) {
            checkSFAIFixtureAlerts();
            checkSFAIPredictionAlert();
        }
    };
    toggles.forEach(([, el]) => { if (el) el.addEventListener("change", saveNotifyPrefs); });
    if (notifyOpen && notifyPanel) notifyOpen.addEventListener("click", () => {
        notifyPanel.style.display = notifyPanel.style.display === "block" ? "none" : "block";
    });
    if (notifyClose && notifyPanel) notifyClose.addEventListener("click", () => notifyPanel.style.display = "none");

    const notificationSupported = ("Notification" in window) && ("serviceWorker" in navigator);
    const anyNotifyPreference = () => toggles.some(([key]) => !!notifyPrefs[key]);
    const updateNotifyStatus = () => {
        if (!notifyStatus) return;
        if (!notificationSupported) notifyStatus.textContent = "This browser does not support app notifications.";
        else if (Notification.permission === "denied") notifyStatus.textContent = "Notifications are blocked in browser settings.";
        else if (Notification.permission === "granted" && anyNotifyPreference()) notifyStatus.textContent = "Your selected alerts are enabled on this device while SFAI is open.";
        else notifyStatus.textContent = "Choose one or more alerts, then enable browser notifications.";
    };
    updateNotifyStatus();

    if (notifyEnable) notifyEnable.addEventListener("click", async () => {
        saveNotifyPrefs();
        if (!notificationSupported) { updateNotifyStatus(); return; }
        if (!anyNotifyPreference()) {
            if (notifyStatus) notifyStatus.textContent = "Select at least one alert type first.";
            return;
        }
        try {
            const permission = await Notification.requestPermission();
            if (permission === "granted") {
                const reg = await navigator.serviceWorker.ready;
                if (reg.showNotification) await reg.showNotification("SFAI notifications enabled", {
                    body:"Your selected match alerts are active on this device.",
                    icon:"/pwa-icon-192.png",
                    tag:"sfai-notifications-enabled"
                });
            }
        } catch (_) {}
        updateNotifyStatus();
        if (Notification.permission === "granted") {
            checkSFAIFixtureAlerts();
            checkSFAIPredictionAlert();
        }
    });

    const notifiedMatchesKey = "sfai_notified_matches_v2";
    const getNotifiedMatches = () => {
        try { return JSON.parse(localStorage.getItem(notifiedMatchesKey) || "{}"); } catch (_) { return {}; }
    };
    const sendSFAINotification = async (title, body, tag) => {
        if (!notificationSupported || Notification.permission !== "granted") return;
        try {
            const reg = await navigator.serviceWorker.ready;
            if (reg.showNotification) {
                await reg.showNotification(title, {body, icon:"/pwa-icon-192.png", badge:"/pwa-icon-192.png", tag, renotify:false});
            } else {
                new Notification(title, {body, icon:"/pwa-icon-192.png", tag});
            }
        } catch (_) {}
    };
    const importantLeague = match => {
        const label = String(match.league || "").toLowerCase();
        const code = String(match.competition_code || "").toUpperCase();
        return ["PL","PD","BL1","SA","FL1","CL","EL","PPL","DED","FAC","EFL","MLS"].includes(code) ||
            /premier league|la liga|bundesliga|serie a|ligue 1|champions league|europa league|fa cup|carabao cup|eredivisie|primeira liga|major league soccer/.test(label);
    };
    const checkSFAIFixtureAlerts = async () => {
        if (!anyNotifyPreference() || Notification.permission !== "granted") return;
        try {
            const response = await fetch("/api/fixtures", {credentials:"same-origin"});
            if (!response.ok) return;
            const data = await response.json();
            const matches = Array.isArray(data.matches) ? data.matches : [];
            const now = Date.now();
            const notified = getNotifiedMatches();
            let changed = false;
            matches.forEach(match => {
                const kickoff = new Date(match.date).getTime();
                if (!Number.isFinite(kickoff) || !match.home || !match.away) return;
                const key = String(match.id || (match.league+"|"+match.home+"|"+match.away+"|"+match.date));
                const status = String(match.status || match.state || "").toLowerCase();
                const title = match.home + " vs " + match.away;
                const mins = (kickoff-now)/60000;
                const isPreMatch = !/final|finished|post|full.?time|cancel|postponed/.test(status) && !/live|in.?play|1st half|2nd half|half time/.test(status);
                if (notifyPrefs.upcoming && isPreMatch && mins > 15 && mins <= 24*60 && !notified[key+":upcoming"]) {
                    sendSFAINotification("Upcoming match", title+" starts within 24 hours.", "sfai-upcoming-"+key);
                    notified[key+":upcoming"] = now; changed = true;
                }
                if (notifyPrefs.soon && isPreMatch && mins > 0 && mins <= 15 && !notified[key+":soon"]) {
                    sendSFAINotification("Match starting soon", title+" is scheduled to kick off in 15 minutes or less.", "sfai-soon-"+key);
                    notified[key+":soon"] = now; changed = true;
                }
                const liveNow = /live|in play|in_play|1st half|2nd half|half time/.test(status);
                if (notifyPrefs.live && liveNow && !notified[key+":live"]) {
                    sendSFAINotification("Match is live", title+" has started.", "sfai-live-"+key);
                    notified[key+":live"] = now; changed = true;
                }
                if (notifyPrefs.league && importantLeague(match) && isPreMatch && mins > 0 && mins <= 24*60 && !notified[key+":league"]) {
                    sendSFAINotification("Important league match", title+" · "+(match.league || "Major competition"), "sfai-league-"+key);
                    notified[key+":league"] = now; changed = true;
                }
            });
            if (changed) {
                const keys = Object.keys(notified);
                if (keys.length > 700) keys.slice(0, keys.length-700).forEach(k => delete notified[k]);
                localStorage.setItem(notifiedMatchesKey, JSON.stringify(notified));
            }
        } catch (_) {}
    };

    const checkSFAIPredictionAlert = () => {
        if (!notificationSupported || Notification.permission !== "granted") return;
        if (!notifyPrefs.prediction && !notifyPrefs.confidence) return;
        const resultCard = document.querySelector(".result");
        if (!resultCard) return;
        const teams = resultCard.querySelector(".prediction-teams");
        const teamNames = teams ? teams.innerText.replace(/\s+/g, " ").trim() : "Your selected match";
        const confidenceText = resultCard.innerText.match(/Model confidence score:\s*(\d+(?:\.\d+)?)\s*\/\s*100/i);
        const score = confidenceText ? Number(confidenceText[1]) : null;
        const signature = teamNames + "|" + (score === null ? "unknown" : score) + "|" + resultCard.innerText.slice(0, 500);
        const key = "sfai_last_prediction_alert_v2";
        let previous = "";
        try { previous = localStorage.getItem(key) || ""; } catch (_) {}
        if (signature === previous) return;
        try { localStorage.setItem(key, signature); } catch (_) {}
        if (notifyPrefs.prediction) {
            sendSFAINotification("SFAI prediction updated", teamNames+" · A new match analysis is available.", "sfai-prediction-"+btoa(unescape(encodeURIComponent(signature))).slice(0,60));
        }
        if (notifyPrefs.confidence && score !== null && score >= 70) {
            sendSFAINotification("High-confidence SFAI analysis", teamNames+" · Model confidence "+score+"/100. This is not a guarantee.", "sfai-confidence-"+btoa(unescape(encodeURIComponent(signature))).slice(0,60));
        }
    };
    if (notificationSupported && anyNotifyPreference()) {
        checkSFAIFixtureAlerts();
        checkSFAIPredictionAlert();
        setInterval(checkSFAIFixtureAlerts, 60000);
    }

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



def _team_form_momentum(analysis):
    """Convert completed-match form into a transparent descriptive score."""
    if not analysis:
        return {
            "score": 50, "label": "INSUFFICIENT DATA",
            "played": 0, "form": "", "points_per_game": None,
            "goal_difference_per_match": None
        }

    played = int(analysis.get("played", 0) or 0)
    if played < 1:
        return {
            "score": 50, "label": "INSUFFICIENT DATA",
            "played": 0, "form": "", "points_per_game": None,
            "goal_difference_per_match": None
        }

    ppg = float(analysis.get("points_per_game", 0) or 0)
    gf = float(analysis.get("avg_gf", 0) or 0)
    ga = float(analysis.get("avg_ga", 0) or 0)
    gd = gf - ga

    # A transparent descriptive index, not a probability or a prediction.
    score = 50 + ((ppg - 1.0) * 15) + (gd * 8)
    score = int(round(max(0, min(100, score))))
    label = (
        "STRONG MOMENTUM" if score >= 65 else
        "POSITIVE MOMENTUM" if score >= 55 else
        "NEUTRAL MOMENTUM" if score >= 45 else
        "WEAK MOMENTUM" if score >= 35 else
        "POOR MOMENTUM"
    )
    return {
        "score": score, "label": label, "played": played,
        "form": str(analysis.get("form", ""))[-5:],
        "points_per_game": round(ppg, 2),
        "goal_difference_per_match": round(gd, 2)
    }


NEWS_SOURCE_WEIGHTS = {
    "BBC Sport": 0.95,
    "Sky Sports": 0.90,
    "The Guardian": 0.90,
    "ESPN": 0.85,
    "Sports Mole": 0.70
}


def get_match_intelligence(home_name, away_name, home_analysis=None,
                           away_analysis=None, limit=10):
    """Combine recent team form and relevant news without inventing team news.

    News headlines are treated as reports, not confirmed facts. They do not
    directly change the Poisson probabilities unless a verified structured
    availability source is added in a future version.
    """
    now = time.time()
    team_keys = {
        "home": (home_name, _team_text_key(home_name)),
        "away": (away_name, _team_text_key(away_name))
    }
    matched = []
    seen_articles = set()

    for article in fetch_news():
        title = article.get("title", "")
        description = article.get("description", "")
        searchable = _team_text_key(title + " " + description)
        hits = []
        for side, (team_name, key) in team_keys.items():
            if len(key) >= 5 and key in searchable:
                hits.append(side)
        if not hits:
            continue

        canonical = article.get("link") or title
        if canonical in seen_articles:
            continue
        seen_articles.add(canonical)

        item = dict(article)
        item["categories"] = classify_match_news(article)
        item["matched_teams"] = [
            team_keys[side][0] for side in hits if team_keys[side][0]
        ]
        item["source_weight"] = NEWS_SOURCE_WEIGHTS.get(
            item.get("source"), 0.60
        )
        age_hours = max(0, (now - float(item.get("timestamp", now))) / 3600)
        item["age_hours"] = round(age_hours, 1)
        item["freshness"] = (
            "LAST 24 HOURS" if age_hours <= 24 else
            "LAST 72 HOURS" if age_hours <= 72 else
            "RECENT"
        )
        matched.append(item)

    matched.sort(
        key=lambda item: (
            item.get("timestamp", 0),
            item.get("source_weight", 0)
        ),
        reverse=True
    )

    category_sources = {}
    for item in matched:
        for category in item.get("categories", []):
            category_sources.setdefault(category, set()).add(item.get("source", "Unknown"))

    evidence_categories = []
    for category, publishers in sorted(category_sources.items()):
        evidence_categories.append({
            "name": category,
            "publishers": sorted(publishers),
            "independent_sources": len(publishers),
            "status": (
                "MULTI-SOURCE REPORT" if len(publishers) >= 2
                else "SINGLE-SOURCE REPORT"
            )
        })

    home_momentum = _team_form_momentum(home_analysis)
    away_momentum = _team_form_momentum(away_analysis)
    if home_momentum["played"] and away_momentum["played"]:
        momentum_edge = home_momentum["score"] - away_momentum["score"]
        edge_label = (
            home_name + " form edge" if momentum_edge >= 8 else
            away_name + " form edge" if momentum_edge <= -8 else
            "No clear recent-form edge"
        )
    else:
        momentum_edge = None
        edge_label = "Insufficient recent-form data to compare momentum"

    sources = sorted(set(item.get("source", "Unknown") for item in matched))
    return {
        "available": bool(matched or home_momentum["played"] or away_momentum["played"]),
        "home_form": home_momentum,
        "away_form": away_momentum,
        "momentum_edge": momentum_edge,
        "momentum_summary": edge_label,
        "news_count": len(matched),
        "news_sources": sources,
        "categories": evidence_categories,
        "items": matched[:limit],
        "evidence_quality": (
            "BROADER COVERAGE" if len(sources) >= 3 else
            "LIMITED COVERAGE" if sources else
            "NO MATCH-SPECIFIC NEWS FOUND"
        ),
        "decision_note": (
            "SFAI uses completed-match statistics for its numerical model. "
            "News reports are displayed as evidence for review; unverified "
            "headlines do not automatically change xG or probabilities."
        ),
        "disclaimer": (
            "A news headline is not proof that a player is unavailable. "
            "Confirm injuries, suspensions and starting lineups with official "
            "club or competition announcements before kickoff."
        )
    }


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

    cache_key = (str(endpoint), tuple(sorted((str(k), str(v)) for k, v in (params or {}).items())))
    cached = FOOTBALL_API_CACHE.get(cache_key)
    if cached and time.time() - cached.get("time", 0) < FOOTBALL_API_CACHE_SECONDS:
        return cached.get("data"), None

    for attempt in range(retries):

        try:

            response = session.get(
                FOOTBALL_DATA_URL + endpoint,
                headers={"X-Auth-Token": FD_TOKEN},
                params=params,
                timeout=(10, 22)
            )

            if response.status_code == 200:
                payload = response.json()
                FOOTBALL_API_CACHE[cache_key] = {"time": time.time(), "data": payload}
                return payload, None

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
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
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

    # The primary league feed is sufficient when it contains team results.
    # Do not call extra providers on every successful lookup: that created
    # avoidable network latency for every team analysed by the Global Board.
    if primary:
        return primary

    extras = []
    # Bypass ESPN adapter and try the public OpenFootball JSON directly if ESPN has no history.
    if league in ESPN_ADAPTED_LEAGUES:
        raw_url = OPENFOOTBALL_BASE + "/" + str(season) + "/" + str(league) + ".json"
        try:
            response = session.get(raw_url, timeout=(5, 10))
            response.raise_for_status()
            payload = response.json()
            raw_matches = payload.get("matches", []) if isinstance(payload, dict) else []
            direct = _normalized_history_from_matches(raw_matches, team_name, "OpenFootball")
            if direct:
                return direct
        except (requests.RequestException, ValueError, TypeError) as exc:
            print("OpenFootball secondary source unavailable:", league, str(exc)[:160])

    if competition:
        try:
            extras.append(_normalized_history_from_matches(
                get_openligadb_matches(competition, season), team_name, "OpenLigaDB"
            ))
        except Exception as exc:
            print("OpenLigaDB team fallback unavailable:", str(exc)[:120])

    # FotMob is a last-resort keyless source, not a routine extra request.
    try:
        extras.append(_normalized_history_from_matches(
            get_fotmob_team_history(team_name), team_name, "FotMob"
        ))
    except Exception as exc:
        print("FotMob team fallback unavailable:", str(exc)[:120])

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


@lru_cache(maxsize=512)
def get_unified_team_stats(team_name, competition):
    """Return one season's verified team sample, preferring the current season.

    If the current season has no usable results yet, check the previous season.
    Do not blend seasons: that would hide a real change in team performance.
    """
    league = OPENFOOTBALL_COMPETITIONS.get(competition)
    if not league:
        return None

    # Current season first; previous season is a fallback for leagues whose
    # public feed has not published current-season results for this team.
    for season in ("2026-27", "2025-26"):
        try:
            stats = openfootball_team_stats(team_name, league, season)
        except Exception as exc:
            print("Unified team stats unavailable:", competition, season, str(exc)[:120])
            continue
        if stats and int(stats.get("played", 0) or 0) > 0:
            result = dict(stats)
            result["season"] = season
            result["data_fallback"] = season != "2026-27"
            return result
    return None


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


def _sfai_learning_brain():
    """Summarize historical model performance without overfitting small samples."""
    try:
        evaluated = [x for x in load_history() if x.get("model_version") == "sfai-five-brain-v2"
                     and x.get("evaluated")
                     and x.get("actual_home") is not None
                     and x.get("actual_away") is not None]
    except Exception:
        evaluated = []

    scored = 0
    brier = []
    for item in evaluated:
        try:
            ah, aa = int(item["actual_home"]), int(item["actual_away"])
            probs = [float(item.get("home_probability", 0)),
                     float(item.get("draw_probability", 0)),
                     float(item.get("away_probability", 0))]
            if not all(0 <= v <= 1 for v in probs) or abs(sum(probs) - 1) > 0.08:
                continue
            predicted = max(range(3), key=lambda i: probs[i])
            actual = 0 if ah > aa else 1 if ah == aa else 2
            scored += int(predicted == actual)
            target = [1.0 if actual == i else 0.0 for i in range(3)]
            brier.append(sum((probs[i] - target[i]) ** 2 for i in range(3)) / 3)
        except (TypeError, ValueError, KeyError):
            continue

    n = len(brier)
    return {
        "evaluated": n,
        "accuracy": round(scored / n * 100, 1) if n else None,
        "brier_score": round(sum(brier) / n, 4) if n else None,
        "learning_status": "CALIBRATION REVIEW READY" if n >= 30 else "COLLECTING VERIFIED RESULTS",
        "note": ("Historical results are monitored. Automatic probability recalibration is withheld until a larger, representative sample is available."
                 if n < 30 else "Performance can now be reviewed by sample and confidence band; this metric does not guarantee future accuracy.")
    }


def _sfai_decision_brain(prediction):
    """Rank supported markets by normalized confidence above a market-specific threshold.

    This avoids selecting Over 1.5 merely because it often has the largest raw
    probability. A market is selectable only when it clears its own threshold.
    """
    dc = prediction.get("double_chance") or {}
    raw_candidates = [
        ("Over 1.5 Goals", prediction.get("over15", 0), 0.80, "goals"),
        ("Under 3.5 Goals", 1 - prediction.get("over35", 0), 0.74, "goals"),
        ("Both Teams To Score — Yes", prediction.get("btts", 0), 0.70, "btts"),
        ("Both Teams To Score — No", 1 - prediction.get("btts", 0), 0.70, "btts"),
        ("Home Win", prediction.get("home", 0), 0.62, "result"),
        ("Draw", prediction.get("draw", 0), 0.58, "result"),
        ("Away Win", prediction.get("away", 0), 0.62, "result"),
        ("Double Chance 1X", dc.get("1X", 0), 0.80, "double_chance"),
        ("Double Chance X2", dc.get("X2", 0), 0.80, "double_chance"),
    ]

    candidates = []
    for market, raw_probability, threshold, family in raw_candidates:
        try:
            probability = float(raw_probability)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(probability):
            continue
        probability = max(0.0, min(1.0, probability))
        # Normalized headroom lets unlike markets compete fairly; raw probability
        # alone systematically favors common high-probability markets like O1.5.
        edge_score = ((probability - threshold) / (1.0 - threshold)) if probability >= threshold else -1.0
        candidates.append({
            "market": market,
            "probability": probability,
            "threshold": threshold,
            "family": family,
            "edge_score": edge_score,
        })

    eligible = [item for item in candidates if item["edge_score"] >= 0]
    eligible.sort(key=lambda item: (item["edge_score"], item["probability"]), reverse=True)
    candidates.sort(key=lambda item: (item["edge_score"], item["probability"]), reverse=True)

    best = eligible[0] if eligible else (candidates[0] if candidates else {
        "market": "No signal", "probability": 0.0, "threshold": 1.0, "edge_score": -1.0
    })
    confidence = (prediction.get("confidence") or {}).get("label", "LOW")
    if eligible and confidence in ("HIGH", "MEDIUM"):
        status, selection = "MODEL LEAN", best["market"]
    else:
        status, selection = "NO CLEAR EDGE", "No market passes SFAI's conservative evidence threshold"

    return {
        "status": status,
        "selection": selection,
        "probability": round(best["probability"] * 100, 1),
        "threshold": round(best["threshold"] * 100, 1),
        "edge_score": round(max(0.0, best["edge_score"]), 3),
        "top_signals": [{
            "market": item["market"],
            "probability": round(item["probability"] * 100, 1),
            "threshold": round(item["threshold"] * 100, 1),
            "qualified": item["edge_score"] >= 0,
        } for item in candidates[:4]],
        "rule": "Markets are ranked by normalized probability headroom above market-specific thresholds, not raw probability alone. Over 1.5 is not a default pick; if no market qualifies, SFAI abstains. These are model probabilities, not guaranteed outcomes or bookmaker value estimates."
    }


def sfai_value_risk_engine(prediction, bookmaker_odds=None):
    """Estimate model risk and optional odds value without inventing market prices.

    bookmaker_odds is an optional mapping: {market_label: decimal_odds}.
    Value is reported only when a valid user/provider odds quote is supplied.
    """
    candidates = [
        ("Home Win", prediction.get("home", 0)),
        ("Draw", prediction.get("draw", 0)),
        ("Away Win", prediction.get("away", 0)),
        ("Over 1.5 Goals", prediction.get("over15", 0)),
        ("Under 1.5 Goals", prediction.get("under15", 0)),
        ("Over 2.5 Goals", prediction.get("over25", 0)),
        ("Under 2.5 Goals", prediction.get("under25", 0)),
        ("Over 3.5 Goals", prediction.get("over35", 0)),
        ("Under 3.5 Goals", prediction.get("under35", 0)),
        ("BTTS Yes", prediction.get("btts", 0)),
        ("BTTS No", prediction.get("btts_no", 0)),
    ]
    dc = prediction.get("double_chance") or {}
    candidates.extend((name, dc.get(name, 0)) for name in ("1X", "12", "X2"))

    confidence = prediction.get("confidence") or {}
    quality = prediction.get("data_quality") or {}
    samples = [int(prediction.get("home_played", 0) or 0),
               int(prediction.get("away_played", 0) or 0)]
    min_sample = min(samples) if samples else 0
    source_count = len(set(prediction.get("data_sources") or []))
    venue_used = bool((prediction.get("venue_analysis") or {}).get("home", {}).get("used_in_model")
                      or (prediction.get("venue_analysis") or {}).get("away", {}).get("used_in_model"))

    # Risk is an evidence-quality classification, not a claim about certainty.
    risk_points = 55
    risk_points -= min(25, min_sample * 1.25)
    risk_points -= min(12, source_count * 4)
    if venue_used:
        risk_points -= 5
    if str(confidence.get("label", "LOW")).upper() == "HIGH":
        risk_points -= 8
    elif str(confidence.get("label", "LOW")).upper() == "LOW":
        risk_points += 12
    if min_sample < 3:
        risk_points += 15
    risk_score = int(max(0, min(100, round(risk_points))))
    risk_label = "HIGH" if risk_score >= 65 else "MEDIUM" if risk_score >= 35 else "LOW"

    odds_map = bookmaker_odds if isinstance(bookmaker_odds, dict) else {}
    market_rows = []
    for market, raw_probability in candidates:
        try:
            probability = float(raw_probability)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(probability) or probability <= 0 or probability >= 1:
            continue
        fair_odds = 1.0 / probability
        row = {"market": market, "model_probability": round(probability * 100, 2),
               "fair_decimal_odds": round(fair_odds, 3), "quoted_decimal_odds": None,
               "expected_value_percent": None, "value_status": "ODDS NOT PROVIDED"}
        quote = odds_map.get(market)
        try:
            quote = float(quote)
            if math.isfinite(quote) and quote > 1.0:
                ev = (probability * quote - 1.0) * 100.0
                row.update({"quoted_decimal_odds": round(quote, 3),
                            "expected_value_percent": round(ev, 2),
                            "value_status": "POSITIVE MODEL VALUE" if ev > 0 else "NO POSITIVE MODEL VALUE"})
        except (TypeError, ValueError):
            pass
        market_rows.append(row)

    market_rows.sort(key=lambda x: (x["expected_value_percent"] is not None,
                                    x["expected_value_percent"] if x["expected_value_percent"] is not None else -999,
                                    x["model_probability"]), reverse=True)
    return {
        "status": "ACTIVE",
        "risk": {"label": risk_label, "score": risk_score,
                 "basis": "Evidence-quality score using sample size, source diversity, venue evidence and SFAI confidence; not a guaranteed outcome-risk measure."},
        "value_method": "Expected value = (model probability × quoted decimal odds − 1) × 100. Fair odds = 1 ÷ model probability.",
        "odds_source": "No bookmaker odds are fetched or assumed. Supply a current quote before interpreting value.",
        "markets": market_rows,
        "best_value": next((x for x in market_rows if x["expected_value_percent"] is not None), None),
        "decision": "NO VALUE DECISION — bookmaker odds not supplied" if not odds_map else "VALUE ESTIMATES AVAILABLE FOR VALID QUOTES",
        "limitations": ["Model probabilities are estimates and may be miscalibrated.",
                        "Odds may move; include bookmaker margin and quote timestamp when comparing.",
                        "This tool does not guarantee profit or recommend staking amounts."]
    }


def build_sfai_brain(prediction, competition, home_name, away_name):
    """Global, Smart, Learning and Decision layers; missing evidence stays explicit."""
    home_form = prediction.get("home_analysis") or {}
    away_form = prediction.get("away_analysis") or {}
    source_names = sorted(set(prediction.get("data_sources") or []))
    samples = [int(prediction.get("home_played", 0) or 0),
               int(prediction.get("away_played", 0) or 0)]
    min_sample = min(samples) if samples else 0
    league_feed = OPENFOOTBALL_COMPETITIONS.get(competition)
    coverage = "STRONGER" if min_sample >= 8 and len(source_names) >= 2 else (
        "PARTIAL" if min_sample >= 5 or source_names else "LIMITED")

    home_attack = float(home_form.get("avg_gf", prediction.get("home_xg", 0)) or 0)
    away_defence = float(away_form.get("avg_ga", 0) or 0)
    away_attack = float(away_form.get("avg_gf", prediction.get("away_xg", 0)) or 0)
    home_defence = float(home_form.get("avg_ga", 0) or 0)
    tactical_proxy = {
        "available": bool(home_form and away_form),
        "summary": (f"Recent scoring/defending profile: {home_name} attack {home_attack:.2f} goals per match vs {away_name} concession {away_defence:.2f}; "
                    f"{away_name} attack {away_attack:.2f} vs {home_name} concession {home_defence:.2f}."
                    if home_form and away_form else "Not enough recent team data for a statistical matchup comparison."),
        "type": "Statistical matchup proxy; not a verified tactical formation report."
    }

    return {
        "fast": {"status": "ACTIVE", "cache_seconds": FOOTBALL_API_CACHE_SECONDS,
                 "note": "Successful API reads and provider feeds use short-lived caches to reduce repeat calls."},
        "smart": {"status": "ACTIVE", "sources": source_names,
                  "note": "Combines completed-match scoring, conceding, recent form, verified home/away splits when sample size allows, and the Poisson score grid."},
        "global": {"status": coverage, "competition": COMPETITIONS.get(competition, competition),
                   "league_feed": league_feed or "Provider-specific feed",
                   "home_sample": samples[0], "away_sample": samples[1],
                   "source_count": len(source_names),
                   "note": "Coverage is measured from data actually returned for this match; league listing does not guarantee a complete history."},
        "learning": _sfai_learning_brain(),
        "decision": _sfai_decision_brain(prediction),
        "context": {
            "tactical_proxy": tactical_proxy,
            "weather": {"status": "NOT VERIFIED", "note": "No reliable match-location forecast is connected to this prediction."},
            "referee": {"status": "NOT VERIFIED", "note": "No confirmed referee assignment and referee statistics are available."},
            "lineups": {"status": "NOT CONFIRMED", "note": "Starting lineups and player availability are not inferred from headlines."}
        }
    }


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
        home_fd, home_error = form_stats(
            home_id, team_name=home_name, competition=competition
        )

    if is_local_team_id(away_id):
        away_fd, away_error = None, "No verified match history found from ESPN, OpenFootball, OpenLigaDB or FotMob."
    else:
        away_fd, away_error = form_stats(
            away_id, team_name=away_name, competition=competition
        )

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

    # Venue-specific evidence: the home club's recent home matches and the
    # away club's recent away matches. Missing/short samples are never invented.
    home_venue, home_venue_error = form_stats(
        home_id, limit=10, venue="home", team_name=home_name, competition=competition
    )
    away_venue, away_venue_error = form_stats(
        away_id, limit=10, venue="away", team_name=away_name, competition=competition
    )
    home_venue_used = bool(home_venue and int(home_venue.get("played", 0) or 0) >= 3)
    away_venue_used = bool(away_venue and int(away_venue.get("played", 0) or 0) >= 3)

    data_sources = []

    if (home_fd and not is_local_team_id(home_id)) or (away_fd and not is_local_team_id(away_id)):
        data_sources.append("Football-Data")

    if home_of or away_of:
        data_sources.append("League-specific results feed")

    for analysis in (home_analysis, away_analysis):
        if analysis:
            for source_name in analysis.get("sources", []):
                if source_name not in data_sources:
                    data_sources.append(source_name)

    # Smart Brain: blend season/provider baseline with the recent completed-match
    # sample. Recent data receives 35% weight only when at least three matches exist.
    if home_analysis and int(home_analysis.get("played", 0) or 0) >= 3:
        home_gf = 0.65 * home_gf + 0.35 * float(home_analysis.get("avg_gf", home_gf) or home_gf)
        home_ga = 0.65 * home_ga + 0.35 * float(home_analysis.get("avg_ga", home_ga) or home_ga)
    if away_analysis and int(away_analysis.get("played", 0) or 0) >= 3:
        away_gf = 0.65 * away_gf + 0.35 * float(away_analysis.get("avg_gf", away_gf) or away_gf)
        away_ga = 0.65 * away_ga + 0.35 * float(away_analysis.get("avg_ga", away_ga) or away_ga)

    # Venue splits receive a restrained 25% blend only with >=3 verified games.
    # Overall form remains the fallback so small-league sparse samples stay usable.
    if home_venue_used:
        home_gf = 0.75 * home_gf + 0.25 * float(home_venue.get("avg_gf", home_gf) or home_gf)
        home_ga = 0.75 * home_ga + 0.25 * float(home_venue.get("avg_ga", home_ga) or home_ga)
    if away_venue_used:
        away_gf = 0.75 * away_gf + 0.25 * float(away_venue.get("avg_gf", away_gf) or away_gf)
        away_ga = 0.75 * away_ga + 0.25 * float(away_venue.get("avg_ga", away_ga) or away_ga)
    if home_venue_used or away_venue_used:
        data_sources.append("Verified home/away form split")

    home_xg = max(0.15, ((home_gf + away_ga) / 2) * 1.12)
    away_xg = max(0.15, (away_gf + home_ga) / 2)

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
        "venue_analysis": {
            "home": {"played": int((home_venue or {}).get("played", 0) or 0),
                     "avg_gf": round(float((home_venue or {}).get("avg_gf", 0) or 0), 3),
                     "avg_ga": round(float((home_venue or {}).get("avg_ga", 0) or 0), 3),
                     "used_in_model": home_venue_used},
            "away": {"played": int((away_venue or {}).get("played", 0) or 0),
                     "avg_gf": round(float((away_venue or {}).get("avg_gf", 0) or 0), 3),
                     "avg_ga": round(float((away_venue or {}).get("avg_ga", 0) or 0), 3),
                     "used_in_model": away_venue_used},
            "minimum_sample": 3,
            "weight": 0.25,
            "note": "Venue splits are blended only when at least three completed matches are available; otherwise overall form is retained."
        },
        "data_quality": {
            "source_count": len(set(data_sources)),
            "home_overall_matches": int((home_fd or home_of or {}).get("played", 0) or 0),
            "away_overall_matches": int((away_fd or away_of or {}).get("played", 0) or 0),
            "home_venue_matches": int((home_venue or {}).get("played", 0) or 0),
            "away_venue_matches": int((away_venue or {}).get("played", 0) or 0),
            "venue_split_applied": bool(home_venue_used or away_venue_used),
            "limitations": ["Injuries, suspensions and confirmed lineups are not assumed unless independently verified.",
                           "Corners, cards and shots remain provisional when event-level provider data is absent."]
        },
        "sports_mole_context": get_sports_mole_match_context(home_name, away_name) if home_name and away_name else {"available": False, "items": [], "status": "Team names unavailable.", "disclaimer": ""},
        "intelligence": get_match_intelligence(home_name, away_name, home_analysis, away_analysis) if home_name and away_name else {"available": False, "items": [], "categories": [], "news_count": 0, "decision_note": "Team names unavailable.", "disclaimer": ""}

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

    # --------------------------------------------------------
    # UPDATE 35: MARKET INTELLIGENCE & PICK DIVERSIFICATION
    # All probabilities below come from the same normalized score grid.
    # No bookmaker odds or unverified event statistics are fabricated.
    # --------------------------------------------------------
    result["under15"] = sum(p for h, a, p in grid if h + a <= 1)
    result["under25"] = sum(p for h, a, p in grid if h + a <= 2)
    result["under35"] = sum(p for h, a, p in grid if h + a <= 3)
    result["btts_no"] = 1.0 - p_btts
    result["team_goals"] = {
        "home_over05": sum(p for h, a, p in grid if h >= 1),
        "home_over15": sum(p for h, a, p in grid if h >= 2),
        "away_over05": sum(p for h, a, p in grid if a >= 1),
        "away_over15": sum(p for h, a, p in grid if a >= 2)
    }

    # Candidate market list: rank by probability, but apply a minimum
    # probability threshold and cap repeated market families to avoid
    # returning only near-duplicate goal selections.
    market_candidates = [
        ("1X", result["double_chance"]["1X"], "Double Chance"),
        ("12", result["double_chance"]["12"], "Double Chance"),
        ("X2", result["double_chance"]["X2"], "Double Chance"),
        ("Over 1.5 Goals", result["over15"], "Goals"),
        ("Under 1.5 Goals", result["under15"], "Goals"),
        ("Over 2.5 Goals", result["over25"], "Goals"),
        ("Under 2.5 Goals", result["under25"], "Goals"),
        ("Over 3.5 Goals", result["over35"], "Goals"),
        ("Under 3.5 Goals", result["under35"], "Goals"),
        ("BTTS Yes", p_btts, "BTTS"),
        ("BTTS No", result["btts_no"], "BTTS"),
        ("Home Win", p_home, "1X2"),
        ("Draw", p_draw, "1X2"),
        ("Away Win", p_away, "1X2"),
        ("Home Team Over 0.5", result["team_goals"]["home_over05"], "Team Goals"),
        ("Away Team Over 0.5", result["team_goals"]["away_over05"], "Team Goals")
    ]
    market_candidates.sort(key=lambda row: row[1], reverse=True)
    selected_markets = []
    used_families = set()
    for market_name, probability, family in market_candidates:
        if probability < 0.60 or family in used_families:
            continue
        selected_markets.append({
            "market": market_name,
            "probability": round(probability * 100, 1),
            "family": family,
            "confidence": "HIGH" if probability >= 0.75 else "MEDIUM",
            "basis": "Poisson score-grid probability; not a guarantee or bookmaker value assessment."
        })
        used_families.add(family)
        if len(selected_markets) >= 4:
            break

    result["market_intelligence"] = {
        "status": "MODELLED",
        "recommendations": selected_markets,
        "minimum_probability": 60.0,
        "method": "Ranked across result, double-chance, goals, BTTS and team-goal markets; at most one selection per market family.",
        "warning": "If no market reaches 60%, no recommended pick is issued. Probabilities are model estimates, not guarantees."
    }

    result["confidence"] = calculate_prediction_confidence(result)
    result["value_risk"] = sfai_value_risk_engine(result)
    result["sfai_brain"] = build_sfai_brain(
        result, competition, home_name or "Home", away_name or "Away"
    )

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
        "model_version": "sfai-five-brain-v2",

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

        "pending": [],
        "arena_profile": None,
        "arena_fixtures": [],
        "arena_leaderboard": [],
        "arena_weekly_leaderboard": [],
        "arena_ai_comparison": {"ai": {}, "users": {}, "leader": "COLLECTING RESULTS"},
        "arena_intelligence": {"evaluated": 0, "accuracy": 0, "exact_accuracy": 0, "mean_goal_error": None, "brier_score": None, "recent_accuracy": 0, "recent_count": 0, "confidence": [], "status": "COLLECTING VERIFIED RESULTS"},
        "arena_predictions": [],
        "arena_message": "",
        "arena_error": "",
        "arena_csrf": "",
        "arena_player_id": ""

    }

    base.update(kwargs)

    return render_template_string(PAGE, **base)


# ============================================================
# MAIN MATCH PREDICTION
# ============================================================

@app.route("/", methods=["GET"])
@app.route("/prediction", methods=["GET", "POST"])
def index():

    if request.method == "GET" and request.path == "/":
        return render("home")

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


@app.route("/profile")
def sfai_profile():
    return render("profile")


@app.route("/notifications")
def sfai_notifications():
    return render("notifications")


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



def _validate_standings_rows(source_rows):
    """Normalize standings arithmetic and discard incomplete provider rows."""
    cleaned = []
    for row in source_rows or []:
        if not isinstance(row, (list, tuple)) or len(row) < 10:
            continue
        try:
            pos = int(row[0])
            name = str(row[1] or "").strip()
            played, wins, draws, losses = (int(row[i] or 0) for i in (2, 3, 4, 5))
            gf, ga = int(row[6] or 0), int(row[7] or 0)
        except (TypeError, ValueError):
            continue
        if not name or played <= 0 or min(wins, draws, losses, gf, ga) < 0:
            continue
        # A row with inconsistent played-match arithmetic is not trustworthy.
        if played != wins + draws + losses:
            continue
        gd = gf - ga
        points = wins * 3 + draws
        logo = str(row[10] or "") if len(row) > 10 else ""
        cleaned.append([pos, name, played, wins, draws, losses, gf, ga, gd, points, logo])
    # Provider's official position is authoritative; stable sorting retains
    # source order for any equal or missing positions.
    cleaned.sort(key=lambda r: r[0])
    return cleaned

@app.route("/table", methods=["GET", "POST"])
def table():
    """Show provider-confirmed league standings; never invent a partial table."""
    rows = []
    err = None
    comp = request.form.get("competition", "PL").upper()

    # Knockout cups do not have a conventional league table.
    knockout_cups = {"FAC", "EFL_CUP", "CDR", "COPPA", "CDF"}
    if request.method == "POST":
        if comp not in COMPETITIONS:
            err = "Please select a valid competition."
        elif comp in knockout_cups:
            err = "This is a knockout cup, so it does not have a regular league table. Use Finished Matches to follow results."
        else:
            # Prefer the provider's official overall standings. This avoids
            # building a misleading table from an incomplete set of fixtures.
            espn_league = ESPN_STANDINGS_LEAGUES.get(comp)
            if espn_league:
                rows = get_espn_standings_rows(espn_league)
                if rows:
                    rows = _validate_standings_rows(rows)
                    if rows:
                        record_search("League Table", COMPETITIONS.get(comp, comp))

            # Football-Data.org is a second official standings source.
            if not rows and comp in FOOTBALL_DATA_COMPETITIONS:
                data, api_error = api_get("/competitions/" + comp + "/standings")
                if data:
                    standings = data.get("standings", []) or []
                    total = next((item for item in standings if item.get("type") == "TOTAL"), None)
                    if total:
                        for item in total.get("table", []) or []:
                            team = item.get("team") or {}
                            played = int(item.get("playedGames") or 0)
                            wins = int(item.get("won") or 0)
                            draws = int(item.get("draw") or 0)
                            losses = int(item.get("lost") or 0)
                            gf = int(item.get("goalsFor") or 0)
                            ga = int(item.get("goalsAgainst") or 0)
                            # Keep official rank, but calculate the displayed
                            # arithmetic from the source's W/D/L and goal totals.
                            rows.append([
                                item.get("position"), team.get("name"), played,
                                wins, draws, losses, gf, ga, gf - ga,
                                wins * 3 + draws, team.get("crest") or ""
                            ])
                        rows = _validate_standings_rows(rows)
                        if rows:
                            record_search("League Table", COMPETITIONS.get(comp, comp))
                    if not rows:
                        err = api_error or "The official standings provider returned no complete table."
                elif not err:
                    err = api_error or "Official standings are temporarily unavailable."

            if not rows and not err:
                err = "Official league standings are temporarily unavailable. To avoid showing incorrect points or rankings, no partial table is displayed."

    return render(
        "table",
        selected=comp,
        title="🏆 League Table",
        headers=["Pos", "Team", "P", "W", "D", "L", "GF", "GA", "GD", "Pts"],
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
FIXTURES_CACHE_SECONDS = 600  # 10-minute cache reduces repeated global feed calls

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
        for match in matches:
            match["competition_code"] = code
        # ESPN sometimes returns an empty range response even when individual
        # match-day scoreboards contain fixtures. Retry each day when empty.
        if matches:
            return matches, None
        range_error = "Empty range response"
    except (requests.RequestException, ValueError) as exc:
        range_error = str(exc)[:140]

    # ESPN occasionally returns an empty multi-day range. The old fallback
    # fetched each of the 14 days one after another, multiplying page latency.
    # Fetch fallback days concurrently while keeping a small per-league limit.
    days = []
    day = start_date
    while day <= end_date:
        days.append(day)
        day += timedelta(days=1)

    def fetch_day(day_value):
        try:
            r = requests.get(
                base_url,
                params={"dates": day_value.strftime("%Y%m%d"), "limit": 100},
                timeout=(2, 5)
            )
            if r.status_code != 200:
                return []
            found = _parse_espn_fixture_events(r.json(), day_value, day_value, league_name)
            for match in found:
                match["competition_code"] = code
            return found
        except (requests.RequestException, ValueError) as day_exc:
            print("Fixture daily feed error:", league_slug, day_value, str(day_exc)[:90])
            return []

    daily = []
    with ThreadPoolExecutor(max_workers=5) as day_pool:
        for day_matches in day_pool.map(fetch_day, days):
            daily.extend(day_matches)
    return daily, range_error if not daily else None


def get_upcoming_fixtures(force=False):
    now_ts = time.time()
    if (not force and FIXTURES_CACHE["time"]
            and now_ts - FIXTURES_CACHE["time"] < FIXTURES_CACHE_SECONDS):
        return FIXTURES_CACHE["matches"], FIXTURES_CACHE["sources"]

    # Update 45: widen the global fixture window to the next 14 calendar days.
    # Keep the existing cache and provider fan-out to protect mobile hosting.
    start_date = datetime.utcnow().date()
    end_date = start_date + timedelta(days=13)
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
                        "competition_code": code,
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
# SFAI PREDICTION ARENA
# ============================================================

ARENA_RESULT_CHECKS = {}
ARENA_RESULT_CHECK_SECONDS = 600
ARENA_MAX_AUTO_CHECKS_PER_REQUEST = 6


def arena_player_id():
    """Signed Flask-session identity; one player profile per browser session."""
    player_id = login_session.get("sfai_arena_player_id")
    if not player_id:
        player_id = uuid.uuid4().hex
        login_session["sfai_arena_player_id"] = player_id
    login_session.permanent = True
    return player_id


def arena_csrf_token():
    token = login_session.get("sfai_arena_csrf")
    if not token:
        token = secrets.token_urlsafe(24)
        login_session["sfai_arena_csrf"] = token
    return token


def arena_csrf_valid():
    supplied = str(request.form.get("csrf_token", ""))
    expected = str(login_session.get("sfai_arena_csrf", ""))
    return bool(supplied and expected and hmac.compare_digest(supplied, expected))


def arena_parse_kickoff(value):
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def arena_fixture_key(match):
    code = str(match.get("competition_code") or match.get("league") or "UNKNOWN").upper()
    kickoff = str(match.get("date") or "")[:16]
    home = normalize_team_name(match.get("home", ""))
    away = normalize_team_name(match.get("away", ""))
    return "|".join((code, kickoff, home, away))


def arena_available_fixtures(force=False):
    matches, sources = get_upcoming_fixtures(force=force)
    now = datetime.now(timezone.utc)
    output, seen = [], set()
    for raw in matches:
        match = dict(raw)
        kickoff = arena_parse_kickoff(match.get("date"))
        if not kickoff or kickoff <= now:
            continue
        if str(match.get("state", "pre")).lower() not in ("pre", "scheduled", "not started", ""):
            continue
        key = arena_fixture_key(match)
        if not key or key in seen:
            continue
        seen.add(key)
        match["fixture_key"] = key
        match["competition_code"] = str(match.get("competition_code") or "")
        match["my_home"] = None
        match["my_away"] = None
        output.append(match)
    output.sort(key=lambda item: item.get("date", ""))
    return output, sources


def arena_ensure_ai_prediction(match, competition_code):
    """Create one independent SFAI forecast per Arena fixture, if data allows."""
    fixture_key = arena_fixture_key(match)
    connection = analytics_db()
    try:
        existing = connection.execute(
            "SELECT fixture_key FROM arena_ai_predictions WHERE fixture_key=?",
            (fixture_key,)
        ).fetchone()
        if existing:
            return True
    finally:
        connection.close()

    teams, team_error = teams_for(competition_code)
    if not teams:
        print("Arena AI team directory unavailable:", competition_code, team_error)
        return False

    home_key = normalize_team_name(match.get("home", ""))
    away_key = normalize_team_name(match.get("away", ""))
    home_team = next((team for team in teams if normalize_team_name(team.get("name", "")) == home_key), None)
    away_team = next((team for team in teams if normalize_team_name(team.get("name", "")) == away_key), None)
    if not home_team or not away_team:
        print("Arena AI exact team match unavailable:", match.get("home"), match.get("away"))
        return False

    ai_prediction, error = predict(
        home_team.get("id"), away_team.get("id"), competition_code,
        match.get("home"), match.get("away")
    )
    if not ai_prediction:
        print("Arena AI forecast unavailable:", competition_code, error)
        return False

    top_score = ai_prediction.get("scores", [])
    if not top_score:
        return False
    now = datetime.now(timezone.utc).isoformat()
    connection = analytics_db()
    try:
        connection.execute("""
            INSERT OR IGNORE INTO arena_ai_predictions(
                fixture_key, competition_code, home_team, away_team,
                predicted_home, predicted_away, home_probability, draw_probability,
                away_probability, confidence, model_version, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            fixture_key, competition_code, match.get("home", ""), match.get("away", ""),
            int(top_score[0][0]), int(top_score[0][1]),
            float(ai_prediction.get("home", 0)), float(ai_prediction.get("draw", 0)),
            float(ai_prediction.get("away", 0)),
            str((ai_prediction.get("confidence") or {}).get("label", "LOW")),
            "SFAI-Update26-Arena-v1", now, now
        ))
        connection.commit()
        return True
    finally:
        connection.close()


def arena_get_profile(player_id):
    connection = analytics_db()
    try:
        row = connection.execute(
            "SELECT player_id, display_name FROM arena_profiles WHERE player_id=?",
            (player_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def arena_get_leaderboard(limit=25, since=None):
    """Rank players using verified results only; period filters use match kickoff."""
    connection = analytics_db()
    try:
        where_parts = ["p.evaluated=1"]
        params = []
        if since:
            where_parts.append("p.kickoff_utc>=?")
            params.append(since)
        params.append(int(limit))
        where_sql = "WHERE " + " AND ".join(where_parts)
        rows = connection.execute("""
            SELECT p.player_id,
                   (SELECT q.display_name FROM arena_predictions q
                    WHERE q.player_id=p.player_id
                    ORDER BY q.updated_at DESC LIMIT 1) AS display_name,
                   COALESCE(SUM(p.points),0) AS points,
                   COUNT(*) AS predictions,
                   COUNT(*) AS evaluated,
                   COALESCE(SUM(p.result_correct),0) AS correct,
                   COALESCE(SUM(p.exact_correct),0) AS exact
            FROM arena_predictions p
            {where_sql}
            GROUP BY p.player_id
            ORDER BY points DESC, exact DESC, correct DESC,
                     evaluated DESC, display_name COLLATE NOCASE ASC
            LIMIT ?
        """.format(where_sql=where_sql), tuple(params)).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()



def arena_get_player_dashboard(player_id, weekly_rank=None):
    """Personal stats and streaks calculated only from provider-verified results."""
    connection = analytics_db()
    try:
        rows = connection.execute("""
            SELECT result_correct, exact_correct, points, kickoff_utc, updated_at
            FROM arena_predictions
            WHERE player_id=? AND evaluated=1
            ORDER BY kickoff_utc ASC, id ASC
        """, (player_id,)).fetchall()
        total_predictions = connection.execute(
            "SELECT COUNT(*) FROM arena_predictions WHERE player_id=?", (player_id,)
        ).fetchone()[0]
    finally:
        connection.close()

    evaluated = len(rows)
    correct = sum(int(row["result_correct"] or 0) for row in rows)
    exact = sum(int(row["exact_correct"] or 0) for row in rows)
    points = sum(int(row["points"] or 0) for row in rows)
    best_streak = current_streak = run = 0
    for row in rows:
        if int(row["result_correct"] or 0):
            run += 1
            best_streak = max(best_streak, run)
        else:
            run = 0
    for row in reversed(rows):
        if int(row["result_correct"] or 0):
            current_streak += 1
        else:
            break

    now_utc = datetime.now(timezone.utc)
    week_start = (now_utc - timedelta(days=now_utc.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0).isoformat()
    month_start = now_utc.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
    weekly_rows = [row for row in rows if (row["kickoff_utc"] or "") >= week_start]
    monthly_rows = [row for row in rows if (row["kickoff_utc"] or "") >= month_start]

    def period_stats(period_rows):
        count = len(period_rows)
        wins = sum(int(item["result_correct"] or 0) for item in period_rows)
        return {
            "evaluated": count,
            "correct": wins,
            "points": sum(int(item["points"] or 0) for item in period_rows),
            "accuracy": round(wins / count * 100, 1) if count else 0
        }

    weekly = period_stats(weekly_rows)
    monthly = period_stats(monthly_rows)

    achievements = [
        {"name": "First Prediction", "detail": "Submit your first Arena pick.", "earned": total_predictions >= 1},
        {"name": "First Win", "detail": "Get your first correct 1X2 result.", "earned": correct >= 1},
        {"name": "Hat-trick", "detail": "Record 3 correct results.", "earned": correct >= 3},
        {"name": "Hot Streak", "detail": "Get 3 correct results in a row.", "earned": best_streak >= 3},
        {"name": "Unstoppable", "detail": "Get 5 correct results in a row.", "earned": best_streak >= 5},
        {"name": "Exact Master", "detail": "Predict one exact score.", "earned": exact >= 1},
        {"name": "Perfect Ten", "detail": "Have 10 predictions scored.", "earned": evaluated >= 10},
        {"name": "Century Club", "detail": "Earn 100 verified Arena points.", "earned": points >= 100},
        {"name": "Accuracy Master", "detail": "Reach at least 70% result accuracy across 10 scored picks.", "earned": evaluated >= 10 and (correct / evaluated * 100) >= 70},
        {"name": "Elite Predictor", "detail": "Reach at least 65% result accuracy across 25 scored picks.", "earned": evaluated >= 25 and (correct / evaluated * 100) >= 65},
        {"name": "Weekly Champion", "detail": "Finish #1 on the verified weekly leaderboard.", "earned": weekly_rank == 1},
    ]
    return {
        "predictions": int(total_predictions), "evaluated": evaluated,
        "correct": correct, "exact": exact, "points": points,
        "accuracy": round(correct / evaluated * 100, 1) if evaluated else 0,
        "current_streak": current_streak, "best_streak": best_streak,
        "weekly": weekly, "monthly": monthly,
        "achievements": achievements,
        "earned_achievements": sum(1 for item in achievements if item["earned"]),
    }


def arena_get_monthly_champions(limit=10):
    """Current-month standings based only on predictions with verified scores."""
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
    connection = analytics_db()
    try:
        rows = connection.execute("""
            SELECT p.player_id,
                   (SELECT q.display_name FROM arena_predictions q
                    WHERE q.player_id=p.player_id
                    ORDER BY q.updated_at DESC LIMIT 1) AS display_name,
                   COALESCE(SUM(p.points),0) AS points,
                   COUNT(*) AS evaluated,
                   COALESCE(SUM(p.result_correct),0) AS correct,
                   COALESCE(SUM(p.exact_correct),0) AS exact
            FROM arena_predictions p
            WHERE p.evaluated=1 AND p.kickoff_utc>=?
            GROUP BY p.player_id
            ORDER BY points DESC, exact DESC, correct DESC, evaluated DESC
            LIMIT ?
        """, (month_start, int(limit))).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()



def arena_get_streak_leaderboard(limit=10):
    """Rank players by their current consecutive correct-result streak."""
    connection = analytics_db()
    try:
        players = connection.execute("""
            SELECT p.player_id,
                   (SELECT q.display_name FROM arena_predictions q
                    WHERE q.player_id=p.player_id
                    ORDER BY q.updated_at DESC LIMIT 1) AS display_name
            FROM arena_predictions p
            WHERE p.evaluated=1
            GROUP BY p.player_id
        """).fetchall()
        output = []
        for player in players:
            results = connection.execute("""
                SELECT result_correct FROM arena_predictions
                WHERE player_id=? AND evaluated=1
                ORDER BY updated_at DESC, id DESC
            """, (player["player_id"],)).fetchall()
            streak = 0
            for result in results:
                if int(result["result_correct"] or 0):
                    streak += 1
                else:
                    break
            if streak:
                output.append({"player_id": player["player_id"],
                               "display_name": player["display_name"] or "Player",
                               "streak": streak})
        output.sort(key=lambda item: (-item["streak"], item["display_name"].lower()))
        return output[:int(limit)]
    finally:
        connection.close()


def arena_get_ai_comparison():
    connection = analytics_db()
    try:
        ai = connection.execute("""
            SELECT COUNT(*) AS evaluated, COALESCE(SUM(points),0) AS points,
                   COALESCE(SUM(result_correct),0) AS correct,
                   COALESCE(SUM(exact_correct),0) AS exact
            FROM arena_ai_predictions WHERE evaluated=1
        """).fetchone()
        users = connection.execute("""
            SELECT COUNT(*) AS evaluated, COALESCE(SUM(points),0) AS points,
                   COALESCE(SUM(result_correct),0) AS correct,
                   COALESCE(SUM(exact_correct),0) AS exact
            FROM arena_predictions WHERE evaluated=1
        """).fetchone()
        ai_data, user_data = dict(ai), dict(users)
        ai_data["average_points"] = round(ai_data["points"] / ai_data["evaluated"], 2) if ai_data["evaluated"] else 0
        user_data["average_points"] = round(user_data["points"] / user_data["evaluated"], 2) if user_data["evaluated"] else 0
        ai_data["accuracy"] = round(ai_data["correct"] / ai_data["evaluated"] * 100, 1) if ai_data["evaluated"] else 0
        user_data["accuracy"] = round(user_data["correct"] / user_data["evaluated"] * 100, 1) if user_data["evaluated"] else 0
        if not ai_data["evaluated"] or not user_data["evaluated"]:
            leader = "COLLECTING RESULTS"
        elif ai_data["average_points"] > user_data["average_points"]:
            leader = "SFAI CURRENTLY LEADS"
        elif ai_data["average_points"] < user_data["average_points"]:
            leader = "ARENA PLAYERS CURRENTLY LEAD"
        else:
            leader = "CURRENTLY LEVEL"
        return {"ai": ai_data, "users": user_data, "leader": leader}
    finally:
        connection.close()


def arena_get_player_predictions(player_id, limit=30):
    connection = analytics_db()
    try:
        rows = connection.execute("""
            SELECT p.fixture_key, p.competition_name, p.home_team, p.away_team,
                   p.predicted_home, p.predicted_away, p.actual_home, p.actual_away,
                   p.evaluated, p.result_correct, p.exact_correct, p.points,
                   p.kickoff_utc, p.created_at,
                   ai.predicted_home AS ai_home, ai.predicted_away AS ai_away,
                   ai.evaluated AS ai_evaluated, ai.points AS ai_points
            FROM arena_predictions p
            LEFT JOIN arena_ai_predictions ai ON ai.fixture_key=p.fixture_key
            WHERE p.player_id=?
            ORDER BY p.kickoff_utc DESC
            LIMIT ?
        """, (player_id, int(limit))).fetchall()
        output = [dict(row) for row in rows]
        now = datetime.now(timezone.utc)
        for item in output:
            kickoff = arena_parse_kickoff(item.get("kickoff_utc"))
            item["ai_visible"] = bool(kickoff and kickoff <= now and item.get("ai_home") is not None)
        return output
    finally:
        connection.close()


def arena_evaluate_due_predictions(force=False):
    """Score only fixtures with a unique, provider-verified full-time result."""
    now = datetime.now(timezone.utc)
    cutoff = (now - timedelta(minutes=110)).isoformat()
    connection = analytics_db()
    try:
        rows = connection.execute("""
            SELECT * FROM arena_predictions
            WHERE evaluated=0 AND kickoff_utc<=?
            ORDER BY kickoff_utc ASC LIMIT 40
        """, (cutoff,)).fetchall()
        due = [dict(row) for row in rows]
    finally:
        connection.close()

    updated = 0
    checked = 0
    for item in due:
        fixture_key = item.get("fixture_key", "")
        last_check = ARENA_RESULT_CHECKS.get(fixture_key, 0)
        if not force and time.time() - last_check < ARENA_RESULT_CHECK_SECONDS:
            continue
        if checked >= ARENA_MAX_AUTO_CHECKS_PER_REQUEST:
            break
        checked += 1
        ARENA_RESULT_CHECKS[fixture_key] = time.time()

        try:
            # Adapt Arena database field names to the existing verified-results helper.
            result_query_item = dict(item)
            result_query_item["competition"] = item.get("competition_code", "")
            result_query_item["home"] = item.get("home_team", "")
            result_query_item["away"] = item.get("away_team", "")
            result_rows = get_verified_results_for_prediction(result_query_item)
        except Exception as exc:
            print("Arena result verification error:", str(exc)[:160])
            continue

        target_home = normalize_team_name(item.get("home_team", ""))
        target_away = normalize_team_name(item.get("away_team", ""))
        kickoff = arena_parse_kickoff(item.get("kickoff_utc"))
        candidates = []
        for result in result_rows or []:
            if normalize_team_name(result.get("team1", "")) != target_home:
                continue
            if normalize_team_name(result.get("team2", "")) != target_away:
                continue
            result_date = str(result.get("date", ""))[:10]
            if kickoff and result_date and result_date < kickoff.date().isoformat():
                continue
            score = (result.get("score") or {}).get("ft", [])
            if not isinstance(score, (list, tuple)) or len(score) != 2:
                continue
            try:
                actual_home, actual_away = int(score[0]), int(score[1])
            except (TypeError, ValueError):
                continue
            candidates.append((result, actual_home, actual_away))

        if len(candidates) != 1:
            continue

        result, actual_home, actual_away = candidates[0]
        predicted_home = int(item.get("predicted_home", 0))
        predicted_away = int(item.get("predicted_away", 0))
        predicted_outcome = 1 if predicted_home > predicted_away else 0 if predicted_home == predicted_away else -1
        actual_outcome = 1 if actual_home > actual_away else 0 if actual_home == actual_away else -1
        exact_correct = int(predicted_home == actual_home and predicted_away == actual_away)
        result_correct = int(predicted_outcome == actual_outcome)
        points = 5 if exact_correct else 2 if result_correct else 0

        connection = analytics_db()
        try:
            cursor = connection.execute("""
                UPDATE arena_predictions
                SET actual_home=?, actual_away=?, evaluated=1,
                    result_correct=?, exact_correct=?, points=?, evaluation_source=?,
                    updated_at=?
                WHERE fixture_key=? AND player_id=? AND evaluated=0
            """, (
                actual_home, actual_away, result_correct, exact_correct, points,
                str(result.get("source") or "Verified results provider")[:80],
                datetime.now(timezone.utc).isoformat(), fixture_key, item["player_id"]
            ))
            connection.commit()
            updated += cursor.rowcount
        finally:
            connection.close()

        # Score the SFAI's previously stored forecast against the same verified result.
        ai_connection = analytics_db()
        try:
            ai_row = ai_connection.execute(
                "SELECT predicted_home, predicted_away FROM arena_ai_predictions WHERE fixture_key=? AND evaluated=0",
                (fixture_key,)
            ).fetchone()
            if ai_row:
                ai_home, ai_away = int(ai_row["predicted_home"]), int(ai_row["predicted_away"])
                ai_outcome = 1 if ai_home > ai_away else 0 if ai_home == ai_away else -1
                ai_exact = int(ai_home == actual_home and ai_away == actual_away)
                ai_correct = int(ai_outcome == actual_outcome)
                ai_points = 5 if ai_exact else 2 if ai_correct else 0
                ai_connection.execute("""
                    UPDATE arena_ai_predictions
                    SET actual_home=?, actual_away=?, evaluated=1, result_correct=?,
                        exact_correct=?, points=?, evaluation_source=?, updated_at=?
                    WHERE fixture_key=? AND evaluated=0
                """, (actual_home, actual_away, ai_correct, ai_exact, ai_points,
                      str(result.get("source") or "Verified results provider")[:80],
                      datetime.now(timezone.utc).isoformat(), fixture_key))
                ai_connection.commit()
        finally:
            ai_connection.close()

    return updated



def arena_get_intelligence_report():
    """Evaluate stored SFAI forecasts using verified full-time results only."""
    connection = analytics_db()
    try:
        rows = connection.execute("""
            SELECT predicted_home, predicted_away, actual_home, actual_away,
                   result_correct, exact_correct, points, home_probability,
                   draw_probability, away_probability, confidence, updated_at
            FROM arena_ai_predictions
            WHERE evaluated=1 AND actual_home IS NOT NULL AND actual_away IS NOT NULL
            ORDER BY updated_at DESC
        """).fetchall()
    finally:
        connection.close()

    total = len(rows)
    if not total:
        return {
            "evaluated": 0, "accuracy": 0, "exact_accuracy": 0,
            "mean_goal_error": None, "brier_score": None,
            "recent_accuracy": 0, "recent_count": 0,
            "confidence": [], "status": "COLLECTING VERIFIED RESULTS"
        }

    correct = sum(int(row["result_correct"] or 0) for row in rows)
    exact = sum(int(row["exact_correct"] or 0) for row in rows)
    goal_errors = []
    brier_values = []
    confidence_bins = {}
    for row in rows:
        ph, pa = row["predicted_home"], row["predicted_away"]
        ah, aa = row["actual_home"], row["actual_away"]
        if None not in (ph, pa, ah, aa):
            goal_errors.append((abs(int(ph)-int(ah)) + abs(int(pa)-int(aa))) / 2)
        probs = [row["home_probability"], row["draw_probability"], row["away_probability"]]
        if all(value is not None for value in probs):
            probs = [float(value) for value in probs]
            if max(probs) > 1:
                probs = [value / 100.0 for value in probs]
            if all(0 <= value <= 1 for value in probs) and sum(probs) > 0:
                total_prob = sum(probs)
                probs = [value / total_prob for value in probs]
                actual = [1, 0, 0] if ah > aa else [0, 1, 0] if ah == aa else [0, 0, 1]
                brier_values.append(sum((p-y)**2 for p, y in zip(probs, actual)))
        label = str(row["confidence"] or "UNKNOWN").upper()
        bucket = confidence_bins.setdefault(label, {"label": label, "count": 0, "correct": 0})
        bucket["count"] += 1
        bucket["correct"] += int(row["result_correct"] or 0)

    recent = rows[:10]
    recent_correct = sum(int(row["result_correct"] or 0) for row in recent)
    confidence = []
    for item in confidence_bins.values():
        item["accuracy"] = round(item["correct"] / item["count"] * 100, 1)
        confidence.append(item)
    confidence.sort(key=lambda item: item["label"])
    return {
        "evaluated": total,
        "accuracy": round(correct / total * 100, 1),
        "exact_accuracy": round(exact / total * 100, 1),
        "mean_goal_error": round(sum(goal_errors) / len(goal_errors), 2) if goal_errors else None,
        "brier_score": round(sum(brier_values) / len(brier_values), 4) if brier_values else None,
        "recent_accuracy": round(recent_correct / len(recent) * 100, 1),
        "recent_count": len(recent),
        "confidence": confidence,
        "status": "EARLY SAMPLE" if total < 20 else "TRACKING ACTIVE"
    }

def arena_render(message="", error="", force=False):
    player_id = arena_player_id()
    profile = arena_get_profile(player_id)
    token = arena_csrf_token()
    try:
        arena_evaluate_due_predictions(force=force)
    except Exception as exc:
        print("Arena evaluation skipped:", str(exc)[:140])
    fixtures, sources = arena_available_fixtures(force=force)
    connection = analytics_db()
    try:
        saved = connection.execute(
            "SELECT fixture_key, predicted_home, predicted_away FROM arena_predictions WHERE player_id=? AND evaluated=0",
            (player_id,)
        ).fetchall()
        saved_map = {row["fixture_key"]: (row["predicted_home"], row["predicted_away"]) for row in saved}
    finally:
        connection.close()
    for fixture in fixtures:
        existing = saved_map.get(fixture["fixture_key"])
        if existing:
            fixture["my_home"], fixture["my_away"] = existing
    ai_connection = analytics_db()
    try:
        ai_rows = ai_connection.execute(
            "SELECT fixture_key, predicted_home, predicted_away FROM arena_ai_predictions"
        ).fetchall()
        ai_map = {row["fixture_key"]: (row["predicted_home"], row["predicted_away"]) for row in ai_rows}
    finally:
        ai_connection.close()
    for fixture in fixtures:
        ai_pick = ai_map.get(fixture["fixture_key"])
        kickoff = arena_parse_kickoff(fixture.get("date"))
        fixture["ai_visible"] = bool(ai_pick and kickoff and kickoff <= datetime.now(timezone.utc))
        fixture["ai_home"] = ai_pick[0] if fixture["ai_visible"] else None
        fixture["ai_away"] = ai_pick[1] if fixture["ai_visible"] else None
    weekly_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    weekly_start = (weekly_start - timedelta(days=weekly_start.weekday())).isoformat()
    weekly_board = arena_get_leaderboard(limit=10, since=weekly_start)
    weekly_rank = next((rank for rank, player in enumerate(weekly_board, 1)
                        if player.get("player_id") == player_id), None)
    player_dashboard = arena_get_player_dashboard(player_id, weekly_rank=weekly_rank)
    return render(
        "arena",
        arena_profile=profile,
        arena_csrf=token,
        arena_player_id=player_id,
        arena_fixtures=fixtures[:40],
        arena_leaderboard=arena_get_leaderboard(),
        arena_weekly_leaderboard=weekly_board,
        arena_monthly_champions=arena_get_monthly_champions(),
        arena_streak_leaderboard=arena_get_streak_leaderboard(),
        arena_month_label=datetime.now(timezone.utc).strftime("%B %Y"),
        arena_dashboard=player_dashboard,
        arena_ai_comparison=arena_get_ai_comparison(),
        arena_intelligence=arena_get_intelligence_report(),
        arena_predictions=arena_get_player_predictions(player_id),
        arena_message=message,
        arena_error=error,
        arena_sources=sources
    )


@app.route("/arena", methods=["GET"])
def arena_home():
    force = request.args.get("refresh") == "1"
    message = ("Arena data refreshed." if force else
               "Arena profile saved." if request.args.get("profile") == "1" else
               "Prediction saved. Your pick is now locked at kickoff." if request.args.get("saved") == "1" else "")
    return arena_render(message=message, force=force)


@app.route("/arena/profile", methods=["POST"])
def arena_save_profile():
    if not arena_csrf_valid():
        return arena_render(error="Security token expired. Refresh the Arena page and try again."), 400
    player_id = arena_player_id()
    display_name = re.sub(r"[\x00-\x1f\x7f<>]", "", request.form.get("display_name", "")).strip()
    display_name = re.sub(r"\s+", " ", display_name)[:24]
    if len(display_name) < 2:
        return arena_render(error="Display name must contain at least 2 characters."), 400
    now = datetime.now(timezone.utc).isoformat()
    connection = analytics_db()
    try:
        connection.execute("""
            INSERT INTO arena_profiles(player_id, display_name, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(player_id) DO UPDATE SET
                display_name=excluded.display_name, updated_at=excluded.updated_at
        """, (player_id, display_name, now, now))
        connection.execute(
            "UPDATE arena_predictions SET display_name=?, updated_at=? WHERE player_id=?",
            (display_name, now, player_id)
        )
        connection.commit()
    finally:
        connection.close()
    return redirect(url_for("arena_home", profile="1"))


@app.route("/arena/predict", methods=["POST"])
def arena_submit_prediction():
    if not arena_csrf_valid():
        return arena_render(error="Security token expired. Refresh the Arena page and try again."), 400
    player_id = arena_player_id()
    profile = arena_get_profile(player_id)
    if not profile:
        return arena_render(error="Create your Arena profile before submitting a prediction."), 400

    fixture_key = str(request.form.get("fixture_key", ""))[:350]
    try:
        predicted_home = int(request.form.get("predicted_home", ""))
        predicted_away = int(request.form.get("predicted_away", ""))
    except (TypeError, ValueError):
        return arena_render(error="Enter a valid whole-number score for both teams."), 400
    if not fixture_key or not (0 <= predicted_home <= 15 and 0 <= predicted_away <= 15):
        return arena_render(error="Predicted goals must be whole numbers from 0 to 15."), 400

    # Revalidate against the current provider fixture list; never trust posted team names.
    fixtures, _ = get_upcoming_fixtures(force=False)
    selected = next((dict(match) for match in fixtures if arena_fixture_key(match) == fixture_key), None)
    if not selected:
        return arena_render(error="This fixture is no longer available. Refresh the Arena and select a current match."), 400
    kickoff = arena_parse_kickoff(selected.get("date"))
    if not kickoff or kickoff <= datetime.now(timezone.utc):
        return arena_render(error="Predictions are locked at kickoff. This match can no longer be selected."), 400
    if str(selected.get("state", "pre")).lower() not in ("pre", "scheduled", "not started", ""):
        return arena_render(error="This match has already started or is no longer scheduled."), 400

    code = str(selected.get("competition_code") or "")
    if not code:
        code = next((key for key, value in COMPETITIONS.items() if value == selected.get("league")), "")
    if not code:
        return arena_render(error="Competition details are unavailable for this fixture."), 400

    now = datetime.now(timezone.utc).isoformat()
    connection = analytics_db()
    try:
        existing = connection.execute(
            "SELECT evaluated FROM arena_predictions WHERE fixture_key=? AND player_id=?",
            (fixture_key, player_id)
        ).fetchone()
        if existing and existing["evaluated"]:
            return arena_render(error="This prediction has already been scored and cannot be changed."), 400
        connection.execute("""
            INSERT INTO arena_predictions(
                fixture_key, player_id, display_name, competition_code, competition_name,
                home_team, away_team, home_logo, away_logo, kickoff_utc,
                predicted_home, predicted_away, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(fixture_key, player_id) DO UPDATE SET
                display_name=excluded.display_name,
                predicted_home=excluded.predicted_home,
                predicted_away=excluded.predicted_away,
                home_logo=excluded.home_logo,
                away_logo=excluded.away_logo,
                kickoff_utc=excluded.kickoff_utc,
                updated_at=excluded.updated_at
        """, (
            fixture_key, player_id, profile["display_name"], code,
            str(selected.get("league") or COMPETITIONS.get(code, code)),
            str(selected.get("home") or ""), str(selected.get("away") or ""),
            str(selected.get("home_logo") or ""), str(selected.get("away_logo") or ""),
            kickoff.isoformat(), predicted_home, predicted_away, now, now
        ))
        connection.commit()
    finally:
        connection.close()
    record_search("Prediction Arena", str(selected.get("home")) + " vs " + str(selected.get("away")))
    try:
        arena_ensure_ai_prediction(selected, code)
    except Exception as exc:
        # The user's pick stays saved even if a provider cannot supply the AI input data.
        print("Arena AI forecast deferred:", str(exc)[:160])
    return redirect(url_for("arena_home", saved="1"))


@app.route("/api/arena/leaderboard")
def api_arena_leaderboard():
    players = arena_get_leaderboard(limit=50)
    public = []
    for rank, player in enumerate(players, 1):
        evaluated = int(player.get("evaluated") or 0)
        public.append({
            "rank": rank,
            "display_name": player.get("display_name") or "Player",
            "points": int(player.get("points") or 0),
            "predictions": int(player.get("predictions") or 0),
            "evaluated": evaluated,
            "correct": int(player.get("correct") or 0),
            "exact": int(player.get("exact") or 0),
            "accuracy": round(int(player.get("correct") or 0) / evaluated * 100, 1) if evaluated else None
        })
    response = jsonify({"players": public, "scoring": {"exact_score": 5, "correct_result": 2, "incorrect": 0}})
    response.headers["Cache-Control"] = "no-store"
    return response


# UPDATE 61: premium Match Center visuals, player imagery, stat comparisons and form streaks
# UPDATE 60: Match Center data cache, per-team form accuracy and independent tab loading
# UPDATE 58: Match Center UX and performance
# - Core score/summary/stats/lineups load first; H2H and comparison schedules are lazy-loaded.
# - Clear loading feedback, accessible selected tabs, sticky horizontal tab bar and responsive cards.

# ============================================================
# ESPN LIVE SCORES
# ============================================================

@app.route("/match-center/<event_id>")
def sfai_match_center(event_id):
    if event_id == "preview":
        event_id = ""
    elif not re.fullmatch(r"[0-9]{1,20}", str(event_id or "")):
        abort(404)
    return render("match_center", event_id=event_id, home=request.args.get("home", ""),
                  away=request.args.get("away", ""), league=request.args.get("league", ""),
                  match_date=request.args.get("date", ""))


# UPDATE 60: bounded Match Center response cache.
# Core data refreshes quickly; schedules/H2H/form are cached longer to avoid
# repeated provider calls when users switch tabs. Cache never creates data.
SFAI_MATCH_CENTER_CACHE = {}
SFAI_MATCH_CENTER_CACHE_LOCK = threading.Lock()
SFAI_MATCH_CENTER_CACHE_TTL = {"core": 25, "h2h": 300, "comparison": 180}
SFAI_MATCH_CENTER_CACHE_STALE = 900

def _sfai_mc_cache_get(key, max_age):
    now = time.time()
    with SFAI_MATCH_CENTER_CACHE_LOCK:
        item = SFAI_MATCH_CENTER_CACHE.get(key)
        if not item:
            return None, False
        age = now - float(item.get("saved_at") or 0)
        if age <= max_age:
            return item.get("payload"), False
        if age <= SFAI_MATCH_CENTER_CACHE_STALE:
            return item.get("payload"), True
    return None, False

def _sfai_mc_cache_put(key, payload):
    now = time.time()
    with SFAI_MATCH_CENTER_CACHE_LOCK:
        SFAI_MATCH_CENTER_CACHE[key] = {"payload": payload, "saved_at": now}
        # Bound memory use; retain newest 120 event/section entries.
        if len(SFAI_MATCH_CENTER_CACHE) > 120:
            oldest = sorted(SFAI_MATCH_CENTER_CACHE.items(), key=lambda pair: pair[1].get("saved_at", 0))
            for old_key, _ in oldest[:len(SFAI_MATCH_CENTER_CACHE) - 120]:
                SFAI_MATCH_CENTER_CACHE.pop(old_key, None)

# UPDATE 69 — DIRECT SFAI H2H ENGINE + LICENSED PLAYER PHOTO ARCHIVE
# UPDATE 67 — PORTUGAL OPENFOOTBALL SOURCE-ID FIX
# UPDATE 66 — H2H EMPTY-RESPONSE FALLBACK + SFAI OWN DATA ARCHIVE
# UPDATE 65 — SFAI OWN DATA ARCHIVE
# Store verified completed results locally. Public OpenFootball JSON is used only
# as an import source; all subsequent H2H/form calculations read SFAI's SQLite DB.
def _sfai_archive_init():
    conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=10)
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS match_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            competition TEXT NOT NULL, season TEXT NOT NULL, match_date TEXT NOT NULL,
            home TEXT NOT NULL, away TEXT NOT NULL, home_goals INTEGER NOT NULL,
            away_goals INTEGER NOT NULL, source TEXT NOT NULL,
            UNIQUE(competition, season, match_date, home, away)
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sfai_h2h ON match_results(home, away, match_date)")
        conn.execute("""CREATE TABLE IF NOT EXISTS archive_import_status (
            competition TEXT NOT NULL, season TEXT NOT NULL,
            attempted_at REAL NOT NULL, status TEXT NOT NULL,
            imported_rows INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (competition, season)
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS player_images (
            player_key TEXT PRIMARY KEY, player_name TEXT NOT NULL,
            team_name TEXT NOT NULL, image_url TEXT NOT NULL DEFAULT '',
            file_page TEXT NOT NULL DEFAULT '', artist TEXT NOT NULL DEFAULT '',
            license TEXT NOT NULL DEFAULT '', license_url TEXT NOT NULL DEFAULT '',
            checked_at REAL NOT NULL
        )""")
        conn.commit()
    finally:
        conn.close()


def _sfai_archive_import_openfootball(league, season, force=False):
    """Import explicitly completed results; memoize successful and failed attempts."""
    _sfai_archive_init()
    now = time.time()
    conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=10)
    try:
        status = conn.execute(
            "SELECT attempted_at, status FROM archive_import_status WHERE competition=? AND season=?",
            (str(league), str(season))
        ).fetchone()
    finally:
        conn.close()
    # A successful season is immutable enough for a daily refresh; failed URLs retry hourly.
    if status and not force:
        age = now - float(status[0] or 0)
        if status[1] == "ok" and age < 86400:
            return 0
        if status[1] != "ok" and age < 3600:
            return 0
    url = OPENFOOTBALL_BASE + "/" + str(season) + "/" + str(league) + ".json"
    state, rows_added = "error", 0
    try:
        response = session.get(url, timeout=(4, 9))
        response.raise_for_status()
        payload = response.json()
        matches = payload.get("matches", []) if isinstance(payload, dict) else []
        rows = []
        for match in matches if isinstance(matches, list) else []:
            if not isinstance(match, dict):
                continue
            home = str(match.get("team1") or "").strip()
            away = str(match.get("team2") or "").strip()
            score = match.get("score") or {}
            ft = score.get("ft") if isinstance(score, dict) else None
            if not home or not away or not isinstance(ft, (list, tuple)) or len(ft) != 2:
                continue
            try:
                hg, ag = int(ft[0]), int(ft[1])
            except (TypeError, ValueError):
                continue
            date_value = str(match.get("date") or match.get("datetime") or "")[:10]
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_value):
                continue
            rows.append((str(league), str(season), date_value, home, away, hg, ag, "OpenFootball"))
        conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=10)
        try:
            before = conn.total_changes
            if rows:
                conn.executemany("""INSERT OR IGNORE INTO match_results
                    (competition, season, match_date, home, away, home_goals, away_goals, source)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", rows)
            conn.commit()
            rows_added = conn.total_changes - before
        finally:
            conn.close()
        state = "ok"
    except (requests.RequestException, ValueError, TypeError, KeyError) as exc:
        print("SFAI archive import unavailable:", league, season, str(exc)[:140])
    conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=10)
    try:
        conn.execute("""INSERT INTO archive_import_status
            (competition, season, attempted_at, status, imported_rows)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(competition, season) DO UPDATE SET
            attempted_at=excluded.attempted_at, status=excluded.status,
            imported_rows=excluded.imported_rows""",
            (str(league), str(season), now, state, rows_added))
        conn.commit()
    finally:
        conn.close()
    return rows_added


def _sfai_resolve_openfootball_league(value):
    """Resolve league codes and common display-name variants safely."""
    raw = str(value or "").strip()
    if raw in OPENFOOTBALL_COMPETITIONS:
        return OPENFOOTBALL_COMPETITIONS[raw]
    if raw in OPENFOOTBALL_COMPETITIONS.values():
        return raw
    normalized = normalize_team_name(raw)
    if not normalized:
        return ""
    # Exact and contained-name matching handles provider labels such as
    # "Portuguese Primeira Liga" versus the internal "Primeira Liga".
    for code, label in COMPETITIONS.items():
        label_norm = normalize_team_name(label)
        if code in OPENFOOTBALL_COMPETITIONS and label_norm and (
            normalized == label_norm or normalized in label_norm or label_norm in normalized
        ):
            return OPENFOOTBALL_COMPETITIONS[code]
    aliases = {
        "portugueseprimeiraliga": "PPL",
        "primeiraliga": "PPL",
        "portugalprimiraliga": "PPL",
        "portugueseleague": "PPL",
        "englishpremierleague": "PL",
        "premierleague": "PL",
        "spanishlaliga": "PD",
        "laliga": "PD",
        "germanbundesliga": "BL1",
        "bundesliga": "BL1",
        "italianseriea": "SA",
        "seriea": "SA",
        "frenchligue1": "FL1",
        "ligue1": "FL1",
    }
    code = aliases.get(normalized)
    return OPENFOOTBALL_COMPETITIONS.get(code, "")


def _sfai_local_h2h(home, away, league):
    """SFAI-owned H2H and form; never relies on ESPN schedule endpoints."""
    if not home or not away:
        return {"h2h": [], "recent": [], "comparison": [], "archive_count": 0,
                "league_code": "", "league_archive_count": 0, "imported_count": 0}
    league_code = _sfai_resolve_openfootball_league(league)
    imported_count = 0
    if league_code:
        # Historical coverage is deliberately broader than the current three-season window.
        seasons = [f"{year}-{str(year + 1)[-2:]}" for year in range(2016, 2027)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(_sfai_archive_import_openfootball, league_code, season)
                       for season in seasons]
            for future in as_completed(futures):
                try:
                    imported_count += int(future.result() or 0)
                except Exception as exc:
                    print("SFAI archive season worker error:", str(exc)[:120])
    _sfai_archive_init()
    conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        if league_code:
            rows = conn.execute("""SELECT match_date, home, away, home_goals, away_goals, source
                FROM match_results WHERE competition=? ORDER BY match_date DESC LIMIT 10000""",
                (str(league_code),)).fetchall()
            league_rows = len(rows)
        else:
            rows = conn.execute("""SELECT match_date, home, away, home_goals, away_goals, source
                FROM match_results ORDER BY match_date DESC LIMIT 10000""").fetchall()
            league_rows = 0
    finally:
        conn.close()
    hn, an = normalize_team_name(home), normalize_team_name(away)
    def public(row):
        return {"date": row["match_date"], "home": row["home"], "away": row["away"],
                "score": f'{row["home_goals"]} - {row["away_goals"]}', "source": row["source"]}
    all_rows = [public(r) for r in rows]
    def team_match(value, target):
        return bool(target) and normalize_team_name(value) == target
    h2h = [m for m in all_rows if
           (team_match(m["home"], hn) and team_match(m["away"], an)) or
           (team_match(m["home"], an) and team_match(m["away"], hn))][:10]
    comparison = []
    recent_all = []
    for team, target in ((home, hn), (away, an)):
        played = wins = draws = losses = gf = ga = 0
        form = []
        for m in all_rows:
            mh, ma = normalize_team_name(m["home"]), normalize_team_name(m["away"])
            if target not in (mh, ma):
                continue
            try:
                hg, ag = [int(x.strip()) for x in m["score"].split("-")]
            except (ValueError, AttributeError):
                continue
            scored, conceded = (hg, ag) if mh == target else (ag, hg)
            played += 1; gf += scored; ga += conceded
            result = "W" if scored > conceded else ("D" if scored == conceded else "L")
            if result == "W": wins += 1
            elif result == "D": draws += 1
            else: losses += 1
            opponent = m["away"] if mh == target else m["home"]
            form.append({"result": result, "opponent": opponent, "score": m["score"], "date": m["date"]})
            if len(form) >= 10:
                break
        recent_all.extend([m for m in all_rows if target in (
            normalize_team_name(m["home"]), normalize_team_name(m["away"]))][:10])
        comparison.append({"team": team, "played": played, "wins": wins, "draws": draws,
                           "losses": losses, "gf": gf, "ga": ga,
                           "avg_gf": round(gf / played, 2) if played else "—", "form": form})
    # Merge each team's recent games without duplicates, most recent first.
    seen, recent = set(), []
    for item in sorted(recent_all, key=lambda x: x.get("date", ""), reverse=True):
        key = (item["date"], item["home"], item["away"], item["score"])
        if key not in seen:
            seen.add(key); recent.append(item)
    season_ok = season_failed = 0
    if league_code:
        conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=10)
        try:
            status_rows = conn.execute(
                "SELECT status, COUNT(*) FROM archive_import_status WHERE competition=? GROUP BY status",
                (str(league_code),)).fetchall()
            for status_name, count in status_rows:
                if status_name == "ok": season_ok = int(count)
                else: season_failed += int(count)
        finally:
            conn.close()
    return {"h2h": h2h, "recent": recent[:20], "comparison": comparison,
            "archive_count": len(rows), "league_code": league_code,
            "league_archive_count": league_rows, "imported_count": imported_count,
            "season_files_ok": season_ok, "season_files_failed": season_failed}


@app.route("/api/sfai/match-history/<event_id>", methods=["GET"])
def api_sfai_match_history(event_id):
    """Dedicated local-first endpoint: no ESPN request is made for H2H or form."""
    if not re.fullmatch(r"[0-9]{1,20}", str(event_id or "")):
        return jsonify({"ok": False, "error": "Invalid match ID."}), 400
    home = (request.args.get("home") or "").strip()
    away = (request.args.get("away") or "").strip()
    league = (request.args.get("league") or "").strip()
    if not home or not away:
        return jsonify({"ok": False, "error": "Home and away team names are required."}), 400
    try:
        local = _sfai_local_h2h(home, away, league)
        found = len(local.get("h2h") or [])
        note = ("SFAI historical archive · OpenFootball verified full-time results · "
                + str(local.get("season_files_ok", 0)) + " season files imported · "
                + str(local.get("league_archive_count", 0)) + " league matches indexed · "
                + (str(found) + " previous meetings found." if found else
                   ("Historical source files could not all be reached; no H2H claim is made." if
                    local.get("season_files_ok", 0) == 0 else
                    "No previous meeting found in the imported seasons.")))
        return jsonify({"ok": True, "event_id": event_id, "home": home, "away": away,
                        "league": league, "h2h": local.get("h2h", []),
                        "recent": local.get("recent", []),
                        "comparison": local.get("comparison", []),
                        "archive_checked": True, "archive_matches": local.get("archive_count", 0),
                        "archive_league": local.get("league_code", ""),
                        "archive_league_matches": local.get("league_archive_count", 0),
                        "archive_imported_now": local.get("imported_count", 0),
                        "archive_seasons_ok": local.get("season_files_ok", 0),
                        "archive_seasons_failed": local.get("season_files_failed", 0),
                        "data_source": "SFAI LOCAL ARCHIVE", "note": note})
    except Exception as exc:
        # Keep the frontend diagnostic visible instead of replacing it with a generic retry message.
        print("SFAI LOCAL MATCH HISTORY ERROR:", repr(exc))
        return jsonify({"ok": False, "event_id": event_id, "home": home, "away": away,
                        "h2h": [], "recent": [], "comparison": [],
                        "archive_checked": False,
                        "note": "SFAI archive error: " + str(exc)[:220],
                        "data_source": "SFAI ARCHIVE ERROR"})


@app.route("/api/match-center/<event_id>")
def api_match_center(event_id):
    """Return only provider-confirmed match details, recent form and H2H records."""
    if not re.fullmatch(r"[0-9]{1,20}", str(event_id or "")):
        return jsonify({"error": "Invalid match ID."}), 400
    base = "https://site.api.espn.com/apis/site/v2/sports/soccer/all"
    section = (request.args.get("section") or "core").lower()
    if section not in ("core", "h2h", "comparison"):
        section = "core"
    cache_key = (str(event_id), section)
    cached_payload, cached_stale = _sfai_mc_cache_get(cache_key, SFAI_MATCH_CENTER_CACHE_TTL[section])
    if cached_payload is not None and not cached_stale:
        response = jsonify(cached_payload)
        response.headers["X-SFAI-Cache"] = "HIT"
        return response
    try:
        response = requests.get(base + "/summary", params={"event": event_id}, timeout=(4, 10))
        response.raise_for_status()
        payload = response.json()
        header = payload.get("header") or {}
        competitions = header.get("competitions") or payload.get("competitions") or []
        competition = competitions[0] if competitions else {}
        competitors = competition.get("competitors") or []
        home = next((x for x in competitors if x.get("homeAway") == "home"), {})
        away = next((x for x in competitors if x.get("homeAway") == "away"), {})
        home_team, away_team = home.get("team") or {}, away.get("team") or {}
        status_obj = ((competition.get("status") or {}).get("type") or {})
        score = lambda item: (item.get("score") if item.get("score") is not None else "—")
        stats = []
        for team in (payload.get("boxscore") or {}).get("teams") or []:
            team_name = ((team.get("team") or {}).get("displayName") or "Team")
            for item in team.get("statistics") or []:
                stats.append({"team": team_name, "name": item.get("label") or item.get("name") or "Statistic",
                              "value": item.get("displayValue") or item.get("value") or "—"})
        # ESPN summaries expose match incidents under different keys across leagues.
        # Read only explicit provider records; never synthesize goals/cards/substitutions.
        events = []
        play_root = payload.get("plays") or {}
        play_items = play_root.get("items", []) if isinstance(play_root, dict) else play_root
        if not isinstance(play_items, list):
            play_items = []
        if not play_items:
            play_items = payload.get("keyEvents") or payload.get("scoringPlays") or []
        for play in play_items:
            if not isinstance(play, dict):
                continue
            play_type = play.get("type") or {}
            type_name = (play_type.get("text") if isinstance(play_type, dict) else str(play_type or "")) or play.get("typeText") or "Match event"
            clock = play.get("clock") or {}
            minute = clock.get("displayValue") if isinstance(clock, dict) else str(clock or "")
            text_value = play.get("text") or play.get("shortText") or play.get("description") or ""
            team_obj = play.get("team") or {}
            team_label = team_obj.get("displayName") or team_obj.get("name") or ""
            detail = " · ".join(x for x in (team_label, str(text_value).strip()) if x)
            if minute or detail:
                events.append({"time": minute, "type": type_name, "text": detail or type_name})
        events = events[:40]
        lineups = []
        for roster in payload.get("rosters") or []:
            roster_team = roster.get("team") or {}
            team_name = roster_team.get("displayName") or "Team"
            players = []
            for athlete in roster.get("roster") or roster.get("athletes") or []:
                person = athlete.get("athlete") or athlete
                name = person.get("displayName") or person.get("fullName")
                if name:
                    position_obj = athlete.get("position") or person.get("position") or {}
                    headshot = person.get("headshot") or athlete.get("headshot") or {}
                    if isinstance(headshot, dict): headshot = headshot.get("href") or headshot.get("url") or ""
                    players.append({"name": name,
                                    "position": (position_obj.get("abbreviation") or position_obj.get("displayName") or "") if isinstance(position_obj, dict) else str(position_obj or ""),
                                    "headshot": headshot if isinstance(headshot, str) else "",
                                    "jersey": athlete.get("jersey") or person.get("jersey") or ""})
            if players:
                lineups.append({"team": team_name, "logo": roster_team.get("logo") or ((roster_team.get("logos") or [{}])[0].get("href", "") if isinstance(roster_team.get("logos"), list) else ""),
                                "formation": roster.get("formation") or roster.get("displayFormation") or "SQUAD",
                                "players": players[:22]})
        result = {"event_id": event_id, "home": home_team.get("displayName") or "Home Team",
                  "away": away_team.get("displayName") or "Away Team", "home_score": score(home), "away_score": score(away),
                  "league": ((header.get("league") or {}).get("name") or "Football"),
                  "date": header.get("competitions", [{}])[0].get("date", "") if header.get("competitions") else "",
                  "status": status_obj.get("shortDetail") or status_obj.get("detail") or "Scheduled",
                  "home_logo": home_team.get("logo") or "", "away_logo": away_team.get("logo") or "",
                  "statistics": stats, "events": events, "lineups": lineups, "h2h": [], "recent": [], "comparison": [],
                  "note": "Match facts, events, statistics and player names are shown only when supplied by ESPN. Missing information is not estimated."}
        # Core match information is returned immediately. Team schedules are
        # fetched only when the user opens H2H or Comparison, keeping first load fast.
        if section == "core":
            _sfai_mc_cache_put(cache_key, result)
            response = jsonify(result)
            response.headers["X-SFAI-Cache"] = "MISS"
            return response
        team_ids = [str((home_team or {}).get("id") or ""), str((away_team or {}).get("id") or "")]
        schedules = {}
        def get_schedule(team_id):
            if not team_id.isdigit(): return []
            try:
                r = requests.get(base + "/teams/" + team_id + "/schedule", timeout=(2, 5))
                if r.status_code != 200: return []
                events = r.json().get("events") or []
                parsed = []
                for ev in events:
                    comps = ev.get("competitions") or []
                    if not comps: continue
                    sides = comps[0].get("competitors") or []
                    h = next((x for x in sides if x.get("homeAway") == "home"), {})
                    a = next((x for x in sides if x.get("homeAway") == "away"), {})
                    ht, at = h.get("team") or {}, a.get("team") or {}
                    hs, ass = h.get("score"), a.get("score")
                    st = ((comps[0].get("status") or {}).get("type") or {}).get("state", "")
                    # ESPN sometimes supplies score as a {$ref: ...} object,
                    # not as a numeric score. Never display or count that URL
                    # as a result; accept only explicit numeric goal values.
                    def verified_goal(value):
                        if isinstance(value, dict):
                            value = value.get("displayValue", value.get("value"))
                        if isinstance(value, bool) or value is None:
                            return None
                        text_value = str(value).strip()
                        if not re.fullmatch(r"\d{1,2}", text_value):
                            return None
                        return int(text_value)
                    home_goals, away_goals = verified_goal(hs), verified_goal(ass)
                    if (ht.get("displayName") and at.get("displayName") and
                            home_goals is not None and away_goals is not None and st == "post"):
                        parsed.append({"home": ht.get("displayName"), "away": at.get("displayName"),
                                       "score": str(home_goals) + " - " + str(away_goals), "date": (ev.get("date") or "")[:10]})
                return parsed
            except (requests.RequestException, ValueError): return []
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = {pool.submit(get_schedule, tid): tid for tid in team_ids if tid}
            for future in as_completed(futures): schedules[futures[future]] = future.result()
        all_recent = []
        for tid in team_ids:
            all_recent.extend(schedules.get(tid, []))
        # de-duplicate schedules and retain most recent completed games
        seen = set(); unique = []
        for item in sorted(all_recent, key=lambda x: x.get("date", ""), reverse=True):
            key = (item["date"], item["home"], item["away"], item["score"])
            if key not in seen: seen.add(key); unique.append(item)
        result["recent"] = unique[:20]
        home_norm = re.sub(r"[^a-z0-9]", "", result["home"].lower())
        away_norm = re.sub(r"[^a-z0-9]", "", result["away"].lower())
        result["h2h"] = [m for m in unique if
                         (re.sub(r"[^a-z0-9]", "", m["home"].lower()) == home_norm and re.sub(r"[^a-z0-9]", "", m["away"].lower()) == away_norm) or
                         (re.sub(r"[^a-z0-9]", "", m["home"].lower()) == away_norm and re.sub(r"[^a-z0-9]", "", m["away"].lower()) == home_norm)][:10]
        def form_for(team_name, items):
            target = re.sub(r"[^a-z0-9]", "", team_name.lower())
            w = d = l = gf = ga = played = 0
            team_games = []
            form_rows = []
            for m in items:
                hname = re.sub(r"[^a-z0-9]", "", m["home"].lower()); aname = re.sub(r"[^a-z0-9]", "", m["away"].lower())
                if target not in (hname, aname): continue
                team_games.append((hname, aname, m))
            # Use each team's own ten latest verified completed results.
            team_games.sort(key=lambda row: row[2].get("date", ""), reverse=True)
            for hname, aname, m in team_games[:10]:
                try: hg, ag = [int(x.strip()) for x in m["score"].split("-")]
                except (ValueError, AttributeError): continue
                scored, conceded = (hg, ag) if hname == target else (ag, hg)
                gf += scored; ga += conceded; played += 1
                if scored > conceded: w += 1; outcome = "W"
                elif scored == conceded: d += 1; outcome = "D"
                else: l += 1; outcome = "L"
                opponent = m["away"] if hname == target else m["home"]
                form_rows.append({"result": outcome, "opponent": opponent, "score": m["score"], "date": m.get("date", "")})
            return {"team": team_name, "played": played, "wins": w, "draws": d, "losses": l,
                    "gf": gf, "ga": ga, "avg_gf": round(gf / played, 2) if played else "—", "form": form_rows}
        result["comparison"] = [form_for(result["home"], unique), form_for(result["away"], unique)]

        # UPDATE 66: ESPN may return HTTP 200 while its team schedule endpoints
        # provide empty lists (for example, 403 responses hidden by get_schedule).
        # In that case, use the verified SFAI archive as a fallback as well.
        if section in ("h2h", "comparison") and (
            (section == "h2h" and not result.get("h2h")) or
            (section == "comparison" and (not result.get("recent") or not any(
                int(x.get("played") or 0) for x in result.get("comparison", [])
            )))
        ):
            local_home = (request.args.get("home") or result.get("home") or "").strip()
            local_away = (request.args.get("away") or result.get("away") or "").strip()
            local_league = (request.args.get("league") or result.get("league") or "").strip()
            if local_home and local_away:
                local = _sfai_local_h2h(local_home, local_away, local_league)
                # Always expose archive diagnostics, including an empty archive,
                # so the UI can distinguish "no meetings" from "no import".
                result["archive_checked"] = True
                result["archive_league"] = local.get("league_code", "")
                result["archive_league_matches"] = local.get("league_archive_count", 0)
                result["archive_matches"] = local.get("archive_count", 0)
                result["data_source"] = "ESPN + SFAI LOCAL ARCHIVE CHECK"
                if not local.get("h2h"):
                    result["note"] = (
                        "SFAI checked its local verified-results archive for league "
                        + str(local.get("league_code") or "(league not resolved)")
                        + ". Archived league matches: "
                        + str(local.get("league_archive_count", 0))
                        + ". No previous meeting is shown unless a verified score is found."
                    )
                if local.get("h2h") and not result.get("h2h"):
                    result["h2h"] = local["h2h"]
                if local.get("recent") and not result.get("recent"):
                    result["recent"] = local["recent"]
                if local.get("comparison") and (
                    not result.get("comparison") or
                    not any(int(x.get("played") or 0) for x in result.get("comparison", []))
                ):
                    result["comparison"] = local["comparison"]
                if local.get("h2h") or local.get("recent") or any(
                    int(x.get("played") or 0) for x in local.get("comparison", [])
                ):
                    result["data_source"] = "SFAI LOCAL ARCHIVE + ESPN"
                    result["archive_matches"] = local.get("archive_count", 0)
                    result["archive_league"] = local.get("league_code", "")
                    result["archive_league_matches"] = local.get("league_archive_count", 0)
                    result["note"] = "ESPN match details are combined with SFAI's local archive. Only explicit numeric scores are accepted; missing results are not estimated."
        _sfai_mc_cache_put(cache_key, result)
        response = jsonify(result)
        response.headers["X-SFAI-Cache"] = "MISS"
        return response
    except (requests.RequestException, ValueError, KeyError) as exc:
        # UPDATE 65: when ESPN is blocked, serve H2H and form from SFAI's own
        # persistent archive, importing only verified public historical scores.
        if section in ("h2h", "comparison"):
            local_home = request.args.get("home", "").strip()
            local_away = request.args.get("away", "").strip()
            local_league = request.args.get("league", "").strip()
            local = _sfai_local_h2h(local_home, local_away, local_league)
            if local_home and local_away:
                fallback = {"event_id": event_id, "home": local_home, "away": local_away,
                            "h2h": local.get("h2h", []), "recent": local.get("recent", []),
                            "comparison": local.get("comparison", []), "statistics": [],
                            "events": [], "lineups": [],
                            "note": "H2H and team form are calculated from SFAI's local historical results archive. Source: OpenFootball imports; no results are fabricated.",
                            "data_source": "SFAI LOCAL ARCHIVE", "archive_matches": local.get("archive_count", 0),
                            "archive_league": local.get("league_code", ""),
                            "archive_league_matches": local.get("league_archive_count", 0)}
                _sfai_mc_cache_put(cache_key, fallback)
                response = jsonify(fallback)
                response.headers["X-SFAI-Cache"] = "SFAI-ARCHIVE"
                return response
        stale_payload, _ = _sfai_mc_cache_get(cache_key, SFAI_MATCH_CENTER_CACHE_STALE)
        if stale_payload is not None:
            response = jsonify({**stale_payload, "cache_warning": "Showing the last successful verified match data while the provider is unavailable."})
            response.headers["X-SFAI-Cache"] = "STALE"
            return response
        return jsonify({"error": "Match details are temporarily unavailable.", "detail": str(exc)[:120]}), 502


# ============================================================
# SFAI PLAYER IMAGE ARCHIVE — Wikimedia Commons, verified licenses
# ============================================================
def _sfai_player_image_key(name, team):
    return normalize_team_name(name) + "|" + normalize_team_name(team)


def _sfai_commons_player_image(name, team):
    """Find a clearly attributable, freely licensed Commons photo; never guess identity."""
    name = str(name or "").strip()
    team = str(team or "").strip()
    if len(name) < 5:
        return None
    params = {
        "action": "query", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": 'filetype:bitmap "' + name + '" football',
        "gsrlimit": 10, "prop": "imageinfo", "iiprop": "url|extmetadata",
        "iiurlwidth": 240, "format": "json"
    }
    try:
        response = session.get("https://commons.wikimedia.org/w/api.php",
                               params=params, timeout=(4, 8))
        response.raise_for_status()
        pages = (response.json().get("query") or {}).get("pages") or {}
    except (requests.RequestException, ValueError, TypeError) as exc:
        print("SFAI Commons image lookup unavailable:", name, str(exc)[:100])
        return None
    tokens = [x for x in re.findall(r"[a-z0-9]+", name.lower()) if len(x) > 2]
    team_tokens = [x for x in re.findall(r"[a-z0-9]+", team.lower()) if len(x) > 3]
    for page in pages.values():
        if not isinstance(page, dict):
            continue
        info_list = page.get("imageinfo") or []
        if not info_list:
            continue
        info = info_list[0]
        meta = info.get("extmetadata") or {}
        title = html.unescape(str(page.get("title") or ""))
        description = str((meta.get("ImageDescription") or {}).get("value") or "")
        searchable = re.sub(r"<[^>]+>", " ", html.unescape(title + " " + description)).lower()
        # Require every meaningful name token; for one-token names also require a team token.
        if not tokens or not all(token in searchable for token in tokens):
            continue
        if len(tokens) == 1 and team_tokens and not any(token in searchable for token in team_tokens):
            continue
        license_name = str((meta.get("LicenseShortName") or {}).get("value") or "").strip()
        license_lower = license_name.lower()
        allowed = (("cc0" in license_lower or "cc by" in license_lower or
                    "public domain" in license_lower or "pd-" in license_lower)
                   and "nc" not in license_lower and "nd" not in license_lower)
        if not allowed:
            continue
        image_url = info.get("thumburl") or info.get("url") or ""
        file_page = info.get("descriptionurl") or ""
        if not image_url.startswith("https://upload.wikimedia.org/") or not file_page.startswith("https://commons.wikimedia.org/"):
            continue
        artist = str((meta.get("Artist") or {}).get("value") or "").strip()
        artist = re.sub(r"<[^>]+>", " ", html.unescape(artist))[:180]
        license_url = str((meta.get("LicenseUrl") or {}).get("value") or "").strip()
        return {"image_url": image_url, "file_page": file_page, "artist": artist,
                "license": license_name, "license_url": license_url}
    return None


@app.route("/api/sfai/player-images", methods=["POST"])
def api_sfai_player_images():
    """Resolve up to 24 player photos with attribution; cached misses avoid repeat queries."""
    payload = request.get_json(silent=True) or {}
    players = payload.get("players") or []
    if not isinstance(players, list):
        return jsonify({"images": []}), 400
    players = [x for x in players[:24] if isinstance(x, dict)]
    _sfai_archive_init()
    conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=10)
    try:
        now = time.time()
        output = [None] * len(players)
        pending = []
        for index, player in enumerate(players):
            name, team = str(player.get("name") or "").strip()[:120], str(player.get("team") or "").strip()[:120]
            key = _sfai_player_image_key(name, team)
            row = conn.execute("SELECT image_url,file_page,artist,license,license_url,checked_at FROM player_images WHERE player_key=?", (key,)).fetchone()
            if row and now - float(row[5] or 0) < 30 * 86400:
                if row[0]:
                    output[index] = {"image_url": row[0], "file_page": row[1], "artist": row[2], "license": row[3], "license_url": row[4]}
            else:
                pending.append((index, key, name, team))
    finally:
        conn.close()
    def lookup(item):
        index, key, name, team = item
        return index, key, name, team, _sfai_commons_player_image(name, team)
    resolved = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(lookup, item) for item in pending]
        for future in as_completed(futures):
            try:
                resolved.append(future.result())
            except Exception as exc:
                print("SFAI player image worker error:", str(exc)[:100])
    if resolved:
        conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=10)
        try:
            for index, key, name, team, item in resolved:
                item = item or {}
                conn.execute("""INSERT INTO player_images
                    (player_key,player_name,team_name,image_url,file_page,artist,license,license_url,checked_at)
                    VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(player_key) DO UPDATE SET
                    player_name=excluded.player_name,team_name=excluded.team_name,
                    image_url=excluded.image_url,file_page=excluded.file_page,artist=excluded.artist,
                    license=excluded.license,license_url=excluded.license_url,checked_at=excluded.checked_at""",
                    (key,name,team,item.get("image_url",""),item.get("file_page",""),item.get("artist",""),
                     item.get("license",""),item.get("license_url",""),now))
                if item:
                    output[index] = item
            conn.commit()
        finally:
            conn.close()
    return jsonify({"images": output, "source": "Wikimedia Commons", "license_verified": True})


# Short-lived live-score cache: keep the last successful provider response available
# during brief network interruptions. Cache is process-local and never fabricates scores.
SFAI_LIVE_CACHE = {"payload": None, "saved_at": 0.0}
SFAI_LIVE_CACHE_LOCK = threading.Lock()
SFAI_LIVE_CACHE_TTL = 20
SFAI_API_FOOTBALL_LIVE_CACHE_TTL = max(60, int(os.getenv("SFAI_API_FOOTBALL_LIVE_CACHE_TTL", "900")))
SFAI_LIVE_CACHE_STALE_MAX = 240

@app.route("/live")
def live():
    return render("live")


@app.route("/api/live")
def api_live():
    """Return verified live scores. Prefer API-Football when configured; ESPN is fallback."""
    now = time.time()

    with SFAI_LIVE_CACHE_LOCK:
        cached = SFAI_LIVE_CACHE.get("payload")
        saved_at = float(SFAI_LIVE_CACHE.get("saved_at") or 0)
        cached_provider = (cached or {}).get("provider", "ESPN")
        cache_ttl = (
            SFAI_API_FOOTBALL_LIVE_CACHE_TTL
            if cached_provider == "API-Football"
            else SFAI_LIVE_CACHE_TTL
        )
        if cached is not None and now - saved_at <= cache_ttl:
            return jsonify({
                **cached, "cached": True, "stale": False,
                "updated_at": datetime.fromtimestamp(saved_at, timezone.utc).isoformat(),
                "next_provider_refresh_seconds": max(0, int(cache_ttl - (now - saved_at)))
            })

    provider_errors = []

    # UPDATE 64: API-Football is the primary live-score source when its key is set.
    # Its free tier is limited to 100 requests/day, so cache for 15 minutes by default.
    if API_FOOTBALL_KEY:
        try:
            response = requests.get(
                "https://v3.football.api-sports.io/fixtures",
                params={"live": "all"},
                headers={"x-apisports-key": API_FOOTBALL_KEY, "Accept": "application/json"},
                timeout=(5, 12)
            )
            response.raise_for_status()
            payload = response.json()
            api_errors = payload.get("errors") if isinstance(payload, dict) else None
            if api_errors:
                raise ValueError("API-Football returned errors: " + str(api_errors)[:220])
            if not isinstance(payload, dict) or not isinstance(payload.get("response", []), list):
                raise ValueError("API-Football returned an unexpected response format.")

            matches = []
            for item in payload.get("response", []) or []:
                try:
                    fixture = item.get("fixture") or {}
                    league = item.get("league") or {}
                    teams = item.get("teams") or {}
                    goals = item.get("goals") or {}
                    status = fixture.get("status") or {}
                    fixture_id = fixture.get("id")
                    home = teams.get("home") or {}
                    away = teams.get("away") or {}
                    if not fixture_id or not home.get("name") or not away.get("name"):
                        continue

                    short_status = str(status.get("short") or "LIVE").upper()
                    elapsed = status.get("elapsed")
                    live_statuses = {"1H", "HT", "2H", "ET", "BT", "P", "LIVE"}
                    if elapsed is not None and short_status in live_statuses:
                        status_label = f"{short_status} · {elapsed}'"
                    else:
                        status_label = status.get("long") or short_status

                    matches.append({
                        "id": str(fixture_id),
                        "league": league.get("name") or "Football",
                        "home": home.get("name") or "Home",
                        "away": away.get("name") or "Away",
                        "home_score": goals.get("home") if goals.get("home") is not None else "-",
                        "away_score": goals.get("away") if goals.get("away") is not None else "-",
                        "home_logo": home.get("logo") or "",
                        "away_logo": away.get("logo") or "",
                        "date": fixture.get("date") or "",
                        "status": status_label,
                        "state": "in" if short_status in live_statuses else "pre",
                        "provider": "API-Football"
                    })
                except (AttributeError, TypeError, ValueError):
                    continue

            fresh = {"matches": matches, "provider": "API-Football"}
            with SFAI_LIVE_CACHE_LOCK:
                SFAI_LIVE_CACHE["payload"] = fresh
                SFAI_LIVE_CACHE["saved_at"] = now
            return jsonify({
                **fresh, "cached": False, "stale": False,
                "updated_at": datetime.fromtimestamp(now, timezone.utc).isoformat(),
                "next_provider_refresh_seconds": SFAI_API_FOOTBALL_LIVE_CACHE_TTL
            })
        except (requests.RequestException, ValueError, TypeError) as exc:
            provider_errors.append("API-Football: " + str(exc)[:220])

    # ESPN fallback is retained for deployments without an API-Football key.
    scoreboard_urls = [
        "https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/esp.1/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/ger.1/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/ita.1/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/fra.1/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/por.1/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/ned.1/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.europa/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/usa.1/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/bra.1/scoreboard",
        "https://site.api.espn.com/apis/site/v2/sports/soccer/arg.1/scoreboard",
    ]

    def fetch_scoreboard(url):
        response = requests.get(
            url, timeout=(3, 6),
            headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0 SFAI/1.0"}
        )
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("events", []), list):
            raise ValueError("Unexpected ESPN scoreboard response")
        return data.get("events", [])

    events = []
    successful_feeds = 0
    try:
        events = fetch_scoreboard(scoreboard_urls[0])
        successful_feeds = 1
    except (requests.RequestException, ValueError, TypeError) as exc:
        provider_errors.append("ESPN aggregate: " + str(exc)[:160])

    if not events:
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(fetch_scoreboard, url) for url in scoreboard_urls[1:]]
            for future in as_completed(futures):
                try:
                    batch = future.result()
                    successful_feeds += 1
                    events.extend(batch)
                except (requests.RequestException, ValueError, TypeError) as exc:
                    if len(provider_errors) < 8:
                        provider_errors.append("ESPN league: " + str(exc)[:140])

    matches = []
    seen_ids = set()
    for event in events:
        try:
            event_id = str(event.get("id") or "")
            competitions = event.get("competitions") or []
            if not event_id or event_id in seen_ids or not competitions:
                continue
            competition = competitions[0]
            competitors = competition.get("competitors") or []
            home = next((x for x in competitors if x.get("homeAway") == "home"), {})
            away = next((x for x in competitors if x.get("homeAway") == "away"), {})
            home_team, away_team = home.get("team") or {}, away.get("team") or {}
            status = ((competition.get("status") or {}).get("type") or {})
            seen_ids.add(event_id)
            matches.append({
                "id": event_id,
                "league": (event.get("season") or {}).get("name") or event.get("name") or "Football",
                "home": home_team.get("displayName") or "Home",
                "away": away_team.get("displayName") or "Away",
                "home_score": home.get("score", "-"),
                "away_score": away.get("score", "-"),
                "home_logo": home_team.get("logo") or "",
                "away_logo": away_team.get("logo") or "",
                "date": event.get("date") or "",
                "status": status.get("shortDetail") or status.get("detail") or "Scheduled",
                "state": status.get("state", "pre"),
                "provider": "ESPN"
            })
        except (AttributeError, TypeError, ValueError):
            continue

    if successful_feeds:
        fresh = {"matches": matches, "provider": "ESPN"}
        with SFAI_LIVE_CACHE_LOCK:
            SFAI_LIVE_CACHE["payload"] = fresh
            SFAI_LIVE_CACHE["saved_at"] = now
        return jsonify({
            **fresh, "cached": False, "stale": False,
            "updated_at": datetime.fromtimestamp(now, timezone.utc).isoformat(),
            "feeds_used": successful_feeds
        })

    with SFAI_LIVE_CACHE_LOCK:
        cached = SFAI_LIVE_CACHE.get("payload")
        saved_at = float(SFAI_LIVE_CACHE.get("saved_at") or 0)
    if cached is not None and now - saved_at <= 1800:
        return jsonify({
            **cached, "cached": True, "stale": True,
            "updated_at": datetime.fromtimestamp(saved_at, timezone.utc).isoformat(),
            "warning": "Showing the last verified live-score snapshot; current providers are unavailable."
        })

    return jsonify({
        "error": "Live scores are temporarily unavailable.",
        "matches": [], "cached": False, "stale": False,
        "provider": "API-Football / ESPN",
        "api_football_key_configured": bool(API_FOOTBALL_KEY),
        "detail": provider_errors[:8]
    }), 502

@app.route("/api/live/<event_id>")
def api_live_detail(event_id):
    """Best-effort ESPN match detail; only provider-supplied stats are returned."""
    if not re.fullmatch(r"[0-9]{1,20}", str(event_id or "")):
        return jsonify({"error": "Invalid match id."}), 400
    url = "https://site.api.espn.com/apis/site/v2/sports/soccer/all/summary"
    try:
        response = requests.get(url, params={"event": event_id}, timeout=(4, 9))
        response.raise_for_status()
        payload = response.json()
        boxscore = payload.get("boxscore") or {}
        teams = boxscore.get("teams") or []
        stats = []
        for team in teams:
            team_name = ((team.get("team") or {}).get("displayName") or
                         (team.get("team") or {}).get("name") or "Team")
            for item in team.get("statistics") or []:
                stats.append({
                    "team": team_name,
                    "name": item.get("label") or item.get("name") or "Statistic",
                    "value": item.get("displayValue") or item.get("value") or "—"
                })
        lineups = []
        for roster in payload.get("rosters") or []:
            team_name = ((roster.get("team") or {}).get("displayName") or "Team")
            athletes = []
            for athlete in roster.get("roster") or roster.get("athletes") or []:
                person = athlete.get("athlete") or athlete
                name = person.get("displayName") or person.get("fullName")
                if name:
                    athletes.append({"name": name, "position": (athlete.get("position") or {}).get("abbreviation") or ""})
            if athletes:
                lineups.append({"team": team_name, "players": athletes[:18]})
        return jsonify({
            "event_id": event_id,
            "statistics": stats,
            "lineups": lineups,
            "available": bool(stats or lineups),
            "note": "Only statistics and lineups supplied by ESPN are displayed. Missing details are not estimated."
        })
    except (requests.RequestException, ValueError):
        return jsonify({"error": "Match details are temporarily unavailable.", "statistics": [], "lineups": []}), 502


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

@app.route("/intelligence")
def intelligence():
    items = load_history()
    evaluated = [x for x in items if x.get("evaluated") and
                 x.get("actual_home") is not None and x.get("actual_away") is not None]
    correct = exact = 0
    brier_values = []
    market_counts = {
        "Over 1.5": [0, 0, "over15_probability"],
        "Over 2.5": [0, 0, "over25_probability"],
        "Over 3.5": [0, 0, "over35_probability"],
        "Both Teams To Score": [0, 0, "btts_probability"],
    }
    for item in evaluated:
        try:
            ah, aa = int(item["actual_home"]), int(item["actual_away"])
            probs = [float(item.get(k, 0) or 0) for k in
                     ("home_probability", "draw_probability", "away_probability")]
            actual_idx = 0 if ah > aa else 1 if ah == aa else 2
            if probs.index(max(probs)) == actual_idx:
                correct += 1
            top = item.get("top_score") or []
            if len(top) == 2 and int(top[0]) == ah and int(top[1]) == aa:
                exact += 1
            targets = [1 if actual_idx == i else 0 for i in range(3)]
            brier_values.append(sum((p-t)**2 for p, t in zip(probs, targets))/3)
            actual_markets = {
                "Over 1.5": ah + aa >= 2, "Over 2.5": ah + aa >= 3,
                "Over 3.5": ah + aa >= 4, "Both Teams To Score": ah > 0 and aa > 0
            }
            for label, outcome in actual_markets.items():
                bucket = market_counts[label]
                stored = item.get(bucket[2])
                if stored is not None:
                    bucket[1] += 1
                    if (float(stored) >= 0.5) == outcome:
                        bucket[0] += 1
        except (TypeError, ValueError, KeyError, IndexError):
            continue

    total = len(evaluated)
    stats = {
        "total_predictions": len(items),
        "evaluated": total,
        "pending": len(items) - total,
        "accuracy": round(correct / total * 100, 1) if total else 0,
        "exact_rate": round(exact / total * 100, 1) if total else 0,
        "brier": round(sum(brier_values)/len(brier_values), 4) if brier_values else None,
    }
    markets = [
        {"label": label, "count": values[1],
         "accuracy": round(values[0]/values[1]*100, 1) if values[1] else 0}
        for label, values in market_counts.items() if values[1]
    ]
    recent = []
    for item in reversed(items[-12:]):
        try:
            recent.append({
                "home": str(item.get("home", "Home"))[:80],
                "away": str(item.get("away", "Away"))[:80],
                "competition": str(item.get("competition", "—"))[:24],
                "date_saved": str(item.get("date_saved", ""))[:19],
                "home_xg": round(float(item["home_xg"]), 2) if item.get("home_xg") is not None else None,
                "away_xg": round(float(item["away_xg"]), 2) if item.get("away_xg") is not None else None,
                "home_probability": round(float(item.get("home_probability", 0))*100, 1),
                "draw_probability": round(float(item.get("draw_probability", 0))*100, 1),
                "away_probability": round(float(item.get("away_probability", 0))*100, 1),
                "confidence": str((item.get("confidence") or {}).get("label", "N/A")),
                "confidence_score": int((item.get("confidence") or {}).get("score", 0) or 0),
                "evaluated": bool(item.get("evaluated")),
            })
        except (TypeError, ValueError):
            continue
    return render("intelligence", intelligence_stats=stats,
                  intelligence_markets=markets, intelligence_recent=recent)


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
# UPDATE 44 — GLOBAL AUTOMATED PREDICTION BOARD (additive)
# UPDATE 45 — GLOBAL COVERAGE + SEASON FALLBACK
# ============================================================
# UPDATE 54 — PERSISTENT BOARD SNAPSHOT
# UPDATE 56 — FAST GLOBAL BOARD DATA PIPELINE
# Keep the last successful board between app restarts so visitors do not
# see an empty board while the first expensive provider/model refresh runs.
SFAI_BOARD_CACHE_SECONDS = 600
SFAI_BOARD_DISK_CACHE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "sfai_global_board_cache.json"
)

def _sfai_load_board_snapshot():
    try:
        with open(SFAI_BOARD_DISK_CACHE, "r", encoding="utf-8") as cache_file:
            saved = json.load(cache_file)
        payload = saved.get("payload") if isinstance(saved, dict) else None
        stamp = float(saved.get("time", 0)) if isinstance(saved, dict) else 0
        if isinstance(payload, dict) and isinstance(payload.get("predictions"), list):
            return {"time": stamp, "payload": payload}
    except (OSError, ValueError, TypeError):
        pass
    return {"time": 0, "payload": None}

SFAI_BOARD_CACHE = _sfai_load_board_snapshot()

def _sfai_save_board_snapshot(payload, stamp):
    temp_path = SFAI_BOARD_DISK_CACHE + ".tmp"
    try:
        with open(temp_path, "w", encoding="utf-8") as cache_file:
            json.dump({"time": stamp, "payload": payload}, cache_file,
                      ensure_ascii=False, separators=(",", ":"))
        os.replace(temp_path, SFAI_BOARD_DISK_CACHE)
    except (OSError, TypeError, ValueError) as exc:
        print("SFAI board disk-cache save skipped:", str(exc)[:120])


def _sfai_compute_global_board(force=False, limit=12):
    """Build board forecasts from fixtures with real league/team samples.

    This is the expensive worker. It must never run in the user's page request.
    """
    now = time.time()
    if (not force and SFAI_BOARD_CACHE.get("payload") is not None
            and now - SFAI_BOARD_CACHE.get("time", 0) < SFAI_BOARD_CACHE_SECONDS):
        return SFAI_BOARD_CACHE["payload"]

    fixtures, fixture_sources = get_upcoming_fixtures(force=force)
    cap = max(1, min(int(limit), 12))
    selected_fixtures = list(fixtures[:cap])

    def analyse_fixture(fixture):
        unavailable = 0
        home = str(fixture.get("home") or "").strip()
        away = str(fixture.get("away") or "").strip()
        comp = str(fixture.get("competition_code") or "")
        league = fixture.get("league") or COMPETITIONS.get(comp, comp or "Football")
        base = {"home": home, "away": away, "league": league,
                "competition_code": comp, "date": fixture.get("date"),
                "home_logo": fixture.get("home_logo") or "",
                "away_logo": fixture.get("away_logo") or "",
                "fixture_source": fixture.get("source") or "Fixture provider"}
        if not home or not away or not comp:
            return dict(base, status="insufficient_data",
                        message="Fixture is missing team or competition identifiers."), 1

        # ESPN fixture IDs are not Football-Data team IDs. Only verified
        # league/team history is used for these local-board predictions.
        home_sample = get_unified_team_stats(home, comp)
        away_sample = get_unified_team_stats(away, comp)
        if not home_sample or not away_sample:
            missing = "both teams" if not home_sample and not away_sample else ("home team" if not home_sample else "away team")
            return dict(base, status="insufficient_data",
                        message=f"Verified recent league data is not available for the {missing}; prediction withheld."), 1

        result, error = predict("local-board-home", "local-board-away",
                                competition=comp, home_name=home,
                                away_name=away, use_openfootball=True)
        if not result:
            return dict(base, status="insufficient_data",
                        message=str(error or "Prediction could not be calculated.")[:180]), 1

        def pct(value):
            try:
                return round(float(value) * 100, 1)
            except (TypeError, ValueError):
                return None

        markets = {"Over 1.5": pct(result.get("over15")),
                   "Over 2.5": pct(result.get("over25")),
                   "Over 3.5": pct(result.get("over35")),
                   "BTTS": pct(result.get("btts"))}
        valid_markets = [(k, v) for k, v in markets.items() if v is not None]
        strongest = max(valid_markets, key=lambda item: item[1]) if valid_markets else (None, None)
        top_score = (result.get("scores") or [None])[0]
        dc = result.get("double_chance") or {}
        home_played = int(result.get("home_played", 0) or 0)
        away_played = int(result.get("away_played", 0) or 0)
        quality = "STRONG DATA" if min(home_played, away_played) >= 8 else "LIMITED DATA" if min(home_played, away_played) >= 4 else "LOW SAMPLE"
        risk = "LOWER MODEL RISK" if min(home_played, away_played) >= 8 and strongest[1] is not None and strongest[1] >= 70 else "CAUTION" if min(home_played, away_played) < 5 or (strongest[1] is not None and strongest[1] < 60) else "MODERATE"
        return dict(base, status="predicted",
            source=", ".join(result.get("data_sources") or []) or "OpenFootball league results",
            home_xg=round(float(result.get("home_xg", 0)), 2),
            away_xg=round(float(result.get("away_xg", 0)), 2),
            probabilities={"home": pct(result.get("home")), "draw": pct(result.get("draw")), "away": pct(result.get("away"))},
            markets=markets, double_chance={k: pct(v) for k,v in dc.items()},
            top_score={"home": top_score[0], "away": top_score[1], "probability": pct(top_score[2])} if top_score else None,
            sample={"home_matches": home_played, "away_matches": away_played,
                    "home_season": home_sample.get("season", "2026-27"),
                    "away_season": away_sample.get("season", "2026-27"),
                    "season_fallback": bool(home_sample.get("data_fallback") or away_sample.get("data_fallback"))},
            strongest_market=strongest[0], strongest_market_probability=strongest[1],
            evidence_quality=quality, risk_flag=risk,
            data_quality="Based on available league-season data; model estimate, not a guarantee"), 0

    # Process independent fixtures concurrently. map() preserves the original
    # kickoff order in the final board while avoiding serial provider waits.
    rows, unavailable = [], 0
    worker_count = min(6, max(1, len(selected_fixtures)))
    if selected_fixtures:
        with ThreadPoolExecutor(max_workers=worker_count) as board_pool:
            for row, missing_count in board_pool.map(analyse_fixture, selected_fixtures):
                rows.append(row)
                unavailable += missing_count

    predicted = [x for x in rows if x.get("status") == "predicted"]
    opportunities = sorted([x for x in predicted if x.get("strongest_market_probability") is not None and x["strongest_market_probability"] >= 65],
                           key=lambda x: x["strongest_market_probability"], reverse=True)[:8]
    # Summary metrics make the analysis board informative without implying certainty.
    avg = {}
    for key in ("Over 1.5", "Over 2.5", "Over 3.5", "BTTS"):
        vals = [x["markets"].get(key) for x in predicted if x["markets"].get(key) is not None]
        avg[key] = round(sum(vals)/len(vals), 1) if vals else None
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(),
        "fixture_count": len(fixtures), "checked_count": len(rows),
        "predicted_count": len(predicted), "insufficient_data_count": unavailable,
        "fixture_sources": fixture_sources, "predictions": rows,
        "best_market_opportunities": opportunities, "market_averages": avg,
        "strong_data_count": sum(1 for x in predicted if x.get("evidence_quality") == "STRONG DATA"),
        "caution_count": sum(1 for x in predicted if x.get("risk_flag") == "CAUTION"),
        "coverage_note": "The board checks supported league feeds across a 14-day fixture window. Predictions require verified team samples; current-season data is preferred, with previous-season fallback clearly labelled.",
        "notice": "Probabilities are statistical model estimates, not guarantees. Evidence quality describes data coverage, not certainty of an outcome."}
    SFAI_BOARD_CACHE.update({"time": now, "payload": payload})
    _sfai_save_board_snapshot(payload, now)
    return payload


# UPDATE 53 — INSTANT GLOBAL BOARD (stale-while-revalidate)
# The page/API returns cached data immediately. A daemon worker refreshes data
# in the background, so cold starts and slow providers never block navigation.
SFAI_BOARD_REFRESH_LOCK = threading.Lock()
SFAI_BOARD_REFRESH_STATE = {"running": False, "last_error": None}


def _sfai_global_board_refresh_worker(force=False, limit=12):
    try:
        _sfai_compute_global_board(force=force, limit=limit)
        SFAI_BOARD_REFRESH_STATE["last_error"] = None
    except Exception as exc:
        SFAI_BOARD_REFRESH_STATE["last_error"] = str(exc)[:180]
    finally:
        with SFAI_BOARD_REFRESH_LOCK:
            SFAI_BOARD_REFRESH_STATE["running"] = False


def sfai_build_global_board(force=False, limit=12):
    """Return instantly; schedule slow fixture/statistics work off-request."""
    now = time.time()
    cached = SFAI_BOARD_CACHE.get("payload")
    age = now - SFAI_BOARD_CACHE.get("time", 0)
    fresh = cached is not None and age < SFAI_BOARD_CACHE_SECONDS

    # Normal visits use fresh cache. Force refresh bypasses freshness but still
    # serves the last known snapshot while the replacement is being calculated.
    should_refresh = force or not fresh
    if should_refresh:
        with SFAI_BOARD_REFRESH_LOCK:
            if not SFAI_BOARD_REFRESH_STATE["running"]:
                SFAI_BOARD_REFRESH_STATE["running"] = True
                worker = threading.Thread(
                    target=_sfai_global_board_refresh_worker,
                    kwargs={"force": bool(force), "limit": max(1, min(int(limit), 12))},
                    daemon=True,
                    name="sfai-global-board-refresh"
                )
                worker.start()

    if cached is not None:
        # Copy top-level fields so request-specific status never mutates cache.
        response = dict(cached)
        response["loading"] = bool(should_refresh and SFAI_BOARD_REFRESH_STATE["running"])
        response["stale"] = bool(age >= SFAI_BOARD_CACHE_SECONDS)
        response["refreshing"] = bool(SFAI_BOARD_REFRESH_STATE["running"])
        return response

    # First-ever visit: return a lightweight valid payload immediately.
    return {
        "generated_at": None, "fixture_count": 0, "checked_count": 0,
        "predicted_count": 0, "insufficient_data_count": 0,
        "fixture_sources": [], "predictions": [], "best_market_opportunities": [],
        "market_averages": {"Over 1.5": None, "Over 2.5": None, "Over 3.5": None, "BTTS": None},
        "strong_data_count": 0, "caution_count": 0,
        "coverage_note": "Global match data is being prepared in the background.",
        "notice": "The board is opening instantly. Verified fixtures and forecasts will appear automatically.",
        "loading": bool(SFAI_BOARD_REFRESH_STATE["running"]), "stale": False,
        "refreshing": bool(SFAI_BOARD_REFRESH_STATE["running"])
    }


@app.route("/smart-board")
def sfai_global_board_page():
    return r'''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#06152b"><title>SFAI Global AI Board</title>
    <style>
    :root{color-scheme:dark}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 50% -8%,#12396d,#030b1b 62%);color:#eef6ff;font-family:Arial,sans-serif;padding:12px 12px 92px}.wrap{max-width:1050px;margin:auto}.head{background:linear-gradient(120deg,#102b4b,#075b78);border:1px solid #1c7892;border-radius:18px;padding:18px;box-shadow:0 10px 30px #00152d}h1{margin:0 0 8px;font-size:24px}.muted{color:#a9bfd2;font-size:12px;line-height:1.5}.back{display:inline-block;color:#7de7ff;text-decoration:none;font-weight:bold;font-size:12px;margin-bottom:12px}.stats,.analysis-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:9px;margin:13px 0}.stat,.match,.op,.analysis{background:#102238;border:1px solid #203d59;border-radius:14px;padding:13px}.stat b{display:block;font-size:23px;color:#43d7ef}.analysis-grid{grid-template-columns:repeat(4,1fr)}.analysis b{display:block;color:#f5ce59;font-size:17px;margin-top:5px}.section{margin-top:19px}.section h2{font-size:17px}.filters{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}.filters input,.filters select{min-width:0;flex:1;background:#091a2b;border:1px solid #315274;border-radius:10px;padding:11px;color:#fff}.btn{background:#11a9c5;color:#001622;border:0;border-radius:10px;padding:11px 15px;font-weight:bold}.match{margin:10px 0}.teams{display:flex;align-items:center;justify-content:space-between;gap:8px;font-weight:bold}.teams span{text-align:center;flex:1;font-size:13px}.teams img{width:25px;height:25px;object-fit:contain;vertical-align:middle;margin-right:5px}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:7px;margin-top:12px}.metric{background:#091a2b;padding:9px 5px;border-radius:9px;text-align:center;font-size:11px;color:#a9bfd2}.metric b{display:block;color:#fff;font-size:15px;margin-top:4px}.gold{color:#f5c65b}.tag{display:inline-block;border-radius:20px;padding:5px 8px;background:#123b63;color:#83e9ff;font-size:10px;font-weight:bold;margin:5px 4px 0 0}.warn{color:#ffd16a}.risk{color:#ffb2a6}.bottom{position:fixed;z-index:5;bottom:0;left:0;right:0;background:#030b1bf5;border-top:1px solid #1765b7;padding:12px;text-align:center}.bottom a{color:#80eaff;text-decoration:none;font-weight:bold;font-size:12px;margin:0 12px}
    @media(max-width:620px){body{padding:9px 9px 85px}.stats{gap:6px}.stat{padding:9px}.stat b{font-size:19px}.analysis-grid{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:repeat(2,1fr)}h1{font-size:21px}.teams span{font-size:11px}}
    </style></head><body><div class="wrap"><a class="back" href="/">← BACK TO SFAI HOME</a><div class="head"><h1>♛ SFAI GLOBAL AI BOARD</h1><div class="muted">14-day global fixtures · Automated match intelligence · Verified-data forecasts</div><p><button class="btn" onclick="loadBoard(true)">↻ Refresh analysis</button></p><div id="stamp" class="muted">Loading global fixtures…</div></div>
    <div class="stats"><div class="stat"><b id="fixtures">—</b><span class="muted">Fixtures found</span></div><div class="stat"><b id="predicted">—</b><span class="muted">AI forecasts</span></div><div class="stat"><b id="missing">—</b><span class="muted">Data incomplete</span></div></div>
    <div class="section"><h2>📊 GLOBAL BOARD ANALYSIS</h2><div class="analysis-grid"><div class="analysis"><span class="muted">Strong data</span><b id="strong">—</b></div><div class="analysis"><span class="muted">Caution flags</span><b id="caution">—</b></div><div class="analysis"><span class="muted">Avg Over 1.5</span><b id="avg15">—</b></div><div class="analysis"><span class="muted">Avg BTTS</span><b id="avgBtts">—</b></div></div><div id="best" class="muted">Analysing verified match samples…</div></div>
    <div class="section"><h2>🌍 GLOBAL MATCH PREDICTIONS</h2><div class="filters"><input id="search" placeholder="Search team or league" oninput="renderMatches()"><select id="league" onchange="renderMatches()"><option value="">All leagues</option></select></div><div id="matches"></div><p><button id="more" class="btn" onclick="showMore()" hidden>LOAD MORE MATCHES</button></p></div><p class="muted" id="notice"></p></div><div class="bottom"><a href="/">⌂ HOME</a><a href="/fixtures">FIXTURES</a><a href="/accuracy">ANALYTICS</a><a href="/profile">PROFILE</a></div>
    <script>let boardRows=[],shown=12;const $=id=>document.getElementById(id);const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    async function loadBoard(force=false){$('stamp').textContent=force?'Refreshing analysis in background…':'Loading latest board snapshot…';try{const r=await fetch('/api/smart-board?limit=12'+(force?'&refresh=1':''),{headers:{'Accept':'application/json'},cache:'no-store',signal:AbortSignal.timeout(15000)});const d=await r.json();if(!r.ok)throw Error(d.error||'Board unavailable');boardRows=d.predictions||[];shown=12;$('fixtures').textContent=d.fixture_count??'—';$('predicted').textContent=d.predicted_count??'—';$('missing').textContent=d.insufficient_data_count??'—';$('strong').textContent=d.strong_data_count??'—';$('caution').textContent=d.caution_count??'—';$('avg15').textContent=d.market_averages['Over 1.5']==null?'—':d.market_averages['Over 1.5']+'%';$('avgBtts').textContent=d.market_averages.BTTS==null?'—':d.market_averages.BTTS+'%';$('stamp').textContent=d.generated_at?'Updated '+new Date(d.generated_at).toLocaleString()+' · Sources: '+(d.fixture_sources||[]).join(', '):(d.loading?'Preparing verified global fixtures…':'Waiting for board data…');$('notice').textContent=d.notice+' '+d.coverage_note;
    const leagues=[...new Set(boardRows.map(x=>x.league).filter(Boolean))].sort();$('league').innerHTML='<option value="">All leagues ('+leagues.length+')</option>'+leagues.map(x=>'<option value="'+esc(x)+'">'+esc(x)+'</option>').join('');
    $('best').innerHTML=(d.best_market_opportunities||[]).map(x=>'<div class="op">'+esc(x.home)+' vs '+esc(x.away)+' · <b class="gold">'+esc(x.strongest_market)+'</b> '+esc(x.strongest_market_probability)+'% <span class="tag">'+esc(x.evidence_quality)+'</span></div>').join('')|| (d.loading?'<div class="muted">Preparing the first verified analysis. This panel will update automatically.</div>':'<div class="muted">No market currently passes the board screening threshold. This is not a recommendation to force a selection.</div>');renderMatches();
      if(d.loading||d.refreshing){setTimeout(()=>loadBoard(false),3000)}
    }catch(e){$('stamp').textContent='Board connection interrupted. Tap Refresh analysis to retry.';$('notice').textContent='The board could not refresh right now. Your other SFAI pages remain available.'}}
    function renderMatches(){const q=$('search').value.toLowerCase(),league=$('league').value;const list=boardRows.filter(x=>(!league||x.league===league)&&(!q||(x.home+' '+x.away+' '+x.league).toLowerCase().includes(q)));const view=list.slice(0,shown);$('matches').innerHTML=view.map(x=>{if(x.status!=='predicted')return '<div class="match"><b>'+esc(x.home)+' vs '+esc(x.away)+'</b><p class="muted">'+esc(x.league)+' · <span class="warn">DATA NEEDED</span> · '+esc(x.message)+'</p></div>';return '<div class="match"><div class="muted">'+esc(x.league)+' · '+esc(x.date||'Kickoff TBC')+'</div><div class="teams"><span>'+(x.home_logo?'<img src="'+esc(x.home_logo)+'">':'')+esc(x.home)+'</span><span class="gold">VS</span><span>'+(x.away_logo?'<img src="'+esc(x.away_logo)+'">':'')+esc(x.away)+'</span></div><div class="grid"><div class="metric">HOME<b>'+x.probabilities.home+'%</b></div><div class="metric">DRAW<b>'+x.probabilities.draw+'%</b></div><div class="metric">AWAY<b>'+x.probabilities.away+'%</b></div><div class="metric">xG<b>'+x.home_xg+' – '+x.away_xg+'</b></div>'+Object.entries(x.markets).map(([k,v])=>'<div class="metric">'+esc(k)+'<b>'+(v==null?'—':v+'%')+'</b></div>').join('')+'</div><p><span class="tag">'+esc(x.evidence_quality)+'</span><span class="tag '+(x.risk_flag==='CAUTION'?'risk':'')+'">'+esc(x.risk_flag)+'</span><span class="tag">Samples '+x.sample.home_matches+'/'+x.sample.away_matches+'</span>'+(x.sample.season_fallback?'<span class="tag warn">PREVIOUS-SEASON DATA</span>':'')+'</p><p class="muted">Best market: '+esc(x.strongest_market||'—')+' '+esc(x.strongest_market_probability??'—')+'% · Double chance 1X '+esc(x.double_chance['1X']??'—')+'% / X2 '+esc(x.double_chance.X2??'—')+'% · Top score '+(x.top_score?esc(x.top_score.home)+'-'+esc(x.top_score.away)+' ('+esc(x.top_score.probability)+'%)':'—')+'</p><p class="muted">Source: '+esc(x.source)+'</p></div>'}).join('')||'<p class="muted">No fixtures match this filter.</p>';$('more').hidden=view.length>=list.length;$('more').textContent='LOAD MORE ('+(list.length-view.length)+')';}
    function showMore(){shown+=12;renderMatches()}loadBoard();setInterval(()=>loadBoard(false),300000);</script></body></html>''' 


@app.route("/api/smart-board")
def sfai_global_board_api():
    force = request.args.get("refresh") == "1"
    try:
        limit = request.args.get("limit", 12, type=int)
        return jsonify(sfai_build_global_board(force=force, limit=max(1, min(limit, 12))))
    except Exception as exc:
        return jsonify({"error": "Global board temporarily unavailable", "detail": str(exc)[:180]}), 503



# ============================================================
# UPDATE 70 — SFAI FOOTBALL DATABASE CORE
# Additive schema: preserves UPDATE 69 H2H/player-image tables and LIVE routes.
# External providers are import sources only; SFAI stores verified records locally.
# ============================================================

SFAI_DB_SCHEMA_VERSION = 1

def sfai_database_core_init():
    """Create/upgrade SFAI-owned football tables without deleting existing data."""
    conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=20)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS sfai_schema_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sfai_competitions (
            competition_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            country TEXT NOT NULL DEFAULT '',
            tier TEXT NOT NULL DEFAULT '',
            source_code TEXT NOT NULL DEFAULT '',
            active INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sfai_teams (
            team_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            normalized_name TEXT NOT NULL,
            country TEXT NOT NULL DEFAULT '',
            founded INTEGER,
            crest_url TEXT NOT NULL DEFAULT '',
            source TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sfai_teams_normalized
            ON sfai_teams(normalized_name);
        CREATE TABLE IF NOT EXISTS sfai_players (
            player_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            normalized_name TEXT NOT NULL,
            team_id TEXT NOT NULL DEFAULT '',
            position TEXT NOT NULL DEFAULT '',
            nationality TEXT NOT NULL DEFAULT '',
            date_of_birth TEXT NOT NULL DEFAULT '',
            photo_url TEXT NOT NULL DEFAULT '',
            photo_source TEXT NOT NULL DEFAULT '',
            photo_license TEXT NOT NULL DEFAULT '',
            source TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sfai_players_team
            ON sfai_players(team_id);
        CREATE TABLE IF NOT EXISTS sfai_fixtures (
            fixture_id TEXT PRIMARY KEY,
            competition_id TEXT NOT NULL DEFAULT '',
            season TEXT NOT NULL DEFAULT '',
            match_date TEXT NOT NULL,
            home_team_id TEXT NOT NULL DEFAULT '',
            away_team_id TEXT NOT NULL DEFAULT '',
            home_name TEXT NOT NULL,
            away_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'SCHEDULED',
            home_goals INTEGER,
            away_goals INTEGER,
            source TEXT NOT NULL DEFAULT '',
            source_ref TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sfai_fixtures_date
            ON sfai_fixtures(match_date);
        CREATE INDEX IF NOT EXISTS idx_sfai_fixtures_comp
            ON sfai_fixtures(competition_id, season, match_date);
        CREATE TABLE IF NOT EXISTS sfai_team_stats (
            team_id TEXT NOT NULL,
            competition_id TEXT NOT NULL DEFAULT '',
            season TEXT NOT NULL DEFAULT '',
            played INTEGER NOT NULL DEFAULT 0,
            wins INTEGER NOT NULL DEFAULT 0,
            draws INTEGER NOT NULL DEFAULT 0,
            losses INTEGER NOT NULL DEFAULT 0,
            goals_for INTEGER NOT NULL DEFAULT 0,
            goals_against INTEGER NOT NULL DEFAULT 0,
            source TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            PRIMARY KEY(team_id, competition_id, season)
        );
        CREATE TABLE IF NOT EXISTS sfai_player_stats (
            player_id TEXT NOT NULL,
            competition_id TEXT NOT NULL DEFAULT '',
            season TEXT NOT NULL DEFAULT '',
            appearances INTEGER NOT NULL DEFAULT 0,
            starts INTEGER NOT NULL DEFAULT 0,
            goals INTEGER NOT NULL DEFAULT 0,
            assists INTEGER NOT NULL DEFAULT 0,
            yellow_cards INTEGER NOT NULL DEFAULT 0,
            red_cards INTEGER NOT NULL DEFAULT 0,
            source TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            PRIMARY KEY(player_id, competition_id, season)
        );
        CREATE TABLE IF NOT EXISTS sfai_data_sources (
            source_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            source_type TEXT NOT NULL DEFAULT 'import',
            base_url TEXT NOT NULL DEFAULT '',
            attribution TEXT NOT NULL DEFAULT '',
            license_note TEXT NOT NULL DEFAULT '',
            enabled INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sfai_sync_runs (
            run_id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id TEXT NOT NULL DEFAULT '',
            entity_type TEXT NOT NULL DEFAULT '',
            started_at TEXT NOT NULL,
            finished_at TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'RUNNING',
            records_seen INTEGER NOT NULL DEFAULT 0,
            records_added INTEGER NOT NULL DEFAULT 0,
            records_updated INTEGER NOT NULL DEFAULT 0,
            records_rejected INTEGER NOT NULL DEFAULT 0,
            message TEXT NOT NULL DEFAULT ''
        );
        """)
        now = datetime.now().isoformat(timespec="seconds")
        conn.execute("""INSERT INTO sfai_schema_meta(key,value,updated_at)
            VALUES('schema_version',?,?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at""",
            (str(SFAI_DB_SCHEMA_VERSION), now))
        conn.execute("""INSERT OR IGNORE INTO sfai_data_sources
            (source_id,name,source_type,base_url,attribution,license_note,enabled,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            ("openfootball", "OpenFootball", "historical_results",
             OPENFOOTBALL_BASE,
             "OpenFootball project; retain source attribution with imported data.",
             "Check the source repository's current license and terms before redistribution.",
             1, now, now))
        conn.commit()
    finally:
        conn.close()


def sfai_database_core_summary():
    """Return real local row counts; never infer missing records."""
    sfai_database_core_init()
    conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=15)
    try:
        counts = {}
        for table in (
            "sfai_competitions", "sfai_teams", "sfai_players", "sfai_fixtures",
            "match_results", "sfai_team_stats", "sfai_player_stats",
            "sfai_data_sources", "sfai_sync_runs"
        ):
            counts[table] = int(conn.execute(
                "SELECT COUNT(*) FROM " + table
            ).fetchone()[0])
        counts["database_file"] = os.path.basename(SFAI_FOOTBALL_DB)
        counts["schema_version"] = SFAI_DB_SCHEMA_VERSION
        return counts
    finally:
        conn.close()


@app.route("/api/sfai/database/status")
@admin_required
def sfai_database_status_api():
    try:
        return jsonify({"ok": True, "database": sfai_database_core_summary()})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)[:180]}), 500


@app.route("/admin/database")
@admin_required
def sfai_database_admin_page():
    try:
        stats = sfai_database_core_summary()
        return render_template_string("""<!doctype html><html><head>
        <meta name='viewport' content='width=device-width,initial-scale=1'>
        <title>SFAI Database</title><style>
        body{background:#071426;color:#eaf4ff;font:15px Arial;padding:20px}
        main{max-width:760px;margin:auto}table{width:100%;border-collapse:collapse;background:#10243d}
        td{padding:12px;border-bottom:1px solid #29415e}td:last-child{color:#54d8ff;text-align:right}
        a{color:#54d8ff}</style></head><body><main><h2>SFAI FOOTBALL DATABASE</h2>
        <p>Local database inventory · verified stored records only</p><table>
        {% for key, value in stats.items() %}<tr><td>{{ key }}</td><td>{{ value }}</td></tr>{% endfor %}
        </table><p><a href='/admin/dashboard'>Back to Admin Dashboard</a></p></main></body></html>""", stats=stats)
    except Exception as exc:
        return "Database status unavailable: " + str(exc)[:180], 500


# Initialize the additive database schema at startup. Existing UPDATE 69 tables/data remain intact.
try:
    sfai_database_core_init()
except Exception as _sfai_db_core_error:
    print("SFAI database core initialization deferred:", str(_sfai_db_core_error)[:180])



# ============================================================
# UPDATE 71 — SFAI AUTOMATIC FOOTBALL DATA COLLECTOR
# Imports completed OpenFootball results into SFAI's own normalized tables.
# Collection is admin-triggered to avoid surprise background traffic on Pydroid.
# ============================================================

SFAI_COLLECTOR_SEASONS = ("2025-26", "2024-25")
SFAI_COLLECTOR_MAX_WORKERS = 3

SFAI_COMPETITION_META = {
    "PL": ("Premier League", "England"), "BL1": ("Bundesliga", "Germany"),
    "PD": ("La Liga", "Spain"), "SA": ("Serie A", "Italy"),
    "FL1": ("Ligue 1", "France"), "ELC": ("Championship", "England"),
    "SAU1": ("Saudi Pro League", "Saudi Arabia"), "SCO1": ("Scottish Premiership", "Scotland"),
    "PPL": ("Primeira Liga", "Portugal"), "TUR1": ("Süper Lig", "Türkiye"),
    "EFL1": ("League One", "England"), "EFL2": ("League Two", "England"),
    "ARG1": ("Primera División", "Argentina"), "BRA1": ("Série A", "Brazil"),
    "NOR1": ("Eliteserien", "Norway"), "SWE1": ("Allsvenskan", "Sweden"),
    "KOR1": ("K League 1", "South Korea"), "JPN1": ("J1 League", "Japan"),
    "ESP2": ("Segunda División", "Spain"), "AUS1": ("A-League", "Australia"),
    "FAC": ("FA Cup", "England"), "EFL_CUP": ("EFL Cup", "England"),
    "EL": ("Europa League", "Europe"), "MEX1": ("Liga MX", "Mexico"),
    "CDR": ("Copa del Rey", "Spain"), "COPPA": ("Coppa Italia", "Italy"),
    "CDF": ("Coupe de France", "France"), "MLS": ("Major League Soccer", "USA")
}

def sfai_collector_sync_archive_to_core():
    """Normalize existing verified archive rows into SFAI's core tables."""
    _sfai_archive_init()
    sfai_database_core_init()
    now = datetime.now().isoformat(timespec="seconds")
    conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=30)
    try:
        source_rows = conn.execute("""
            SELECT competition, season, match_date, home, away,
                   home_goals, away_goals, source
            FROM match_results
            WHERE home_goals >= 0 AND away_goals >= 0
            ORDER BY match_date
        """).fetchall()
        team_cache = {}
        teams_added = fixtures_added = comps_added = 0
        for comp_code, season, match_date, home, away, hg, ag, source_name in source_rows:
            comp_name, country = SFAI_COMPETITION_META.get(
                str(comp_code), (str(comp_code), "")
            )
            conn.execute("""
                INSERT INTO sfai_competitions
                (competition_id,name,country,source_code,active,updated_at)
                VALUES(?,?,?,?,1,?)
                ON CONFLICT(competition_id) DO UPDATE SET
                    name=excluded.name,country=excluded.country,
                    source_code=excluded.source_code,updated_at=excluded.updated_at
            """, (str(comp_code), comp_name, country, str(comp_code), now))
            comps_added += int(conn.execute("SELECT changes()").fetchone()[0] > 0)

            ids = []
            for team_name in (home, away):
                normalized = normalize_team_name(team_name)
                if not normalized:
                    ids.append("")
                    continue
                team_id = "of:" + normalized
                if team_id not in team_cache:
                    conn.execute("""
                        INSERT INTO sfai_teams
                        (team_id,name,normalized_name,country,source,updated_at)
                        VALUES(?,?,?,?,?,?)
                        ON CONFLICT(team_id) DO UPDATE SET
                            name=excluded.name,normalized_name=excluded.normalized_name,
                            source=excluded.source,updated_at=excluded.updated_at
                    """, (team_id, str(team_name), normalized, country, "OpenFootball", now))
                    team_cache[team_id] = True
                    teams_added += int(conn.execute("SELECT changes()").fetchone()[0] > 0)
                ids.append(team_id)

            fixture_id = "of:" + str(uuid.uuid5(
                uuid.NAMESPACE_URL,
                "|".join(map(str, (comp_code, season, match_date, home, away)))
            ))
            conn.execute("""
                INSERT INTO sfai_fixtures
                (fixture_id,competition_id,season,match_date,home_team_id,away_team_id,
                 home_name,away_name,status,home_goals,away_goals,source,source_ref,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(fixture_id) DO UPDATE SET
                    home_goals=excluded.home_goals,away_goals=excluded.away_goals,
                    status='FINISHED',source=excluded.source,updated_at=excluded.updated_at
            """, (fixture_id, str(comp_code), str(season), str(match_date),
                  ids[0], ids[1], str(home), str(away), "FINISHED",
                  int(hg), int(ag), str(source_name), fixture_id, now))
            fixtures_added += int(conn.execute("SELECT changes()").fetchone()[0] > 0)

        conn.commit()
        return {
            "archive_rows_seen": len(source_rows),
            "teams_inserted_or_updated": teams_added,
            "fixtures_inserted_or_updated": fixtures_added,
            "competitions_inserted_or_updated": comps_added
        }
    finally:
        conn.close()


def sfai_collector_run(seasons=None):
    """Fetch a bounded set of public season files, then sync them locally."""
    sfai_database_core_init()
    _sfai_archive_init()
    seasons = tuple(seasons or SFAI_COLLECTOR_SEASONS)
    tasks = [
        (league, season)
        for league in sorted(set(OPENFOOTBALL_COMPETITIONS.values()))
        for season in seasons
    ]
    now = datetime.now().isoformat(timespec="seconds")
    conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=20)
    try:
        cur = conn.execute("""
            INSERT INTO sfai_sync_runs(source_id,entity_type,started_at,status,message)
            VALUES('openfootball','match_results',?,'RUNNING',?)
        """, (now, "Seasons: " + ", ".join(seasons)))
        run_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()

    added_total = 0
    completed = failed = 0
    errors = []
    try:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        with ThreadPoolExecutor(max_workers=SFAI_COLLECTOR_MAX_WORKERS) as pool:
            futures = {
                pool.submit(_sfai_archive_import_openfootball, league, season, True): (league, season)
                for league, season in tasks
            }
            for future in as_completed(futures):
                league, season = futures[future]
                try:
                    added_total += int(future.result() or 0)
                    completed += 1
                except Exception as exc:
                    failed += 1
                    if len(errors) < 8:
                        errors.append(league + "/" + season + ": " + str(exc)[:120])

        sync_stats = sfai_collector_sync_archive_to_core()
        finish = datetime.now().isoformat(timespec="seconds")
        conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=20)
        try:
            conn.execute("""
                UPDATE sfai_sync_runs SET finished_at=?,status=?,records_seen=?,
                    records_added=?,records_rejected=?,message=? WHERE run_id=?
            """, (finish, "COMPLETED" if failed == 0 else "PARTIAL",
                  sync_stats["archive_rows_seen"], added_total, failed,
                  json.dumps({"season_files_ok": completed, "season_files_failed": failed,
                              "sync": sync_stats, "errors": errors}, ensure_ascii=False),
                  run_id))
            conn.commit()
        finally:
            conn.close()
        return {"ok": True, "season_files_total": len(tasks),
                "season_files_ok": completed, "season_files_failed": failed,
                "new_archive_rows": added_total, **sync_stats, "errors": errors}
    except Exception as exc:
        conn = sqlite3.connect(SFAI_FOOTBALL_DB, timeout=20)
        try:
            conn.execute("""UPDATE sfai_sync_runs SET finished_at=?,status='FAILED',
                message=? WHERE run_id=?""",
                (datetime.now().isoformat(timespec="seconds"), str(exc)[:500], run_id))
            conn.commit()
        finally:
            conn.close()
        raise


@app.route("/admin/database/collect", methods=["GET", "POST"])
@admin_required
def sfai_database_collect_page():
    if request.method == "POST":
        try:
            result = sfai_collector_run()
            return jsonify(result)
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)[:240]}), 500
    return Response("""<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>SFAI Data Collector</title><style>
    body{background:#071426;color:#eaf4ff;font:15px Arial;padding:20px}main{max-width:720px;margin:auto}
    button{background:#13bce5;color:#04111e;border:0;border-radius:9px;padding:14px 18px;font-weight:bold}
    pre{white-space:pre-wrap;background:#10243d;padding:14px;border-radius:9px}
    a{color:#54d8ff}</style></head><body><main><h2>SFAI AUTOMATIC DATA COLLECTOR</h2>
    <p>Imports completed match results from the configured OpenFootball competition feeds
    into SFAI's local SQLite archive and normalized database. This first run covers the
    2024-25 and 2025-26 season files. It may take several minutes depending on network speed.</p>
    <button id="run">START DATA COLLECTION</button><pre id="result">Ready. Existing records are preserved.</pre>
    <p><a href="/admin/database">Database inventory</a> · <a href="/admin/dashboard">Admin dashboard</a></p>
    <script>
    document.getElementById('run').onclick=async function(){
      const b=this, out=document.getElementById('result'); b.disabled=true;
      b.textContent='COLLECTING...'; out.textContent='Please keep this page open while SFAI imports the season files.';
      try{const r=await fetch('/admin/database/collect',{method:'POST'});
      const d=await r.json(); out.textContent=JSON.stringify(d,null,2);
      b.textContent=d.ok?'COLLECTION FINISHED':'COLLECTION ERROR';}
      catch(e){out.textContent='Request failed: '+e; b.textContent='RETRY COLLECTION';}
      b.disabled=false;
    };
    </script></main></body></html>""", mimetype="text/html")



# ============================================================
# APPLICATION START
# ============================================================

init_analytics()

# Warm the Global Board during server startup, not when the first visitor opens it.
# A saved snapshot is served immediately; a refresh runs in a daemon worker.
try:
    sfai_build_global_board(force=False, limit=12)
except Exception as _board_warm_error:
    print("SFAI Global Board warm-up deferred:", str(_board_warm_error)[:160])

if __name__ == "__main__":

    port = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False
    )

# UPDATE 45 NOTES: 14-day upcoming fixture horizon; current-season-first team samples with explicit previous-season fallback.

# UPDATE 52 NOTES: Integrates live Global AI Board snapshot into the home dashboard; preserves standalone board and API.
# UPDATE 54 NOTES: Persistent board snapshot + server-start background warm-up reduce repeat cold-board waits.

# UPDATE 53 NOTES: Global Board now responds instantly using stale-while-revalidate background refresh.
