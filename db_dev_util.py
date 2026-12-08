import sqlite3

DB_PATH = "q1_api/app/app.db"

def print_database(db_path = DB_PATH):
    # Make sure this path matches where your app.db file is located
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    print("--- CASES TABLE ---")
    cursor.execute("SELECT * FROM cases;")
    for row in cursor.fetchall():
        print(row)

    print("\n--- BATCHES TABLE ---")
    cursor.execute("SELECT * FROM batches;")
    for row in cursor.fetchall():
        print(row)

    conn.close()

def clear_database(db_path = DB_PATH):
    if not input("Are you sure? Enter \"DELETE DB\" to confirm: ") == "DELETE DB":
        return
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        cursor.execute("DELETE FROM cases;")
        cursor.execute("DELETE FROM batches;")

        # cursor.execute("DELETE FROM sqlite_sequence WHERE name='cases';")
        # cursor.execute("DELETE FROM sqlite_sequence WHERE name='batches';")

        conn.commit()
        conn.close()
        print("Database cleared successfully!")

    except sqlite3.OperationalError as e:
        print(f"Error clearing database: {e}")

# clear_database()
print_database()