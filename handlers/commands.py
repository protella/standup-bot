"""
Slash command handlers for /standup and /pto.
"""
import logging
from services import standup as standup_service
from utils.modals import build_standup_schedule_modal
from utils.timezone import convert_time_from_utc

logger = logging.getLogger(__name__)


def handle_standup(ack, command, client):
    """
    Handle /standup slash command.

    Shows the user a modal to create a new standup schedule or view existing ones.

    Args:
        ack: Slack acknowledgment function
        command: Command payload from Slack
        client: Slack client instance
    """
    import time
    start_time = time.time()

    # Acknowledge the command immediately
    ack()

    ack_time = time.time()
    logger.info(f"ACK took {ack_time - start_time:.3f}s")

    user_id = command["user_id"]
    channel_id = command["channel_id"]
    trigger_id = command["trigger_id"]

    logger.info(f"User {user_id} invoked /standup in channel {channel_id}")

    try:
        # Get user's existing schedules in this channel
        query_start = time.time()
        schedules = standup_service.get_user_schedules(user_id, channel_id)
        query_time = time.time()
        logger.info(f"Query took {query_time - query_start:.3f}s")

        if schedules:
            # Show management modal with existing schedules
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

            # Open modal with schedule list
            modal_start = time.time()
            logger.info(f"Total time before views_open: {modal_start - start_time:.3f}s")

            client.views_open(
                trigger_id=trigger_id,
                view={
                    "type": "modal",
                    "title": {"type": "plain_text", "text": "Manage Standups"},
                    "close": {"type": "plain_text", "text": "Close"},
                    "blocks": blocks,
                    "private_metadata": channel_id  # Store for button handlers
                }
            )

            modal_end = time.time()
            logger.info(f"views_open took {modal_end - modal_start:.3f}s")
        else:
            # No schedules, show creation modal directly
            modal = build_standup_schedule_modal()
            modal["private_metadata"] = channel_id  # Store channel_id for creation
            client.views_open(trigger_id=trigger_id, view=modal)

    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # Handle Slack API errors gracefully
        if isinstance(e, SlackApiError):
            error_code = e.response.get("error", "unknown")
            if error_code in ["channel_not_found", "not_in_channel", "missing_scope"]:
                logger.warning(f"Slack API error in /standup command: {error_code} (user: {user_id}, channel: {channel_id})")
                return

        logger.error(f"Error handling /standup command: {e}", exc_info=True)
        # Send error message
        try:
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text=f"❌ Error: {str(e)}"
            )
        except:
            pass


def handle_pto(ack, command, client):
    """
    Handle /pto slash command.

    Shows the user their existing PTO entries and allows them to
    add new PTO or delete existing entries.

    Args:
        ack: Slack acknowledgment function
        command: Command payload from Slack
        client: Slack client instance
    """
    # Acknowledge the command immediately
    ack()

    user_id = command["user_id"]
    channel_id = command["channel_id"]
    trigger_id = command["trigger_id"]

    logger.info(f"User {user_id} invoked /pto in channel {channel_id}")

    try:
        # Get user's existing PTO entries
        from services import pto as pto_service
        from utils.modals import build_pto_modal

        pto_entries = pto_service.get_user_pto_entries(user_id)

        # Format entries for display
        formatted_entries = []
        for entry in pto_entries:
            formatted_entries.append({
                "id": entry.id,
                "start_date": entry.start_date,
                "end_date": entry.end_date,
                "note": entry.note,
                "announcement_channels": entry.announcement_channels
            })

        # Build and open PTO modal
        modal = build_pto_modal(
            existing_entries=formatted_entries,
            default_channel_id=channel_id
        )

        client.views_open(trigger_id=trigger_id, view=modal)

    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # Handle Slack API errors gracefully
        if isinstance(e, SlackApiError):
            error_code = e.response.get("error", "unknown")
            if error_code in ["channel_not_found", "not_in_channel", "missing_scope"]:
                logger.warning(f"Slack API error in /pto command: {error_code} (user: {user_id}, channel: {channel_id})")
                return

        logger.error(f"Error handling /pto command: {e}", exc_info=True)
        try:
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text=f"❌ Error: {str(e)}"
            )
        except:
            pass
