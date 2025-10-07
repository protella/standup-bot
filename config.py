"""
Configuration module for loading environment variables.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Slack Configuration
SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")
SLACK_SIGNING_SECRET = os.getenv("SLACK_SIGNING_SECRET")
SLACK_APP_TOKEN = os.getenv("SLACK_APP_TOKEN")

# Server Configuration
PORT = int(os.getenv("PORT", "3000"))
HOST = os.getenv("HOST", "0.0.0.0")

# Database Configuration
DATA_DIR = os.getenv("DATA_DIR", "./data")
DATABASE_NAME = os.getenv("DATABASE_NAME", "standup.db")

# Create data directory if it doesn't exist
Path(DATA_DIR).mkdir(parents=True, exist_ok=True)

# Construct database URL
DATABASE_URL = f"sqlite:///{DATA_DIR}/{DATABASE_NAME}"

# Timezone Configuration
DEFAULT_TIMEZONE = os.getenv("DEFAULT_TIMEZONE", "America/New_York")
WORKDAY_START_TIME = os.getenv("WORKDAY_START_TIME", "09:00")


def validate_config():
    """
    Validate required configuration values are present.
    Raises ValueError if required values are missing.
    """
    required_vars = {
        "SLACK_BOT_TOKEN": SLACK_BOT_TOKEN,
        "SLACK_SIGNING_SECRET": SLACK_SIGNING_SECRET,
    }

    missing = [key for key, value in required_vars.items() if not value]

    if missing:
        raise ValueError(
            f"Missing required environment variables: {', '.join(missing)}. "
            "Please check your .env file."
        )
