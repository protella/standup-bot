"""
Action handlers for button clicks and interactive components.
"""
import logging
from services import standup as standup_service
from utils.modals import build_standup_schedule_modal, build_standup_submission_modal
from utils.timezone import convert_time_from_utc

logger = logging.getLogger(__name__)


def _build_management_modal_blocks(schedules):
    """
    Helper function to build management modal blocks from schedules.

    Args:
        schedules: List of StandupSchedule instances

    Returns:
        List of Block Kit blocks
    """
    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "Your Standup Schedules"}
        }
    ]

    for schedule in schedules:
        # Convert UTC time back to local time for display
        local_time = convert_time_from_utc(schedule.schedule_time, schedule.timezone)

        # Format days
        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        active_day_names = [day_names[d] for d in sorted(schedule.active_days)]
        days_str = ", ".join(active_day_names)

        status_emoji = "✅" if schedule.is_active else "⏸️"
        status_text = "Active" if schedule.is_active else "Paused"

        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"{status_emoji} *{schedule.name}*\n"
                        f"Time: {local_time} {schedule.timezone}\n"
                        f"Days: {days_str}\n"
                        f"Location: {schedule.post_location.capitalize()}\n"
                        f"Status: {status_text}"
            },
            "accessory": {
                "type": "button",
                "text": {"type": "plain_text", "text": "Edit"},
                "action_id": f"edit_schedule_{schedule.id}",
                "value": str(schedule.id)
            }
        })

        blocks.append({
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Pause" if schedule.is_active else "Resume"},
                    "action_id": f"toggle_schedule_{schedule.id}",
                    "value": str(schedule.id)
                },
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Delete"},
                    "action_id": f"delete_schedule_{schedule.id}",
                    "value": str(schedule.id),
                    "style": "danger"
                }
            ]
        })
        blocks.append({"type": "divider"})

    # Add create new button
    blocks.append({
        "type": "actions",
        "elements": [
            {
                "type": "button",
                "text": {"type": "plain_text", "text": "➕ Create New Schedule"},
                "action_id": "create_new_schedule",
                "style": "primary"
            }
        ]
    })

    return blocks


def handle_submit_standup_button(ack, body, client):
    """
    Handle when user clicks 'Submit Update' button on standup prompt.

    Args:
        ack: Slack acknowledgment function
        body: Action payload from Slack
        client: Slack client instance
    """
    ack()

    user_id = body["user"]["id"]
    channel_id = body["container"]["channel_id"]
    message_ts = body["container"]["message_ts"]
    trigger_id = body["trigger_id"]

    # Extract post_date from button value
    post_date = body["actions"][0].get("value")

    try:
        from datetime import datetime

        # Verify button is from today
        today = datetime.utcnow().date().isoformat()
        if post_date and post_date != today:
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text="⚠️ This standup is from a previous day. Please use today's standup prompt to submit your update."
            )
            return

        # Need to find which schedule this standup belongs to
        # For now, get the most recent active schedule in this channel
        from models.database import get_db_session
        from models.schemas import StandupSchedule

        with get_db_session() as session:
            schedule = session.query(StandupSchedule).filter(
                StandupSchedule.channel_id == channel_id,
                StandupSchedule.is_active == True
            ).first()

            if not schedule:
                client.chat_postEphemeral(
                    channel=channel_id,
                    user=user_id,
                    text="❌ No active standup schedule found for this channel"
                )
                return

            schedule_id = schedule.id
            questions = schedule.questions
            post_location = schedule.post_location

        # Check if user already submitted today
        existing_response = standup_service.get_user_response_today(schedule_id, user_id)

        # Determine thread_ts based on post_location
        thread_ts = message_ts if post_location == "thread" else None

        # Open submission modal (pre-filled if editing)
        modal = build_standup_submission_modal(
            schedule_id=schedule_id,
            questions=questions,
            channel_id=channel_id,
            message_ts=thread_ts,
            existing_answers=existing_response.answers if existing_response else None,
            response_id=existing_response.id if existing_response else None
        )

        client.views_open(trigger_id=trigger_id, view=modal)

        logger.info(f"Opened standup submission modal for user {user_id}")

    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # Handle Slack API errors gracefully
        if isinstance(e, SlackApiError):
            error_code = e.response.get("error", "unknown")
            if error_code in ["channel_not_found", "not_in_channel", "missing_scope"]:
                logger.warning(f"Slack API error in submit standup button: {error_code} (user: {user_id})")
                return

        logger.error(f"Error handling submit standup button: {e}", exc_info=True)
        try:
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text=f"❌ Error: {str(e)}"
            )
        except:
            pass


