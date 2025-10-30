"""Database initialization script."""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.database import init_db
from src.utils.logger import get_logger

logger = get_logger(__name__)


def main():
    """Initialize database tables."""
    logger.info("Initializing database...")

    try:
        init_db()
        logger.info("Database initialized successfully!")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
