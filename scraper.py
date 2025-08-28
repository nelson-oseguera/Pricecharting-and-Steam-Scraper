import time
import re
import csv
import os
import json
import sqlite3
import concurrent.futures
from videogame import VideoGame
from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from bs4 import BeautifulSoup
from datetime import datetime

# All consoles including previously problematic ones
CONSOLES = ["sega-pico", "atari-400", "neo-geo-mvs", "neo-geo-aes", "neo-geo-cd", "neo-geo-pocket-color"]
    #"amiibo", "skylanders", "disney-infinity", "lego-dimensions", "starlink"]
    #"xbox-series-x", "super-nintendo", "nes", "nintendo-64", "gamecube", "wii", "wii-u", "nintendo-switch", "gameboy",
    #"gameboy-advance", "nintendo-ds", "virtual-boy", "game-&-watch", "playstation", "playstation-2", "playstation-3",
    #"playstation-4", "playstation-5", "sega-master-system", "sega-genesis", "sega-32x", "sega-saturn",
    #"sega-dreamcast", "sega-game-gear", "xbox", "xbox-360", "xbox-one", "atari-2600", "atari-5200",
    #"psp", "nintendo-3ds", "atari-7800", "jaguar", "sega-cd", "sega-nomad", "gameboy-color", "playstation-vita", "atari-lynx",
    #"strategy-guide", "nintendo-power"]

CONSOLE_NAME_MAP = {
    "nes": "NES", "super-nintendo": "Super Nintendo", "nintendo-64": "Nintendo 64",
    "gameboy": "GameBoy", "gameboy-color": "GameBoy Color", "gameboy-advance": "GameBoy Advance",
    "gamecube": "Gamecube", "nintendo-ds": "Nintendo DS", "nintendo-3ds": "Nintendo 3DS",
    "wii": "Wii", "wii-u": "Wii U", "nintendo-switch": "Nintendo Switch",
    "playstation": "Playstation", "playstation-2": "Playstation 2", "playstation-3": "Playstation 3",
    "playstation-4": "Playstation 4", "playstation-5": "Playstation 5", "psp": "PSP",
    "playstation-vita": "Playstation Vita", "xbox": "Xbox", "xbox-360": "Xbox 360",
    "xbox-one": "Xbox One", "xbox-series-x": "Xbox Series X", "sega-32x": "Sega 32X",
    "sega-genesis": "Sega Genesis", "sega-master-system": "Sega Master System", "sega-dreamcast": "Sega Dreamcast",
    "sega-saturn": "Sega Saturn", "sega-game-gear": "Sega Game Gear", "atari-2600": "Atari 2600",
    "atari-5200": "Atari 5200", "atari-7800": "Atari 7800", "jaguar": "Jaguar", "sega-cd": "Sega CD",
    "atari-lynx": "Atari Lynx", "sega-nomad": "Sega Nomad", "strategy-guide": "Strategy Guide", "nintendo-power": "Nintendo Power",
    "amiibo": "Amiibo", "skylanders": "Skylanders", "disney-infinity": "Disney Infinity", "lego-dimensions": "Lego Dimensions", "starlink": "Starlink",
    "sega-pico": "Sega Pico", "atari-400": "Atari 400/800", "neo-geo-mvs": "Neo Geo MVS", "neo-geo-aes": "Neo Geo AES", "neo-geo-cd": "Neo Geo CD", "neo-geo-pocket-color": "Neo Geo Pocket Color"
}

def get_headless_browser():
    options = Options()
    options.headless = True
    browser = webdriver.Firefox(options=options)
    browser.set_page_load_timeout(30)
    return browser

def gameCsv(games):
    dt = datetime.now().strftime("%d.%m.%Y_%H.%M.%S")
    folder = f"scrape_{dt}"
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "game_metadata.csv"), 'w', newline='', encoding='utf-8') as csv_file:
        fieldnames = ['game', 'console', 'image_url', 'upc', 'date(D/M/Y)']
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        for g in games:
            clean_console = CONSOLE_NAME_MAP.get(g.getConsole(), g.getConsole().replace('-', ' ').title())
            writer.writerow({
                'game': g.getTitle(),
                'console': clean_console,
                'image_url': g.getImageUrl(),
                'upc': f'="{g.getUpc()}"',
                'date(D/M/Y)': dt.split('_')[0].replace('.', '/')
            })

