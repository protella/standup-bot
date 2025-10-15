#!/usr/bin/env python3
"""
Slack Standup Bot - Main application entry point.
"""
import logging
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

import config
from models.database import init_db, close_db
from handlers import commands, views, actions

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

# Initialize and start scheduler
from services import scheduler as scheduler_service
scheduler_service.set_slack_client(slack_app.client)
scheduler_service.init_scheduler()
logger.info("Scheduler initialized and jobs loaded")


# Register slash command handlers
@slack_app.command("/standup")
def handle_standup_command(ack, command, client):
    """Handle /standup slash command."""
    commands.handle_standup(ack, command, client)


@slack_app.command("/pto")
def handle_pto_command(ack, command, client):
    """Handle /pto slash command."""
    commands.handle_pto(ack, command, client)


# Register view submission handlers
@slack_app.view("standup_schedule_submission")
def handle_schedule_view(ack, body, client, view):
    """Handle standup schedule modal submission."""
    views.handle_standup_schedule_submission(ack, body, client, view)


@slack_app.view("standup_submission")
def handle_standup_view(ack, body, client, view):
    """Handle standup update modal submission."""
    views.handle_standup_submission(ack, body, client, view)


@slack_app.view("pto_submission")
def handle_pto_view(ack, body, client, view):
    """Handle PTO modal submission."""
    views.handle_pto_submission(ack, body, client, view)


# Register action handlers
@slack_app.action("create_new_schedule")
def handle_create_new(ack, body, client):
    """Handle 'Create New Schedule' button click."""
    actions.handle_create_schedule_button(ack, body, client)


@slack_app.action("submit_standup")
def handle_submit_standup(ack, body, client):
    """Handle 'Submit Update' button click."""
    actions.handle_submit_standup_button(ack, body, client)


# Dynamic action handlers for schedule management
import re

@slack_app.action(re.compile(r"^edit_schedule_\d+$"))
def handle_edit(ack, body, client):
    """Handle edit schedule button clicks."""
    actions.handle_edit_schedule_button(ack, body, client)


@slack_app.action(re.compile(r"^toggle_schedule_\d+$"))
def handle_toggle(ack, body, client):
    """Handle pause/resume schedule button clicks."""
    actions.handle_toggle_schedule_button(ack, body, client)


@slack_app.action(re.compile(r"^delete_schedule_\d+$"))
def handle_delete(ack, body, client):
    """Handle delete schedule button clicks."""
    actions.handle_delete_schedule_button(ack, body, client)


@slack_app.action(re.compile(r"^delete_pto_\d+$"))
def handle_delete_pto(ack, body, client):
    """Handle delete PTO button clicks."""
    actions.handle_delete_pto_button(ack, body, client)


# Time control action handlers (just acknowledge, no action needed)
@slack_app.action("hour_select")
def handle_hour_select(ack):
    """Handle hour dropdown selection."""
    ack()


@slack_app.action("minute_select")
def handle_minute_select(ack):
    """Handle minute dropdown selection."""
    ack()


@slack_app.action("ampm_select")
def handle_ampm_select(ack):
    """Handle AM/PM dropdown selection."""
    ack()


# Cleanup on shutdown
def cleanup():
    """Cleanup on shutdown."""
    logger.info("Shutting down...")
    scheduler_service.stop_scheduler()
    close_db()


import atexit
atexit.register(cleanup)


if __name__ == "__main__":
    import signal
    import time

    logger.info("Starting Standup Bot in Socket Mode")
    logger.info(f"Database: {config.DATABASE_URL}")
    logger.info(f"Timezone: {config.DEFAULT_TIMEZONE}")

    # Start Socket Mode handler in non-blocking mode
    handler = SocketModeHandler(slack_app, config.SLACK_APP_TOKEN)
    logger.info("Connecting to Slack via WebSocket...")

    # Start handler in a separate thread (non-blocking)
    handler.connect()
    logger.info("Socket Mode connected")

    # Keep main thread alive with signal handling
    def signal_handler(sig, frame):
        logger.info("Received shutdown signal")
        cleanup()
        exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    logger.info("Bot is running. Press Ctrl+C to stop.")

    # Keep main thread alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
        cleanup()
