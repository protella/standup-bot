"""Slack action (button, select) handlers."""
import re
from datetime import datetime
from slack_bolt.async_app import AsyncApp
from src.database import SessionLocal
from src.services.schedule_manager import ScheduleManager
from src.services.standup_service import StandupService
from src.services.pto_service import PTOService
from src.utils.blocks import (
    build_schedule_creation_modal,
    build_schedule_edit_modal,
    build_schedule_management_modal,
    build_standup_submission_modal,
)
from src.utils.timezone import get_current_date
from src.utils.logger import get_logger

logger = get_logger(__name__)


def register_action_handlers(app: AsyncApp):
    """Register all action handlers."""

    # No-op handlers for modal select interactions (prevent warnings)
    @app.action("hour_select")
    async def handle_hour_select(ack):
        await ack()

    @app.action("minute_select")
    async def handle_minute_select(ack):
        await ack()

    @app.action("period_select")
    async def handle_period_select(ack):
        await ack()

    @app.action("timezone_select")
    async def handle_timezone_select(ack):
        await ack()

    @app.action("days_checkboxes")
    async def handle_days_checkboxes(ack):
        await ack()

    @app.action("location_radio")
    async def handle_location_radio(ack):
        await ack()

    @app.action("mention_checkbox")
    async def handle_mention_checkbox(ack):
        await ack()

    @app.action("start_date_picker")
    async def handle_start_date_picker(ack):
        await ack()

    @app.action("end_date_picker")
    async def handle_end_date_picker(ack):
        await ack()

    @app.action("channels_select")
    async def handle_channels_select(ack):
        await ack()

    @app.action("create_new_schedule_button")
    async def handle_create_new_schedule_button(ack, body, client):
        """Handle 'Create New Schedule' button from management modal."""
        await ack()

        # Push new modal on top of management modal
        modal = build_schedule_creation_modal()

        # Store channel_id in private_metadata
        callback_id = body["view"]["callback_id"]
        channel_id = callback_id.split("|")[1] if "|" in callback_id else None

        if channel_id:
            modal["private_metadata"] = channel_id

        try:
            await client.views_push(trigger_id=body["trigger_id"], view=modal)
        except Exception as e:
            logger.error(f"Error pushing create schedule modal: {e}", exc_info=True)

    @app.action(re.compile(r"edit_schedule\|\d+"))
    async def handle_edit_schedule_button(ack, body, client, action):
        """Handle 'Edit' button from schedule management modal."""
        await ack()

        # Extract schedule ID from action_id
        schedule_id = int(action["action_id"].split("|")[1])

        db = SessionLocal()
        try:
            schedule_mgr = ScheduleManager(db)
            schedule = schedule_mgr.get_schedule_by_id(schedule_id)

            if not schedule:
                logger.warning(f"Schedule {schedule_id} not found for edit")
                return

            schedule_data = {
                "id": schedule.id,
                "name": schedule.name,
                "schedule_time": schedule.schedule_time,
                "timezone": schedule.timezone,
                "active_days": schedule.active_days,
                "post_location": schedule.post_location,
                "mention_here": schedule.mention_here,
                "questions": schedule.questions,
            }

            modal = build_schedule_edit_modal(schedule_data)

            await client.views_push(trigger_id=body["trigger_id"], view=modal)

        except Exception as e:
            logger.error(f"Error opening edit modal: {e}", exc_info=True)
        finally:
            db.close()

    @app.action(re.compile(r"toggle_schedule\|\d+"))
    async def handle_toggle_schedule_button(ack, body, client, action):
        """Handle 'Pause/Resume' button from schedule management modal."""
        await ack()

        user_id = body["user"]["id"]
        schedule_id = int(action["action_id"].split("|")[1])

        db = SessionLocal()
        try:
            schedule_mgr = ScheduleManager(db)
            schedule = schedule_mgr.toggle_schedule(schedule_id)

            if not schedule:
                logger.warning(f"Schedule {schedule_id} not found for toggle")
                return

            status_text = "active" if schedule.is_active else "paused"

            # Update the modal view
            schedules = schedule_mgr.get_schedules_for_user(
                user_id, schedule.channel_id
            )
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

            modal = build_schedule_management_modal(schedules_data, schedule.channel_id)

            await client.views_update(
                view_id=body["view"]["id"], view=modal
            )

            # Send ephemeral confirmation
            await client.chat_postEphemeral(
                channel=schedule.channel_id,
                user=user_id,
                text=f"✅ Schedule is now *{status_text}*",
            )

        except Exception as e:
            logger.error(f"Error toggling schedule: {e}", exc_info=True)
        finally:
            db.close()

    @app.action(re.compile(r"delete_schedule\|\d+"))
    async def handle_delete_schedule_button(ack, body, client, action):
        """Handle 'Delete' button from schedule management modal."""
        await ack()

        user_id = body["user"]["id"]
        schedule_id = int(action["action_id"].split("|")[1])

        db = SessionLocal()
        try:
            schedule_mgr = ScheduleManager(db)
            schedule = schedule_mgr.get_schedule_by_id(schedule_id)

            if not schedule:
                logger.warning(f"Schedule {schedule_id} not found for delete")
                return

            channel_id = schedule.channel_id

            # Delete schedule
            schedule_mgr.delete_schedule(schedule_id)

            # Get remaining schedules
            schedules = schedule_mgr.get_schedules_for_user(user_id, channel_id)

            if schedules:
                # Update modal with remaining schedules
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

                await client.views_update(
                    view_id=body["view"]["id"], view=modal
                )

                confirmation_text = "✅ Schedule deleted"
            else:
                # Last schedule deleted - open create schedule modal
                modal = build_schedule_creation_modal()
                modal["private_metadata"] = channel_id

                await client.views_update(
                    view_id=body["view"]["id"],
                    view=modal
                )

                confirmation_text = "✅ Last schedule deleted"

            # Send ephemeral confirmation
            await client.chat_postEphemeral(
                channel=channel_id, user=user_id, text=confirmation_text
            )

        except Exception as e:
            logger.error(f"Error deleting schedule: {e}", exc_info=True)
        finally:
            db.close()

    @app.action("submit_standup_button")
    async def handle_submit_standup_button(ack, body, client, action):
        """Handle 'Submit Update' button from standup prompt."""
        await ack()

        user_id = body["user"]["id"]

        # Parse button value: "schedule_id|date|channel_id|thread_ts"
        value = action["value"]
        parts = value.split("|")
        schedule_id = int(parts[0])
        prompt_date = parts[1]
        channel_id = parts[2]
        thread_ts = parts[3] if len(parts) > 3 and parts[3] else None

        db = SessionLocal()
        try:
            # Get schedule
            schedule_mgr = ScheduleManager(db)
            schedule = schedule_mgr.get_schedule_by_id(schedule_id)

            if not schedule:
                await client.chat_postEphemeral(
                    channel=channel_id,
                    user=user_id,
                    text="❌ Schedule not found. It may have been deleted.",
                )
                return

            # Check if button is from today
            today_str = get_current_date(schedule.timezone)

            if prompt_date != today_str:
                await client.chat_postEphemeral(
                    channel=channel_id,
                    user=user_id,
                    text="⚠️ This standup is from a previous day.\nPlease use today's standup prompt to submit your update.",
                )
                return

            # Check if user already submitted today
            standup_service = StandupService(db)
            existing_response = standup_service.get_existing_submission(
                schedule_id, user_id, today_str
            )

            # Build modal
            if existing_response:
                # Pre-fill with existing answers
                modal = build_standup_submission_modal(
                    schedule_id=schedule_id,
                    questions=schedule.questions,
                    existing_answers=existing_response.answers,
                    response_id=existing_response.id,
                )
            else:
                # New submission
                modal = build_standup_submission_modal(
                    schedule_id=schedule_id, questions=schedule.questions
                )

            # Store thread_ts in private_metadata
            if thread_ts:
                modal["private_metadata"] = thread_ts

            await client.views_open(trigger_id=body["trigger_id"], view=modal)

        except Exception as e:
            logger.error(f"Error handling standup button: {e}", exc_info=True)
            await client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text="❌ An error occurred. Please try again.",
            )
        finally:
            db.close()

    @app.action(re.compile(r"edit_pto\|\d+"))
    async def handle_edit_pto_button(ack, body, client, action):
        """Handle 'Edit' button from PTO modal."""
        await ack()

        user_id = body["user"]["id"]
        pto_id = int(action["action_id"].split("|")[1])

        db = SessionLocal()
        try:
            pto_service = PTOService(db)
            pto = pto_service.get_pto_by_id(pto_id)

            if not pto:
                logger.warning(f"PTO {pto_id} not found for edit")
                return

            # Build edit modal with existing data
            from src.utils.blocks import build_pto_edit_modal

            pto_data = {
                "id": pto.id,
                "start_date": pto.start_date,
                "end_date": pto.end_date,
                "note": pto.note or "",
                "announcement_channels": pto.announcement_channels,
            }

            modal = build_pto_edit_modal(pto_data)

            await client.views_push(trigger_id=body["trigger_id"], view=modal)

        except Exception as e:
            logger.error(f"Error opening edit PTO modal: {e}", exc_info=True)
        finally:
            db.close()

    @app.action(re.compile(r"delete_pto\|\d+"))
    async def handle_delete_pto_button(ack, body, client, action):
        """Handle 'Delete' button from PTO modal."""
        await ack()

        user_id = body["user"]["id"]
        pto_id = int(action["action_id"].split("|")[1])

        db = SessionLocal()
        try:
            pto_service = PTOService(db)
            success = pto_service.delete_pto(pto_id)

            if not success:
                logger.warning(f"PTO {pto_id} not found for delete")
                return

            # Get remaining PTOs
            from src.utils.blocks import build_pto_modal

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

            await client.views_update(view_id=body["view"]["id"], view=modal)

            # Send ephemeral confirmation
            await client.chat_postEphemeral(
                channel=user_id, user=user_id, text="✅ PTO entry deleted"
            )

        except Exception as e:
            logger.error(f"Error deleting PTO: {e}", exc_info=True)
        finally:
            db.close()
