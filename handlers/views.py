"""
View submission handlers for modals.
"""
import logging
import json
from services import standup as standup_service
from utils.blocks import build_standup_response_blocks

logger = logging.getLogger(__name__)


def handle_standup_schedule_submission(ack, body, client, view):
    """
    Handle submission of standup schedule creation/edit modal.

    Args:
        ack: Slack acknowledgment function
        body: Submission payload from Slack
        client: Slack client instance
        view: View payload with form data
    """
    user_id = body["user"]["id"]
    metadata = view["private_metadata"]  # Either channel_id or schedule_id

    # Parse form values
    values = view["state"]["values"]

    try:
        # Extract form data
        schedule_name = values["schedule_name"]["name_input"]["value"]

        # Parse time from three dropdowns in the actions block
        hour_12 = int(values["schedule_time"]["hour_select"]["selected_option"]["value"])
        minute = values["schedule_time"]["minute_select"]["selected_option"]["value"]
        am_pm = values["schedule_time"]["ampm_select"]["selected_option"]["value"]

        # Convert 12-hour to 24-hour format
        if am_pm == "AM":
            hour_24 = 0 if hour_12 == 12 else hour_12
        else:  # PM
            hour_24 = 12 if hour_12 == 12 else hour_12 + 12

        schedule_time = f"{hour_24:02d}:{minute}"
        timezone = values["timezone"]["timezone_select"]["selected_option"]["value"]

        # Parse active days from checkboxes
        active_days_options = values["active_days"]["days_checkboxes"].get("selected_options", [])
        active_days = [int(opt["value"]) for opt in active_days_options]

        post_location = values["post_location"]["location_radio"]["selected_option"]["value"]

        # Parse mention_here checkbox
        mention_options = values["mention_here"]["mention_checkbox"].get("selected_options", [])
        mention_here = len(mention_options) > 0

        # Parse questions (one per line)
        questions_text = values["questions"]["questions_input"]["value"]
        questions = [q.strip() for q in questions_text.split("\n") if q.strip()]

        # Validate
        if not schedule_name:
            ack(response_action="errors", errors={
                "schedule_name": "Please provide a schedule name"
            })
            return

        if not questions:
            ack(response_action="errors", errors={
                "questions": "Please provide at least one question"
            })
            return

        if not active_days:
            ack(response_action="errors", errors={
                "active_days": "Please select at least one day"
            })
            return

        # Acknowledge submission
        ack()

        # Build schedule data
        schedule_data = {
            "name": schedule_name,
            "schedule_time": schedule_time,
            "timezone": timezone,
            "active_days": active_days,
            "post_location": post_location,
            "mention_here": mention_here,
            "questions": questions
        }

        # Determine if editing by checking if metadata is numeric (schedule_id) or starts with C (channel_id)
        if metadata and metadata.isdigit():
            # Editing existing schedule
            schedule_id = int(metadata)
            schedule = standup_service.update_standup_schedule(schedule_id, schedule_data)
            channel_id = schedule.channel_id

            # Update scheduler job
            from services.scheduler import add_standup_job
            add_standup_job(
                schedule_id=schedule.id,
                schedule_time_utc=schedule.schedule_time,
                active_days=schedule.active_days
            )

            # After editing, rebuild and return to management modal
            from utils.timezone import convert_time_from_utc
            schedules = standup_service.get_user_schedules(user_id, channel_id)

            # Build management modal blocks
            blocks = [
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": "Your Standup Schedules"}
                }
            ]

            for sched in schedules:
                # Convert UTC time back to local time for display
                local_time = convert_time_from_utc(sched.schedule_time, sched.timezone)

                # Format days
                day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
                active_day_names = [day_names[d] for d in sorted(sched.active_days)]
                days_str = ", ".join(active_day_names)

                status_emoji = "✅" if sched.is_active else "⏸️"
                status_text = "Active" if sched.is_active else "Paused"

                blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"{status_emoji} *{sched.name}*\n"
                                f"Time: {local_time} {sched.timezone}\n"
                                f"Days: {days_str}\n"
                                f"Location: {sched.post_location.capitalize()}\n"
                                f"Status: {status_text}"
                    },
                    "accessory": {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Edit"},
                        "action_id": f"edit_schedule_{sched.id}",
                        "value": str(sched.id)
                    }
                })

                blocks.append({
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "Pause" if sched.is_active else "Resume"},
                            "action_id": f"toggle_schedule_{sched.id}",
                            "value": str(sched.id)
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "Delete"},
                            "action_id": f"delete_schedule_{sched.id}",
                            "value": str(sched.id),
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

            # Clear all modals (closes both edit modal and management modal)
            ack(response_action="clear")

            # Send confirmation
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text=f"✅ Standup schedule updated successfully! Run `/standup` to view your schedules."
            )
        else:
            # Creating new schedule
            channel_id = metadata
            schedule = standup_service.create_standup_schedule(
                channel_id=channel_id,
                creator_user_id=user_id,
                schedule_data=schedule_data
            )

            # Add scheduler job
            from services.scheduler import add_standup_job
            add_standup_job(
                schedule_id=schedule.id,
                schedule_time_utc=schedule.schedule_time,
                active_days=schedule.active_days
            )

            # Check if there's a root view (management modal) - if so, update it
            if body.get("view", {}).get("root_view_id"):
                # Creation modal was pushed on top of management modal
                # Rebuild management modal with new schedule included
                from utils.timezone import convert_time_from_utc
                from handlers.actions import _build_management_modal_blocks

                schedules = standup_service.get_user_schedules(user_id, channel_id)
                blocks = _build_management_modal_blocks(schedules)

                # Acknowledge with updated management modal
                ack(response_action="update", view={
                    "type": "modal",
                    "title": {"type": "plain_text", "text": "Manage Standups"},
                    "close": {"type": "plain_text", "text": "Close"},
                    "blocks": blocks,
                    "private_metadata": channel_id
                })
            else:
                # No parent modal, just close
                ack()

            # Send confirmation
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text=f"✅ Standup schedule created! Daily standup will run at {schedule_time} {timezone}"
            )

        logger.info(f"Standup schedule saved for user {user_id} in channel {channel_id}")

    except ValueError as e:
        # Validation error
        logger.error(f"Validation error in standup schedule submission: {e}")
        ack(response_action="errors", errors={
            "schedule_time": str(e)
        })
    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # Handle Slack API errors gracefully
        if isinstance(e, SlackApiError):
            error_code = e.response.get("error", "unknown")
            if error_code in ["channel_not_found", "not_in_channel", "missing_scope"]:
                logger.warning(f"Slack API error in schedule submission: {error_code} (user: {user_id})")
                ack()
                try:
                    client.chat_postEphemeral(
                        channel=channel_id,
                        user=user_id,
                        text=f"❌ Cannot access this channel. Please invite the bot to the channel first."
                    )
                except:
                    pass
                return

        logger.error(f"Error handling standup schedule submission: {e}", exc_info=True)
        # Acknowledge anyway to close modal
        ack()
        # Send error message
        try:
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text=f"❌ Error: {str(e)}"
            )
        except:
            pass


