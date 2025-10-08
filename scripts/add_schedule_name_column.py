#!/usr/bin/env python3
"""
Migration script to add 'name' column to standup_schedules table.
This script adds the column as nullable first, populates default values,
then makes it NOT NULL.
"""
import sys
import os

# Add parent directory to path to import config
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sqlite3
import config

def migrate():
    """Add name column to standup_schedules table."""
    db_path = config.DATABASE_URL.replace("sqlite:///", "")

    print(f"Migrating database: {db_path}")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Check if column already exists
        cursor.execute("PRAGMA table_info(standup_schedules)")
        columns = [row[1] for row in cursor.fetchall()]

        if 'name' in columns:
            print("✓ Column 'name' already exists. No migration needed.")
            return

        print("Adding 'name' column to standup_schedules...")

        # Step 1: Add column as nullable
        cursor.execute("ALTER TABLE standup_schedules ADD COLUMN name TEXT")

        # Step 2: Populate with default values based on schedule ID
        cursor.execute("""
            UPDATE standup_schedules
            SET name = 'Schedule #' || id
            WHERE name IS NULL
        """)

        rows_updated = cursor.rowcount
        print(f"✓ Updated {rows_updated} existing schedules with default names")

        # Note: SQLite doesn't support adding NOT NULL constraint to existing column
        # The schema definition will enforce NOT NULL for new records

        conn.commit()
        print("✓ Migration completed successfully!")

    except Exception as e:
        conn.rollback()
        print(f"✗ Migration failed: {e}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
