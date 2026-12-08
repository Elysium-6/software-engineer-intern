import sqlite3

DB_PATH = "q1_api/app.db"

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

    print("\n--- EXPORT TABLE ---")
    cursor.execute("SELECT * FROM exports;")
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
        cursor.execute("DELETE FROM exports")

        # cursor.execute("DELETE FROM sqlite_sequence WHERE name='cases';")
        # cursor.execute("DELETE FROM sqlite_sequence WHERE name='batches';")

        conn.commit()
        conn.close()
        print("Database cleared successfully!")

    except sqlite3.OperationalError as e:
        print(f"Error clearing database: {e}")


def force_stage2_approved(batch_id: str, limit: int = 5):
    """
    Forces a specified number of pending cases in a batch to 'stage2_approved'.
    Useful for testing the export endpoint without manually reviewing cases.
    """
    conn = sqlite3.connect(DB_PATH)  # Make sure DB_PATH points to your q1_api/app.db
    cursor = conn.cursor()

    # Update the status of a subset of cases
    cursor.execute("""
        UPDATE cases 
        SET status = 'stage2_approved' 
        WHERE id IN (
            SELECT id FROM cases 
            WHERE batch_id = ? AND status IN ('pending', 'ocr_done') 
            LIMIT ?
        )
    """, (batch_id, limit))

    updated_count = cursor.rowcount
    conn.commit()
    conn.close()

# clear_database()
# force_stage2_approved("1698974e-2598-461a-80e1-4fa90167fb6b")
print_database()