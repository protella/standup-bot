#!/usr/bin/env python3
"""
Database initialization script.
Run this to create the database schema.
"""
import sys
from pathlib import Path

# Add parent directory to path to import modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.database import init_db, engine
from models.schemas import Base
import config


def main():
    """Initialize the database."""
    print(f"Initializing database at: {config.DATABASE_URL}")
    print(f"Data directory: {config.DATA_DIR}")

    # Ensure data directory exists
    Path(config.DATA_DIR).mkdir(parents=True, exist_ok=True)

    # Create all tables
    try:
        init_db()
        print("✓ Database initialized successfully!")

        # Print table information
        print("\nCreated tables:")
        for table_name in Base.metadata.tables.keys():
            print(f"  - {table_name}")

    except Exception as e:
        print(f"✗ Error initializing database: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