def handle_standup_submission(ack, body, client, view):
    """
    Handle submission of standup update modal.

    Args:
        ack: Slack acknowledgment function
        body: Submission payload from Slack
        client: Slack client instance
        view: View payload with form data
    """
    ack()

    user_id = body["user"]["id"]

    try:
        # Parse metadata
        metadata = json.loads(view["private_metadata"])
        schedule_id = metadata["schedule_id"]
        channel_id = metadata["channel_id"]
        message_ts = metadata.get("message_ts")
        questions = metadata["questions"]
        response_id = metadata.get("response_id")  # Will be None for new submissions

        # Parse answers
        values = view["state"]["values"]
        answers = {}

        for idx, question in enumerate(questions):
            answer = values[f"question_{idx}"][f"answer_{idx}"]["value"]
            answers[question] = answer

        # Save or update response in database
        standup_service.save_standup_response(
            schedule_id=schedule_id,
            user_id=user_id,
            channel_id=channel_id,
            answers=answers,
            thread_ts=message_ts,
            response_id=response_id  # Pass response_id for updates
        )

        # Post formatted response to channel
        is_edit = response_id is not None
        blocks = build_standup_response_blocks(user_id, answers, is_edit=is_edit)

        action_text = "updated" if is_edit else "submitted"
        client.chat_postMessage(
            channel=channel_id,
            blocks=blocks,
            text=f"Standup update from <@{user_id}>",
            thread_ts=message_ts  # Thread if message_ts provided
        )

        logger.info(f"Standup response {action_text} for user {user_id} in channel {channel_id}")

    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # Handle Slack API errors gracefully
        if isinstance(e, SlackApiError):
            error_code = e.response.get("error", "unknown")
            if error_code in ["channel_not_found", "not_in_channel", "missing_scope"]:
                logger.warning(f"Slack API error in standup submission: {error_code} (user: {user_id})")
                return

        logger.error(f"Error handling standup submission: {e}", exc_info=True)
        # Try to send error message
        try:
            client.chat_postEphemeral(
                channel=channel_id,
                user=user_id,
                text=f"❌ Error submitting standup: {str(e)}"
            )
        except:
            pass


def handle_pto_submission(ack, body, client, view):
    """
    Handle submission of PTO modal.

    Args:
        ack: Slack acknowledgment function
        body: Submission payload from Slack
        client: Slack client instance
        view: View payload with form data
    """
    ack()

    user_id = body["user"]["id"]

    try:
        # Parse form values
        values = view["state"]["values"]

        start_date_str = values["start_date"]["start_date_picker"]["selected_date"]
        end_date_str = values["end_date"]["end_date_picker"]["selected_date"]
        note = values["note"]["note_input"].get("value", "")
        channels = values["channels"]["channels_select"]["selected_channels"]

        # Import here to avoid circular dependency
        from datetime import datetime
        from services import pto as pto_service

        # Parse dates
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
        end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()

        # Validate
        if end_date < start_date:
            client.chat_postEphemeral(
                channel=channels[0] if channels else user_id,
                user=user_id,
                text="❌ Error: End date must be after start date"
            )
            return

        # Get user info for display name
        user_info = client.users_info(user=user_id)
        user_name = user_info["user"]["real_name"] or user_info["user"]["name"]

        # Create PTO entry
        pto_service.create_pto_entry(
            user_id=user_id,
            user_name=user_name,
            start_date=start_date,
            end_date=end_date,
            note=note,
            channels=channels
        )

        # Format date range for confirmation
        if start_date == end_date:
            date_str = start_date.strftime("%b %d, %Y")
        else:
            date_str = f"{start_date.strftime('%b %d')} - {end_date.strftime('%b %d, %Y')}"

        # Send confirmation
        channel_names = ", ".join([f"<#{ch}>" for ch in channels])
        client.chat_postEphemeral(
            channel=channels[0],
            user=user_id,
            text=f"✅ PTO scheduled for {date_str}\nAnnouncements will be posted to: {channel_names}"
        )

        logger.info(f"PTO created for user {user_id}: {start_date} to {end_date}")

    except Exception as e:
        logger.error(f"Error handling PTO submission: {e}", exc_info=True)
