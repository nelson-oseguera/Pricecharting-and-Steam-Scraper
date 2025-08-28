import requests
import sqlite3
import time
import json
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

DB_PATH = "metadata.db"
CACHE_PATH = "steam_games_cache.json"
SKIPPED_LOG = "skipped_apps.log"
NUM_WORKERS = 10


def get_steam_applist():
    url = "https://api.steampowered.com/ISteamApps/GetAppList/v2/"
    resp = requests.get(url)
    apps = resp.json().get("applist", {}).get("apps", [])
    return apps


def fetch_game_details(app):
    appid = app["appid"]
    title = app["name"]
    if not title:
        return None

    details_url = f"https://store.steampowered.com/api/appdetails?appids={appid}"
    for attempt in range(3):
        try:
            resp = requests.get(details_url, timeout=10)

            # Check for non-JSON responses
            content_type = resp.headers.get("Content-Type", "")
            if not content_type.startswith("application/json"):
                raise ValueError("Non-JSON response received")

            # Attempt to parse JSON
            data = resp.json().get(str(appid), {})
            if not data.get("success"):
                log_skip(f"[{appid}] - API unsuccessful")
                return None

            info = data.get("data", {})
            type_val = info.get("type", "missing")

            if type_val != "game":
                log_skip(f"[{appid}] - Not a game (type: {type_val}) - Title: {title}")
                return None

            image_url = info.get("header_image", "N/A")
            return {
                "title": title,
                "console": "Steam (PC)",
                "image_url": image_url,
                "upc": "",
                "date": datetime.now().strftime("%d/%m/%Y")
            }

        except Exception as e:
            if attempt == 2:
                log_skip(f"[{appid}] - Failed after 3 attempts: {str(e)}")
            time.sleep(2 ** attempt)  # exponential backoff
            continue

    return None


def log_skip(message):
    with open(SKIPPED_LOG, "a", encoding="utf-8") as f:
        f.write(message + "\n")


def save_cache(games):
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(games, f, indent=2)


def load_cache():
    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def insert_into_db(games, db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS games (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            console TEXT,
            image_url TEXT,
            upc TEXT,
            date TEXT
        )
    ''')
    inserted = 0
    for game in games:
        cursor.execute('SELECT 1 FROM games WHERE title = ? AND console = ?', (game['title'], game['console']))
        if cursor.fetchone():
            continue
        cursor.execute('''
            INSERT INTO games (title, console, image_url, upc, date)
            VALUES (?, ?, ?, ?, ?)
        ''', (game['title'], game['console'], game['image_url'], game['upc'], game['date']))
        inserted += 1
    conn.commit()
    conn.close()
    return inserted


def main():
    print("Fetching full Steam app list...")
    apps = get_steam_applist()

    print(f"Total apps found: {len(apps)}")
    existing_games = load_cache()
    existing_titles = set((g['title'], g['console']) for g in existing_games)

    new_games = []
    with ThreadPoolExecutor(max_workers=NUM_WORKERS) as executor:
        futures = {executor.submit(fetch_game_details, app): app for app in apps}
        for i, future in enumerate(as_completed(futures), 1):
            result = future.result()
            if result and (result['title'], result['console']) not in existing_titles:
                new_games.append(result)
                existing_titles.add((result['title'], result['console']))
            if i % 100 == 0:
                print(f"Processed {i} apps - {len(new_games)} new games so far...")
                save_cache(existing_games + new_games)

    all_games = existing_games + new_games
    save_cache(all_games)
    inserted = insert_into_db(new_games, DB_PATH)
    print(f"\n✅ Done! {inserted} new games inserted into metadata.db.")


if __name__ == "__main__":
    main()