def handle_create_schedule_button(ack, body, client):
    """
    Handle when user clicks 'Create New Schedule' button.

    Args:
        ack: Slack acknowledgment function
        body: Action payload from Slack
        client: Slack client instance
    """
    ack()

    trigger_id = body["trigger_id"]
    channel_id = body["view"]["private_metadata"]  # Stored in management modal

    try:
        # Push schedule creation modal on top of management modal
        modal = build_standup_schedule_modal()
        modal["private_metadata"] = channel_id
        client.views_push(trigger_id=trigger_id, view=modal)

        logger.info("Opened schedule creation modal")

    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # Handle Slack API errors gracefully
        if isinstance(e, SlackApiError):
            error_code = e.response.get("error", "unknown")
            if error_code in ["channel_not_found", "not_in_channel", "missing_scope"]:
                logger.warning(f"Slack API error in create schedule button: {error_code}")
                return

        logger.error(f"Error handling create schedule button: {e}", exc_info=True)


def handle_edit_schedule_button(ack, body, client):
    """
    Handle when user clicks 'Edit' button on a schedule.

    Args:
        ack: Slack acknowledgment function
        body: Action payload from Slack
        client: Slack client instance
    """
    ack()

    schedule_id = int(body["actions"][0]["value"])
    trigger_id = body["trigger_id"]

    try:
        # Load schedule
        schedule = standup_service.get_schedule_by_id(schedule_id)

        if not schedule:
            logger.error(f"Schedule {schedule_id} not found")
            return

        # Convert UTC time back to local time
        local_time = convert_time_from_utc(schedule.schedule_time, schedule.timezone)

        # Build schedule data for modal
        schedule_data = {
            "id": schedule.id,
            "name": schedule.name,
            "schedule_time": local_time,
            "timezone": schedule.timezone,
            "active_days": schedule.active_days,
            "post_location": schedule.post_location,
            "mention_here": schedule.mention_here,
            "questions": schedule.questions
        }

        # Push edit modal on top of management modal
        modal = build_standup_schedule_modal(schedule_data)
        client.views_push(
            trigger_id=trigger_id,
            view=modal
        )

        logger.info(f"Pushed edit modal for schedule {schedule_id}")

    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # Handle Slack API errors gracefully
        if isinstance(e, SlackApiError):
            error_code = e.response.get("error", "unknown")
            if error_code in ["channel_not_found", "not_in_channel", "missing_scope"]:
                logger.warning(f"Slack API error in edit schedule button: {error_code}")
                return

        logger.error(f"Error handling edit schedule button: {e}", exc_info=True)


def handle_toggle_schedule_button(ack, body, client):
    """
    Handle when user clicks 'Pause/Resume' button on a schedule.

    Args:
        ack: Slack acknowledgment function
        body: Action payload from Slack
        client: Slack client instance
    """
    ack()

    schedule_id = int(body["actions"][0]["value"])
    user_id = body["user"]["id"]
    channel_id = body["view"]["private_metadata"]

    try:
        # Toggle schedule
        schedule = standup_service.toggle_schedule_active(schedule_id)

        status = "active" if schedule.is_active else "paused"

        # Update scheduler job
        from services.scheduler import add_standup_job, remove_standup_job
        if schedule.is_active:
            add_standup_job(
                schedule_id=schedule.id,
                schedule_time_utc=schedule.schedule_time,
                active_days=schedule.active_days
            )
        else:
            remove_standup_job(schedule_id)

        # Rebuild management modal with updated data
        schedules = standup_service.get_user_schedules(user_id, channel_id)
        blocks = _build_management_modal_blocks(schedules)

        # Update view with refreshed management modal
        client.views_update(
            view_id=body["view"]["id"],
            view={
                "type": "modal",
                "title": {"type": "plain_text", "text": "Manage Standups"},
                "close": {"type": "plain_text", "text": "Close"},
                "blocks": blocks,
                "private_metadata": channel_id
            }
        )

        # Send ephemeral confirmation
        client.chat_postEphemeral(
            channel=channel_id,
            user=user_id,
            text=f"✅ Schedule is now *{status}*"
        )

        logger.info(f"Toggled schedule {schedule_id} to {status}")

    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # Handle Slack API errors gracefully
        if isinstance(e, SlackApiError):
            error_code = e.response.get("error", "unknown")
            if error_code in ["channel_not_found", "not_in_channel", "missing_scope"]:
                logger.warning(f"Slack API error in toggle schedule button: {error_code}")
                return

        logger.error(f"Error toggling schedule: {e}", exc_info=True)


