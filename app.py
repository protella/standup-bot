#!/usr/bin/env python3
"""
Slack Standup Bot - Main application entry point.
"""
import logging
from slack_bolt import App
from slack_bolt.adapter.flask import SlackRequestHandler
from flask import Flask, request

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

# Initialize Slack Bolt app (HTTP mode)
slack_app = App(
    token=config.SLACK_BOT_TOKEN,
    signing_secret=config.SLACK_SIGNING_SECRET,
    process_before_response=True  # Important for HTTP mode
)

# Initialize Flask app for HTTP server
flask_app = Flask(__name__)
handler = SlackRequestHandler(slack_app)


# Register slash command handlers
@slack_app.command("/standup")
def handle_standup_command(ack, command, client):
    """Handle /standup slash command."""
    commands.handle_standup(ack, command, client)


@slack_app.command("/pto")
def handle_pto_command(ack, command, client):
    """Handle /pto slash command."""
    commands.handle_pto(ack, command, client)


# Flask routes
@flask_app.route("/slack/events", methods=["POST"])
def slack_events():
    """Handle all Slack events and commands."""
    return handler.handle(request)


@flask_app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": "standup-bot"}, 200


# Application lifecycle
@flask_app.before_request
def before_first_request():
    """Initialize database on first request."""
    if not hasattr(flask_app, "db_initialized"):
        logger.info("Initializing database...")
        init_db()
        flask_app.db_initialized = True
        logger.info("Database initialized successfully")


def cleanup():
    """Cleanup on shutdown."""
    logger.info("Shutting down...")
    close_db()


# Register cleanup handler
import atexit
atexit.register(cleanup)


if __name__ == "__main__":
    logger.info(f"Starting Standup Bot on {config.HOST}:{config.PORT}")
    logger.info(f"Database: {config.DATABASE_URL}")
    logger.info(f"Timezone: {config.DEFAULT_TIMEZONE}")

    # Run Flask development server
    # For production, use gunicorn: gunicorn -w 4 -b 0.0.0.0:3000 app:flask_app
    flask_app.run(
        host=config.HOST,
        port=config.PORT,
        debug=False
    )