def gameJson(games):
    dt = datetime.now().strftime("%d.%m.%Y_%H.%M.%S")
    folder = f"scrape_{dt}"
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "game_metadata.json"), 'w', encoding='utf-8') as f:
        json.dump([{
            'game': g.getTitle(),
            'console': CONSOLE_NAME_MAP.get(g.getConsole(), g.getConsole().replace('-', ' ').title()),
            'image_url': g.getImageUrl(),
            'upc': g.getUpc(),
            'date': dt.split('_')[0].replace('.', '/')
        } for g in games], f, indent=2)

def insert_into_db(games, db_path="metadata.db"):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    inserted = 0
    for game in games:
        cursor.execute('SELECT 1 FROM games WHERE title = ? AND console = ?', (game.getTitle(), game.getConsole()))
        if cursor.fetchone():
            continue
        cursor.execute('''
            INSERT INTO games (title, console, image_url, upc, date)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            game.getTitle(),
            game.getConsole(),
            game.getImageUrl(),
            game.getUpc(),
            datetime.now().strftime("%d/%m/%Y")
        ))
        inserted += 1
    conn.commit()
    conn.close()
    print(f"\u2705 {inserted} new games inserted into metadata.db")

def scrollBottom(console):
    browser = get_headless_browser()
    try:
        url = f'https://www.pricecharting.com/console/{console}'
        browser.get(url)
        SCROLL_PAUSE_TIME = 1
        prevHeight = browser.execute_script("return document.body.scrollHeight")
        atBottom = False
        while True:
            time.sleep(SCROLL_PAUSE_TIME)
            browser.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            currHeight = browser.execute_script("return document.body.scrollHeight")
            if prevHeight == currHeight:
                if atBottom:
                    break
                atBottom = True
            else:
                atBottom = False
            prevHeight = currHeight
        return browser
    except Exception as e:
        browser.quit()
        raise e

def scrapeVals(console, browser):
    games = []
    detail_browser = get_headless_browser()
    try:
        soup = BeautifulSoup(browser.page_source, 'html.parser')
        browser.quit()
        for row in soup.select('tr[id*="product-"]'):
            try:
                title_tag = row.select_one('td.title a')
                if not title_tag:
                    continue
                title = title_tag.text.strip()
                game_url = "https://www.pricecharting.com" + title_tag['href']

                for attempt in range(3):
                    try:
                        detail_browser.get(game_url)
                        time.sleep(1)
                        break
                    except Exception:
                        time.sleep(1)

                detail_soup = BeautifulSoup(detail_browser.page_source, 'html.parser')
                image_tag = detail_soup.select_one('img.js-show-dialog')
                image_url = image_tag["src"] if image_tag and 'src' in image_tag.attrs else "N/A"

                upc = ""
                upc_label = detail_soup.find("td", class_="title", string="UPC:")
                if upc_label:
                    upc_val = upc_label.find_next_sibling("td", class_="details")
                    if upc_val:
                        upc = upc_val.text.strip()

                games.append(VideoGame(title, console, image_url, upc))
            except Exception as e:
                print(f"Error scraping game detail on {console}: {e}")
    except Exception as e:
        print(f"Error parsing list page for {console}: {e}")
    finally:
        detail_browser.quit()
    return games

def pullVals(console, retries=1):
    print(f'Pulling values for {console}...')
    for attempt in range(retries + 1):
        try:
            browser = scrollBottom(console)
            return scrapeVals(console, browser)
        except Exception as e:
            print(f"Attempt {attempt+1} failed for {console}: {e}")
            time.sleep(2)
    print(f"Skipping {console} after {retries + 1} failed attempts.")
    return []

def main():
    allGames = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futureGames = {executor.submit(pullVals, console, 1): console for console in CONSOLES}
        for future in concurrent.futures.as_completed(futureGames):
            scrapedConsole = futureGames[future]
            try:
                consoleGames = future.result()
                allGames.extend(consoleGames)
                print(f'{scrapedConsole} successfully scraped. {len(consoleGames)} games found.\n')
            except Exception as exc:
                print(f'{scrapedConsole} generated an exception: {exc}')
    gameCsv(allGames)
    gameJson(allGames)
    insert_into_db(allGames)

if __name__ == "__main__":
    print('Scraping values from pricecharting.com...\n')
    main()
    print('\nFinished scraping all values.')
