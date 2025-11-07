"""Slack modal view submission handlers."""
import re
from datetime import datetime
from slack_bolt.async_app import AsyncApp
from src.database import SessionLocal
from src.services.schedule_manager import ScheduleManager
from src.services.pto_service import PTOService
from src.utils.logger import get_logger

logger = get_logger(__name__)


def register_modal_handlers(app: AsyncApp):
    """Register all modal view submission handlers."""

    @app.view("create_schedule_modal")
    async def handle_create_schedule_submission(ack, body, client, view):
        """Handle create schedule modal submission."""
        user_id = body["user"]["id"]
        # Get channel_id from private_metadata (set in command handler)
        channel_id = view.get("private_metadata")

        # Extract values from modal
        values = view["state"]["values"]

        try:
            name = values["schedule_name"]["name_input"]["value"]
            hour = values["time_selection"]["hour_select"]["selected_option"]["value"]
            minute = values["time_selection"]["minute_select"]["selected_option"][
                "value"
            ]
            period = values["time_selection"]["period_select"]["selected_option"][
                "value"
            ]
            timezone = values["timezone"]["timezone_select"]["selected_option"]["value"]
            active_days_options = values["active_days"]["days_checkboxes"].get(
                "selected_options", []
            )
            active_days = [int(opt["value"]) for opt in active_days_options]
            post_location = values["post_location"]["location_radio"][
                "selected_option"
            ]["value"]
            mention_here_options = values["mention_here"]["mention_checkbox"].get(
                "selected_options", []
            )
            mention_here = len(mention_here_options) > 0
            questions_text = values["questions"]["questions_input"]["value"]
            questions = [q.strip() for q in questions_text.split("\n") if q.strip()]

            # Validation
            errors = {}
            if not name:
                errors["schedule_name"] = "Schedule name is required"
            if not active_days:
                errors["active_days"] = "At least one day must be selected"
            if not questions:
                errors["questions"] = "At least one question is required"
            if len(questions) > 10:
                errors["questions"] = "Maximum 10 questions allowed"

            if errors:
                await ack(response_action="errors", errors=errors)
                return

            # Get channel ID from trigger
            # In Slack, we need to extract channel from where command was run
            # For now, we'll get it from the view's private_metadata or require it
            if not channel_id:
                # Try to get from view callback_id if it was passed
                logger.warning("No channel_id found in modal submission")
                await ack()
                await client.chat_postEphemeral(
                    channel=user_id,
                    user=user_id,
                    text="❌ Could not determine channel. Please run /standup from the channel you want to configure.",
                )
                return

            # Close all modals
            await ack(response_action="clear")

            # Create schedule
            db = SessionLocal()
            try:
                schedule_mgr = ScheduleManager(db)

                local_time = f"{hour}:{minute} {period}"

                schedule = schedule_mgr.create_schedule(
                    name=name,
                    channel_id=channel_id,
                    creator_user_id=user_id,
                    local_time=local_time,
                    timezone=timezone,
                    active_days=active_days,
                    questions=questions,
                    post_location=post_location,
                    mention_here=mention_here,
                )

                # Success message - try channel first, fall back to DM
                success_text = f"✅ Standup schedule created! Daily standup will run at {local_time} {timezone}.\n\n⚠️ **Important:** Invite the bot to <#{channel_id}> so it can post standup prompts!\n\nRun `/standup` to view your schedules."
                try:
                    await client.chat_postEphemeral(
                        channel=channel_id,
                        user=user_id,
                        text=success_text,
                    )
                except Exception as ephemeral_error:
                    # Bot not in channel - send as DM instead
                    logger.warning(f"Could not post ephemeral to channel {channel_id}, sending DM: {ephemeral_error}")
                    await client.chat_postMessage(
                        channel=user_id,
                        text=success_text,
                    )

            except Exception as e:
                logger.error(f"Error creating schedule: {e}", exc_info=True)
                # Send error as DM to ensure user sees it
                try:
                    await client.chat_postMessage(
                        channel=user_id,
                        text="❌ An error occurred creating the schedule. Please try again.",
                    )
                except:
                    pass  # If even DM fails, we've logged the error
            finally:
                db.close()

        except Exception as e:
            logger.error(f"Error processing create schedule modal: {e}", exc_info=True)
            await ack()
            return

    @app.view(re.compile(r"edit_schedule_modal\|\d+"))
    async def handle_edit_schedule_submission(ack, body, client, view):
        """Handle edit schedule modal submission."""
        user_id = body["user"]["id"]

        # Extract schedule ID from callback_id
        callback_id = view["callback_id"]
        schedule_id = int(callback_id.split("|")[1])

        # Extract values from modal (same as create)
        values = view["state"]["values"]

        try:
            name = values["schedule_name"]["name_input"]["value"]
            hour = values["time_selection"]["hour_select"]["selected_option"]["value"]
            minute = values["time_selection"]["minute_select"]["selected_option"][
                "value"
            ]
            period = values["time_selection"]["period_select"]["selected_option"][
                "value"
            ]
            timezone = values["timezone"]["timezone_select"]["selected_option"]["value"]
            active_days_options = values["active_days"]["days_checkboxes"].get(
                "selected_options", []
            )
            active_days = [int(opt["value"]) for opt in active_days_options]
            post_location = values["post_location"]["location_radio"][
                "selected_option"
            ]["value"]
            mention_here_options = values["mention_here"]["mention_checkbox"].get(
                "selected_options", []
            )
            mention_here = len(mention_here_options) > 0
            questions_text = values["questions"]["questions_input"]["value"]
            questions = [q.strip() for q in questions_text.split("\n") if q.strip()]

            # Validation
            errors = {}
            if not name:
                errors["schedule_name"] = "Schedule name is required"
            if not active_days:
                errors["active_days"] = "At least one day must be selected"
            if not questions:
                errors["questions"] = "At least one question is required"
            if len(questions) > 10:
                errors["questions"] = "Maximum 10 questions allowed"

            if errors:
                await ack(response_action="errors", errors=errors)
                return

            await ack(response_action="clear")

            # Update schedule
            db = SessionLocal()
            try:
                schedule_mgr = ScheduleManager(db)

                local_time = f"{hour}:{minute} {period}"

                schedule = schedule_mgr.update_schedule(
                    schedule_id=schedule_id,
                    name=name,
                    local_time=local_time,
                    timezone=timezone,
                    active_days=active_days,
                    questions=questions,
                    post_location=post_location,
                    mention_here=mention_here,
                )

                if schedule:
                    # Success message
                    await client.chat_postEphemeral(
                        channel=schedule.channel_id,
                        user=user_id,
                        text="✅ Standup schedule updated successfully! Run `/standup` to view your schedules.",
                    )
                else:
                    await client.chat_postEphemeral(
                        channel=user_id,
                        user=user_id,
                        text="❌ Schedule not found.",
                    )

            except Exception as e:
                logger.error(f"Error updating schedule: {e}", exc_info=True)
                await client.chat_postEphemeral(
                    channel=user_id,
                    user=user_id,
                    text="❌ An error occurred updating the schedule. Please try again.",
                )
            finally:
                db.close()

        except Exception as e:
            logger.error(f"Error processing edit schedule modal: {e}", exc_info=True)
            await ack()
            return

    @app.view(re.compile(r"standup_submission\|\d+(?:\|\d+)?"))
    async def handle_standup_submission(ack, body, client, view):
        """Handle standup submission modal."""
        user_id = body["user"]["id"]

        # Extract schedule ID and optional response ID from callback_id
        callback_id = view["callback_id"]
        parts = callback_id.split("|")
        schedule_id = int(parts[1])
        response_id = int(parts[2]) if len(parts) > 2 else None

        # Extract answers from modal
        values = view["state"]["values"]

        try:
            # Get schedule to retrieve questions
            db = SessionLocal()
            try:
                schedule_mgr = ScheduleManager(db)
                schedule = schedule_mgr.get_schedule_by_id(schedule_id)

                if not schedule:
                    await ack()
                    return

                # Build answers dict
                answers = {}
                for i, question in enumerate(schedule.questions):
                    answer = values[f"question_{i}"][f"answer_{i}"]["value"]
                    if not answer or not answer.strip():
                        await ack(
                            response_action="errors",
                            errors={f"question_{i}": "This field is required"},
                        )
                        return
                    answers[question] = answer.strip()

                await ack()

                # Submit standup
                from src.services.standup_service import StandupService

                standup_service = StandupService(db)

                # Determine thread_ts from private_metadata if available
                thread_ts = view.get("private_metadata")

                await standup_service.submit_standup(
                    schedule_id=schedule_id,
                    user_id=user_id,
                    channel_id=schedule.channel_id,
                    answers=answers,
                    thread_ts=thread_ts,
                    client=client,
                    existing_response_id=response_id,
                )

            except Exception as e:
                logger.error(f"Error submitting standup: {e}", exc_info=True)
                await client.chat_postEphemeral(
                    channel=user_id,
                    user=user_id,
                    text="❌ An error occurred submitting your standup. Please try again.",
                )
            finally:
                db.close()

        except Exception as e:
            logger.error(f"Error processing standup submission: {e}", exc_info=True)
            await ack()
            return

    @app.view("pto_modal")
    async def handle_pto_submission(ack, body, client, view):
        """Handle PTO modal submission."""
        user_id = body["user"]["id"]

        # Extract values from modal
        values = view["state"]["values"]

        try:
            start_date_str = values["start_date"]["start_date_picker"][
                "selected_date"
            ]
            end_date_str = values["end_date"]["end_date_picker"]["selected_date"]
            note = values["note"]["note_input"].get("value", "")
            channels = values["channels"]["channels_select"]["selected_conversations"]

            # Validation
            errors = {}

            if not start_date_str:
                errors["start_date"] = "Start date is required"
            if not end_date_str:
                errors["end_date"] = "End date is required"
            if not channels:
                errors["channels"] = "At least one channel must be selected"

            if start_date_str and end_date_str:
                start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
                end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
                today = datetime.now().date()

                if start_date < today:
                    errors["start_date"] = "Start date cannot be in the past"
                if end_date < start_date:
                    errors["end_date"] = "End date must be after start date"

            if errors:
                await ack(response_action="errors", errors=errors)
                return

            await ack()

            # Get user info
            user_info = await client.users_info(user=user_id)
            user_name = user_info["user"]["real_name"] or user_info["user"]["name"]

            # Create PTO
            db = SessionLocal()
            try:
                pto_service = PTOService(db)

                pto = pto_service.create_pto(
                    user_id=user_id,
                    user_name=user_name,
                    start_date=start_date,
                    end_date=end_date,
                    note=note if note else None,
                    announcement_channels=channels,
                )

                # Format date range for confirmation
                from src.utils.formatters import format_date_range, format_channel_list

                date_range = format_date_range(start_date_str, end_date_str)
                channels_text = format_channel_list(channels)

                await client.chat_postEphemeral(
                    channel=user_id,
                    user=user_id,
                    text=f"✅ PTO scheduled for {date_range}\nAnnouncements will be posted to: {channels_text}",
                )

            except Exception as e:
                logger.error(f"Error creating PTO: {e}", exc_info=True)
                await client.chat_postEphemeral(
                    channel=user_id,
                    user=user_id,
                    text="❌ An error occurred creating your PTO entry. Please try again.",
                )
            finally:
                db.close()

        except Exception as e:
            logger.error(f"Error processing PTO modal: {e}", exc_info=True)
            await ack()
            return

    @app.view(re.compile(r"edit_pto_modal\|\d+"))
    async def handle_edit_pto_submission(ack, body, client, view):
        """Handle edit PTO modal submission."""
        user_id = body["user"]["id"]

        # Extract PTO ID from callback_id
        callback_id = view["callback_id"]
        pto_id = int(callback_id.split("|")[1])

        # Extract values from modal
        values = view["state"]["values"]

        try:
            start_date_str = values["start_date"]["start_date_picker"][
                "selected_date"
            ]
            end_date_str = values["end_date"]["end_date_picker"]["selected_date"]
            note = values["note"]["note_input"].get("value", "")
            channels = values["channels"]["channels_select"]["selected_conversations"]

            # Validation
            errors = {}

            if not start_date_str:
                errors["start_date"] = "Start date is required"
            if not end_date_str:
                errors["end_date"] = "End date is required"
            if not channels:
                errors["channels"] = "At least one channel must be selected"

            if start_date_str and end_date_str:
                start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
                end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
                today = datetime.now().date()

                if start_date < today:
                    errors["start_date"] = "Start date cannot be in the past"
                if end_date < start_date:
                    errors["end_date"] = "End date must be after start date"

            if errors:
                await ack(response_action="errors", errors=errors)
                return

            await ack(response_action="clear")

            # Update PTO
            db = SessionLocal()
            try:
                pto_service = PTOService(db)

                pto = pto_service.update_pto(
                    pto_id=pto_id,
                    start_date=start_date,
                    end_date=end_date,
                    note=note if note else None,
                    announcement_channels=channels,
                )

                if pto:
                    # Format date range for confirmation
                    from src.utils.formatters import format_date_range, format_channel_list

                    date_range = format_date_range(start_date_str, end_date_str)
                    channels_text = format_channel_list(channels)

                    await client.chat_postEphemeral(
                        channel=user_id,
                        user=user_id,
                        text=f"✅ PTO updated for {date_range}\nAnnouncements will be posted to: {channels_text}",
                    )
                else:
                    await client.chat_postEphemeral(
                        channel=user_id,
                        user=user_id,
                        text="❌ PTO entry not found.",
                    )

            except Exception as e:
                logger.error(f"Error updating PTO: {e}", exc_info=True)
                await client.chat_postEphemeral(
                    channel=user_id,
                    user=user_id,
                    text="❌ An error occurred updating your PTO entry. Please try again.",
                )
            finally:
                db.close()

        except Exception as e:
            logger.error(f"Error processing edit PTO modal: {e}", exc_info=True)
            await ack()
            return
