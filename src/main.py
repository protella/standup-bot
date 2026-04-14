"""Main application entry point."""
import asyncio
from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler
from slack_sdk.web.async_client import AsyncWebClient
from slack_sdk.http_retry.builtin_async_handlers import (
    AsyncConnectionErrorRetryHandler,
    AsyncRateLimitErrorRetryHandler,
)
from src.config import SLACK_BOT_TOKEN, SLACK_APP_TOKEN
from src.database import init_db
from src.handlers.commands import register_command_handlers
from src.handlers.modals import register_modal_handlers
from src.handlers.actions import register_action_handlers
from src.scheduler.polling_scheduler import standup_scheduler_loop, pto_scheduler_loop
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Initialize Slack app
app = AsyncApp(token=SLACK_BOT_TOKEN)

# Register all handlers
register_command_handlers(app)
register_modal_handlers(app)
register_action_handlers(app)


async def start_slack_app():
    """Start Slack app in Socket Mode."""
    handler = AsyncSocketModeHandler(app, SLACK_APP_TOKEN)
    await handler.start_async()


async def main():
    """Main application entry point."""
    logger.info("Starting Standup Bot V2...")

    # Initialize database
    logger.info("Initializing database...")
    init_db()
    logger.info("Database initialized")

    # Create Slack client for schedulers. Raise retry counts beyond the SDK
    # default of 1 so short-lived DNS/connection blips (WSL2 resolver rotation,
    # transient network hiccups) don't drop scheduled posts.
    client = AsyncWebClient(
        token=SLACK_BOT_TOKEN,
        retry_handlers=[
            AsyncConnectionErrorRetryHandler(max_retry_count=3),
            AsyncRateLimitErrorRetryHandler(max_retry_count=3),
        ],
    )

    # Start all async tasks concurrently
    logger.info("Starting async tasks...")

    try:
        await asyncio.gather(
            start_slack_app(),
            standup_scheduler_loop(client),
            pto_scheduler_loop(client),
        )
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    asyncio.run(main())