def handle_delete_schedule_button(ack, body, client):
    """
    Handle when user clicks 'Delete' button on a schedule.

    Args:
        ack: Slack acknowledgment function
        body: Action payload from Slack
        client: Slack client instance
    """
    ack()

    schedule_id = int(body["actions"][0]["value"])
    user_id = body["user"]["id"]
    channel_id = body["view"]["private_metadata"]

    try:
        # Delete schedule
        try:
            standup_service.delete_standup_schedule(schedule_id)
        except ValueError:
            # Schedule already deleted (double-click protection)
            logger.warning(f"Schedule {schedule_id} already deleted")
            return

        # Remove scheduler job
        from services.scheduler import remove_standup_job
        remove_standup_job(schedule_id)

        # Rebuild management modal with updated data
        schedules = standup_service.get_user_schedules(user_id, channel_id)

        if schedules:
            # Still have schedules, show updated management modal
            blocks = _build_management_modal_blocks(schedules)

            client.views_update(
                view_id=body["view"]["id"],
                view={
                    "type": "modal",
                    "title": {"type": "plain_text", "text": "Manage Standups"},
                    "close": {"type": "plain_text", "text": "Close"},
                    "blocks": blocks,
                    "private_metadata": channel_id
                }
            )

            # Send ephemeral confirmation
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text="✅ Schedule deleted successfully"
            )
        else:
            # No more schedules, show creation modal
            modal = build_standup_schedule_modal()
            modal["private_metadata"] = channel_id

            client.views_update(
                view_id=body["view"]["id"],
                view=modal
            )

            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text="✅ Last schedule deleted"
            )

        logger.info(f"Deleted schedule {schedule_id}")

    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # Handle Slack API errors gracefully
        if isinstance(e, SlackApiError):
            error_code = e.response.get("error", "unknown")
            if error_code in ["channel_not_found", "not_in_channel", "missing_scope"]:
                logger.warning(f"Slack API error in delete schedule button: {error_code}")
                return

        logger.error(f"Error deleting schedule: {e}", exc_info=True)


def handle_delete_pto_button(ack, body, client):
    """
    Handle when user clicks 'Delete' button on a PTO entry.

    Args:
        ack: Slack acknowledgment function
        body: Action payload from Slack
        client: Slack client instance
    """
    ack()

    pto_id = int(body["actions"][0]["value"])
    user_id = body["user"]["id"]

    try:
        # Import here to avoid circular dependency
        from services import pto as pto_service

        # Delete PTO entry
        pto_service.delete_pto_entry(pto_id, user_id)

        # Update modal to show success
        client.views_update(
            view_id=body["view"]["id"],
            view={
                "type": "modal",
                "title": {"type": "plain_text", "text": "Deleted"},
                "close": {"type": "plain_text", "text": "Close"},
                "blocks": [
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": f"✅ PTO entry has been deleted"
                        }
                    }
                ]
            }
        )

        logger.info(f"Deleted PTO entry {pto_id}")

    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # Handle Slack API errors gracefully
        if isinstance(e, SlackApiError):
            error_code = e.response.get("error", "unknown")
            if error_code in ["channel_not_found", "not_in_channel", "missing_scope"]:
                logger.warning(f"Slack API error in delete PTO button: {error_code}")
                return

        logger.error(f"Error deleting PTO: {e}", exc_info=True)
