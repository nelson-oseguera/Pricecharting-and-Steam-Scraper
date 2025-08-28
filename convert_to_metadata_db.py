import sqlite3
import csv
import os

csv_file = "game_metadata.csv"
output_db = "metadata.db"

# Use most recent dated folder if needed
for folder in sorted(os.listdir(), reverse=True):
    if os.path.isdir(folder) and os.path.exists(os.path.join(folder, csv_file)):
        csv_file = os.path.join(folder, csv_file)
        break

if not os.path.exists(csv_file):
    print(f"❌ CSV file not found: {csv_file}")
    exit()

# Create SQLite database
conn = sqlite3.connect(output_db)
c = conn.cursor()

# Create table
c.execute('''
CREATE TABLE IF NOT EXISTS metadata (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT,
    platform TEXT,
    imageUrl TEXT,
    upc TEXT,
    date TEXT
)
''')

# Read and insert CSV data
with open(csv_file, newline='', encoding='utf-8') as file:
    reader = csv.DictReader(file)
    for row in reader:
        c.execute('''
            INSERT INTO metadata (title, platform, imageUrl, upc, date)
            VALUES (?, ?, ?, ?, ?)''',
            (row['game'], row['console'], row['image_url'], row['upc'], row['date(D/M/Y)'])
        )

conn.commit()
conn.close()
print(f"✅ Successfully created {output_db} from {csv_file}")
