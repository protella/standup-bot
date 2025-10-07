#!/usr/bin/env python3
"""
Slack Standup Bot - Main application entry point.
"""
import logging
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

import config
from models.database import init_db, close_db
from handlers import commands

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)

# Validate configuration
try:
    config.validate_config()
except ValueError as e:
    logger.error(f"Configuration error: {e}")
    raise

# Initialize database
logger.info("Initializing database...")
init_db()
logger.info("Database initialized successfully")

# Initialize Slack Bolt app (Socket Mode)
slack_app = App(token=config.SLACK_BOT_TOKEN)


# Register slash command handlers
@slack_app.command("/standup")
def handle_standup_command(ack, command, client):
    """Handle /standup slash command."""
    commands.handle_standup(ack, command, client)


@slack_app.command("/pto")
def handle_pto_command(ack, command, client):
    """Handle /pto slash command."""
    commands.handle_pto(ack, command, client)


# Cleanup on shutdown
def cleanup():
    """Cleanup on shutdown."""
    logger.info("Shutting down...")
    close_db()


import atexit
atexit.register(cleanup)


if __name__ == "__main__":
    logger.info("Starting Standup Bot in Socket Mode")
    logger.info(f"Database: {config.DATABASE_URL}")
    logger.info(f"Timezone: {config.DEFAULT_TIMEZONE}")

    # Start Socket Mode handler
    handler = SocketModeHandler(slack_app, config.SLACK_APP_TOKEN)
    logger.info("Connecting to Slack via WebSocket...")
    handler.start()  # Blocks until CTRL+C
