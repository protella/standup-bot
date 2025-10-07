"""
Action handlers for button clicks and interactive components.
"""
import logging
from services import standup as standup_service
from utils.modals import build_standup_schedule_modal, build_standup_submission_modal
from utils.timezone import convert_time_from_utc

logger = logging.getLogger(__name__)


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

    try:
        # Need to find which schedule this standup belongs to
        # For now, get the most recent active schedule in this channel
        # TODO: Store schedule_id in message metadata for better tracking

        # Get all schedules for this channel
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

        # Determine thread_ts based on post_location
        thread_ts = message_ts if post_location == "thread" else None

        # Open submission modal
        modal = build_standup_submission_modal(
            schedule_id=schedule_id,
            questions=questions,
            channel_id=channel_id,
            message_ts=thread_ts
        )

        client.views_open(trigger_id=trigger_id, view=modal)

        logger.info(f"Opened standup submission modal for user {user_id}")

    except Exception as e:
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
            "schedule_time": local_time,
            "timezone": schedule.timezone,
            "active_days": schedule.active_days,
            "post_location": schedule.post_location,
            "mention_here": schedule.mention_here,
            "questions": schedule.questions
        }

        # Open edit modal with pre-filled data
        modal = build_standup_schedule_modal(schedule_data)
        client.views_update(
            view_id=body["view"]["id"],
            view=modal
        )

        logger.info(f"Opened edit modal for schedule {schedule_id}")

    except Exception as e:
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

    try:
        # Toggle schedule
        schedule = standup_service.toggle_schedule_active(schedule_id)

        status = "active" if schedule.is_active else "paused"

        # TODO: Update scheduler job

        # Close modal and send confirmation
        client.views_update(
            view_id=body["view"]["id"],
            view={
                "type": "modal",
                "title": {"type": "plain_text", "text": "Success"},
                "close": {"type": "plain_text", "text": "Close"},
                "blocks": [
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": f"✅ Schedule #{schedule_id} is now *{status}*"
                        }
                    }
                ]
            }
        )

        logger.info(f"Toggled schedule {schedule_id} to {status}")

    except Exception as e:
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

    try:
        # Delete schedule
        standup_service.delete_standup_schedule(schedule_id)

        # TODO: Remove scheduler job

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
                            "text": f"✅ Schedule #{schedule_id} has been deleted"
                        }
                    }
                ]
            }
        )

        logger.info(f"Deleted schedule {schedule_id}")

    except Exception as e:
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
        logger.error(f"Error deleting PTO: {e}", exc_info=True)
