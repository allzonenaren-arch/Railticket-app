"""
Tamil Radio & Songs - a small Flask website.

Run:
    pip install -r requirements.txt
    python app.py
Then open http://127.0.0.1:5000

Data sources
- Radio stations : Radio Browser (community directory of live streams, no key needed)
- Online songs   : Apple iTunes Search API (30-second official previews, no key needed)
- Your own music : drop .mp3 / .m4a / .ogg files you have the rights to play into static/music/
- Extra stations : add entries to custom_stations.json
"""
import json
import time
from pathlib import Path

import requests
from flask import Flask, jsonify, render_template, request

BASE = Path(__file__).parent
app = Flask(__name__)

RADIO_MIRRORS = [
    "https://de1.api.radio-browser.info",
    "https://nl1.api.radio-browser.info",
    "https://at1.api.radio-browser.info",
]
HEADERS = {"User-Agent": "TamilRadioSite/1.0"}
_cache = {"stations": None, "time": 0}
CACHE_SECONDS = 600


def load_custom_stations():
    path = BASE / "custom_stations.json"
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [
        {
            "id": f"custom-{i}",
            "name": s.get("name", "Custom station"),
            "url": s["url"],
            "tags": s.get("tags", ""),
            "city": s.get("city", ""),
            "favicon": "",
            "bitrate": 0,
        }
        for i, s in enumerate(items)
        if s.get("url") and "example.com" not in s["url"]
    ]


def fetch_radio_browser():
    params = {
        "language": "tamil",
        "hidebroken": "true",
        "order": "clickcount",
        "reverse": "true",
        "limit": 80,
    }
    last_error = None
    for host in RADIO_MIRRORS:
        try:
            r = requests.get(f"{host}/json/stations/search", params=params,
                             headers=HEADERS, timeout=8)
            r.raise_for_status()
            stations, seen = [], set()
            for s in r.json():
                url = s.get("url_resolved") or s.get("url")
                name = (s.get("name") or "").strip()
                if not url or not name or url in seen:
                    continue
                seen.add(url)
                stations.append({
                    "id": s.get("stationuuid"),
                    "name": name,
                    "url": url,
                    "tags": s.get("tags", ""),
                    "city": s.get("state") or s.get("country", ""),
                    "favicon": s.get("favicon", ""),
                    "bitrate": s.get("bitrate", 0),
                })
            return stations
        except requests.RequestException as exc:
            last_error = exc
    raise last_error


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/stations")
def stations():
    now = time.time()
    if _cache["stations"] is None or now - _cache["time"] > CACHE_SECONDS:
        try:
            _cache["stations"] = fetch_radio_browser()
            _cache["time"] = now
        except requests.RequestException:
            if _cache["stations"] is None:
                _cache["stations"] = []
    data = load_custom_stations() + _cache["stations"]
    if not data:
        return jsonify({"error": "Could not load stations. Check your internet connection."}), 502
    return jsonify(data)


@app.route("/api/songs")
def songs():
    q = request.args.get("q", "").strip() or "tamil hits"
    try:
        r = requests.get(
            "https://itunes.apple.com/search",
            params={"term": q, "country": "IN", "media": "music",
                    "entity": "song", "limit": 40},
            headers=HEADERS, timeout=8,
        )
        r.raise_for_status()
    except requests.RequestException:
        return jsonify({"error": "Song search is not available right now. Please check after sometime."}), 502
    results = [
        {
            "id": t["trackId"],
            "title": t.get("trackName", ""),
            "artist": t.get("artistName", ""),
            "album": t.get("collectionName", ""),
            "art": (t.get("artworkUrl100") or "").replace("100x100", "300x300"),
            "url": t["previewUrl"],
        }
        for t in r.json().get("results", []) if t.get("previewUrl")
    ]
    return jsonify(results)


@app.route("/api/library")
def library():
    folder = BASE / "static" / "music"
    exts = {".mp3", ".m4a", ".ogg", ".wav", ".aac"}
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in exts)
    return jsonify([
        {"id": f"local-{i}", "title": p.stem.replace("_", " "), "artist": "My library",
         "album": "", "art": "", "url": f"/static/music/{p.name}"}
        for i, p in enumerate(files)
    ])


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
