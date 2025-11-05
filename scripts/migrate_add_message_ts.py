#!/usr/bin/env python3
"""Migration script to add message_ts column to standup_responses table.

This migration adds support for editing standup messages instead of creating duplicates.

Run this script after updating to the version with edit support:
    python scripts/migrate_add_message_ts.py
"""

import sqlite3
import os
from pathlib import Path


def migrate():
    """Add message_ts column to standup_responses table."""
    # Get database path from environment or use default
    data_dir = os.getenv("DATA_DIR", "./data")
    db_name = os.getenv("DATABASE_NAME", "standup.db")
    db_path = Path(data_dir) / db_name

    if not db_path.exists():
        print(f"❌ Database not found at {db_path}")
        print("   Run the bot first to create the database, then run this migration.")
        return

    print(f"📂 Migrating database at {db_path}")

    # Connect to database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Check if column already exists
        cursor.execute("PRAGMA table_info(standup_responses)")
        columns = [row[1] for row in cursor.fetchall()]

        if "message_ts" in columns:
            print("✅ Column 'message_ts' already exists. No migration needed.")
            return

        # Add the column
        print("🔧 Adding 'message_ts' column to standup_responses table...")
        cursor.execute(
            """
            ALTER TABLE standup_responses
            ADD COLUMN message_ts TEXT NULL
            """
        )

        conn.commit()
        print("✅ Migration completed successfully!")
        print()
        print("ℹ️  Note: Existing standup responses won't have message_ts values.")
        print("   Users can still edit them, but the first edit will create a new message.")
        print("   Subsequent edits will update the message properly.")

    except Exception as e:
        print(f"❌ Migration failed: {e}")
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    migrate()
