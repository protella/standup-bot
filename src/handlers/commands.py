"""Slack slash command handlers."""
from slack_bolt.async_app import AsyncApp
from src.database import SessionLocal
from src.services.schedule_manager import ScheduleManager
from src.services.pto_service import PTOService
from src.utils.blocks import (
    build_schedule_management_modal,
    build_schedule_creation_modal,
    build_pto_modal,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)


def register_command_handlers(app: AsyncApp):
    """Register all slash command handlers."""

    @app.command("/standup")
    async def handle_standup_command(ack, command, client):
        """Handle /standup command - open schedule management or creation modal."""
        await ack()

        user_id = command["user_id"]
        channel_id = command["channel_id"]

        db = SessionLocal()
        try:
            schedule_mgr = ScheduleManager(db)
            schedules = schedule_mgr.get_schedules_for_user(user_id, channel_id)

            if schedules:
                # User has schedules - show management view
                schedules_data = [
                    {
                        "id": s.id,
                        "name": s.name,
                        "schedule_time": s.schedule_time,
                        "timezone": s.timezone,
                        "active_days": s.active_days,
                        "post_location": s.post_location,
                        "is_active": s.is_active,
                        "mention_here": s.mention_here,
                        "questions": s.questions,
                    }
                    for s in schedules
                ]

                modal = build_schedule_management_modal(schedules_data, channel_id)
            else:
                # No schedules - open creation modal directly
                modal = build_schedule_creation_modal()
                # Store channel_id in private_metadata
                modal["private_metadata"] = channel_id

            await client.views_open(trigger_id=command["trigger_id"], view=modal)

        except Exception as e:
            logger.error(f"Error handling /standup command: {e}", exc_info=True)
            await client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text="❌ An error occurred. Please try again.",
            )
        finally:
            db.close()

    @app.command("/pto")
    async def handle_pto_command(ack, command, client):
        """Handle /pto command - open PTO management modal."""
        await ack()

        user_id = command["user_id"]
        channel_id = command["channel_id"]

        db = SessionLocal()
        try:
            pto_service = PTOService(db)
            ptos = pto_service.get_pto_for_user(user_id)

            ptos_data = [
                {
                    "id": p.id,
                    "start_date": p.start_date,
                    "end_date": p.end_date,
                    "note": p.note,
                    "announcement_channels": p.announcement_channels,
                }
                for p in ptos
            ]

            modal = build_pto_modal(ptos_data)

            # Set initial channel in multi-select
            if channel_id:
                for block in modal["blocks"]:
                    if block.get("block_id") == "channels":
                        block["element"]["initial_conversations"] = [channel_id]

            await client.views_open(trigger_id=command["trigger_id"], view=modal)

        except Exception as e:
            logger.error(f"Error handling /pto command: {e}", exc_info=True)
            await client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text="❌ An error occurred. Please try again.",
            )
        finally:
            db.close()
