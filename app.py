
import os
import time
import hashlib
import threading
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template, jsonify

app = Flask(__name__)

SOURCE_URL = "https://vysledky.kolky.sk/league/detail/354/Interliga"
INTERVAL = 15

state = {
    "status": "Čekám na první kontrolu",
    "checked_at": None,
    "error": None,
    "matches": [],
    "fingerprint": None
}

lock = threading.Lock()


def read_results():
    response = requests.get(
        SOURCE_URL,
        timeout=15,
        headers={"User-Agent": "LiveInterligaMonitor/1.0"}
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    tables = []

    for number, table in enumerate(soup.find_all("table"), 1):
        headers = [
            cell.get_text(" ", strip=True)
            for cell in table.find_all("th")
        ]

        rows = []
        for tr in table.find_all("tr"):
            cells = [
                cell.get_text(" ", strip=True)
                for cell in tr.find_all(["td", "th"])
            ]
            if cells:
                rows.append(cells)

        if rows:
            tables.append({
                "title": f"Tabulka {number}",
                "headers": headers,
                "rows": rows
            })

    if not tables:
        tables.append({
            "title": "Výsledkový servis",
            "headers": [],
            "rows": [[
                "Stránka byla načtena, ale tabulky utkání nebyly rozpoznány."
            ]]
        })

    return response.content, tables


def monitor():
    while True:
        try:
            content, matches = read_results()
            fingerprint = hashlib.sha256(content).hexdigest()

            with lock:
                state["status"] = "Připojeno ke zdroji"
                state["checked_at"] = datetime.now().astimezone().strftime(
                    "%d.%m.%Y %H:%M:%S"
                )
                state["error"] = None
                state["matches"] = matches
                state["fingerprint"] = fingerprint

        except Exception as error:
            with lock:
                state["status"] = "Zdroj není dostupný"
                state["checked_at"] = datetime.now().astimezone().strftime(
                    "%d.%m.%Y %H:%M:%S"
                )
                state["error"] = str(error)

        time.sleep(INTERVAL)


threading.Thread(target=monitor, daemon=True).start()


@app.route("/")
def home():
    return render_template("index.html", source=SOURCE_URL)


@app.route("/api/status")
def status():
    with lock:
        return jsonify({
            "status": state["status"],
            "checked_at": state["checked_at"],
            "error": state["error"],
            "matches": state["matches"],
            "interval": INTERVAL,
            "source": SOURCE_URL
        })


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8080))
  )
  
