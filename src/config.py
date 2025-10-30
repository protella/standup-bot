"""Configuration management for Standup Bot."""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Slack Configuration
SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN")
SLACK_APP_TOKEN = os.getenv("SLACK_APP_TOKEN")
SLACK_SIGNING_SECRET = os.getenv("SLACK_SIGNING_SECRET")

# Database Configuration
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
DATABASE_NAME = os.getenv("DATABASE_NAME", "standup.db")
DATABASE_PATH = DATA_DIR / DATABASE_NAME

# Ensure data directory exists
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Timezone Configuration (for PTO daily posts)
DEFAULT_TIMEZONE = os.getenv("DEFAULT_TIMEZONE", "America/New_York")
WORKDAY_START_TIME = os.getenv("WORKDAY_START_TIME", "09:00")

# Logging Configuration
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Supported timezones for schedule creation
SUPPORTED_TIMEZONES = [
    "America/New_York",
    "America/Chicago",
    "America/Denver",
    "America/Phoenix",
    "America/Los_Angeles",
    "America/Anchorage",
    "Pacific/Honolulu",
    "Europe/London",
    "Europe/Paris",
    "Europe/Berlin",
    "Europe/Kyiv",
    "Asia/Tokyo",
    "Asia/Shanghai",
    "Asia/Dubai",
    "Australia/Sydney",
    "Pacific/Auckland",
    "UTC",
]

# Scheduler Configuration
SCHEDULER_POLL_INTERVAL = 30  # seconds
JOB_EXECUTION_WINDOW = 15  # seconds - jobs must fire within this window
