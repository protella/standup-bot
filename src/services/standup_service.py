"""Standup service for posting prompts and handling submissions."""
from typing import Optional, Dict, List
from datetime import datetime, date
from sqlalchemy.orm import Session
from slack_sdk.web.async_client import AsyncWebClient
from slack_sdk.errors import SlackApiError
from src.models.standup_schedule import StandupSchedule
from src.models.standup_response import StandupResponse
from src.utils.blocks import build_standup_prompt_message
from src.utils.formatters import format_standup_response
from src.utils.logger import get_logger

logger = get_logger(__name__)


class StandupService:
    """Handles standup prompt posting and response submissions."""

    def __init__(self, db: Session):
        self.db = db

    async def post_standup_prompt(
        self, schedule: StandupSchedule, client: AsyncWebClient
    ) -> Optional[str]:
        """
        Post standup prompt to channel.

        Args:
            schedule: StandupSchedule instance
            client: Slack AsyncWebClient

        Returns:
            Message timestamp (thread_ts for thread mode) or None on error
        """
        try:
            # Get current date in schedule's timezone
            from src.utils.timezone import get_current_date

            date_str = get_current_date(schedule.timezone)

            # Build initial message (without thread_ts in button)
            message = build_standup_prompt_message(
                schedule_id=schedule.id,
                mention_here=schedule.mention_here,
                date=date_str,
                channel_id=schedule.channel_id,
                thread_ts=None,  # Will be set after posting
            )

            # Post to channel
            response = await client.chat_postMessage(
                channel=schedule.channel_id,
                text=message["text"],
                blocks=message["blocks"],
            )

            # For thread mode, update the message with the correct thread_ts in the button
            thread_ts = response["ts"] if schedule.post_location == "thread" else None

            if thread_ts:
                # Rebuild message with thread_ts in button value
                updated_message = build_standup_prompt_message(
                    schedule_id=schedule.id,
                    mention_here=schedule.mention_here,
                    date=date_str,
                    channel_id=schedule.channel_id,
                    thread_ts=thread_ts,
                )

                # Update the posted message
                await client.chat_update(
                    channel=schedule.channel_id,
                    ts=response["ts"],
                    text=updated_message["text"],
                    blocks=updated_message["blocks"],
                )

            logger.info(
                f"Posted standup prompt: schedule_id={schedule.id}, "
                f"channel={schedule.channel_id}, thread_ts={thread_ts}"
            )

            return thread_ts

        except SlackApiError as e:
            error_code = e.response.get("error", "")
            logger.error(
                f"Slack API error posting standup: {error_code}, "
                f"schedule_id={schedule.id}"
            )
            raise

    def get_existing_submission(
        self, schedule_id: int, user_id: str, date_str: str
    ) -> Optional[StandupResponse]:
        """
        Check if user already submitted standup today.

        Args:
            schedule_id: Schedule ID
            user_id: Slack user ID
            date_str: Date string in format "YYYY-MM-DD" (in schedule's local timezone)

        Returns:
            StandupResponse instance or None
        """
        import pytz

        # Get schedule to determine timezone
        schedule = (
            self.db.query(StandupSchedule)
            .filter(StandupSchedule.id == schedule_id)
            .first()
        )

        if not schedule:
            return None

        # Parse date and create timezone-aware datetimes
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        tz = pytz.timezone(schedule.timezone)

        # Create start and end of day in schedule's timezone
        start_of_day_local = tz.localize(
            datetime.combine(target_date, datetime.min.time())
        )
        end_of_day_local = tz.localize(
            datetime.combine(target_date, datetime.max.time())
        )

        # Convert to UTC for database comparison
        start_of_day_utc = start_of_day_local.astimezone(pytz.UTC).replace(tzinfo=None)
        end_of_day_utc = end_of_day_local.astimezone(pytz.UTC).replace(tzinfo=None)

        response = (
            self.db.query(StandupResponse)
            .filter(
                StandupResponse.schedule_id == schedule_id,
                StandupResponse.user_id == user_id,
                StandupResponse.submitted_at >= start_of_day_utc,
                StandupResponse.submitted_at <= end_of_day_utc,
            )
            .first()
        )

        return response

    async def submit_standup(
        self,
        schedule_id: int,
        user_id: str,
        channel_id: str,
        answers: Dict[str, str],
        thread_ts: Optional[str],
        client: AsyncWebClient,
        existing_response_id: Optional[int] = None,
    ) -> StandupResponse:
        """
        Submit or update standup response.

        Args:
            schedule_id: Schedule ID
            user_id: Slack user ID
            channel_id: Slack channel ID
            answers: Dict mapping questions to answers
            thread_ts: Thread timestamp (for thread mode)
            client: Slack AsyncWebClient
            existing_response_id: If updating, the existing response ID

        Returns:
            StandupResponse instance
        """
        # Get schedule
        from src.services.schedule_manager import ScheduleManager

        schedule_mgr = ScheduleManager(self.db)
        schedule = schedule_mgr.get_schedule_by_id(schedule_id)

        if not schedule:
            raise ValueError(f"Schedule {schedule_id} not found")

        is_edit = existing_response_id is not None

        if is_edit:
            # Update existing response
            response = (
                self.db.query(StandupResponse)
                .filter(StandupResponse.id == existing_response_id)
                .first()
            )
            if not response:
                raise ValueError(f"Response {existing_response_id} not found")

            response.answers = answers
            response.submitted_at = datetime.utcnow()
        else:
            # Create new response
            response = StandupResponse(
                schedule_id=schedule_id,
                user_id=user_id,
                channel_id=channel_id,
                thread_ts=thread_ts,
                answers=answers,
            )
            self.db.add(response)

        self.db.commit()
        self.db.refresh(response)

        # Format and post response to Slack
        formatted_message = format_standup_response(
            user_id=user_id,
            questions=schedule.questions,
            answers=answers,
            is_edited=is_edit,
        )

        try:
            if is_edit and response.message_ts:
                # Update existing message
                await client.chat_update(
                    channel=channel_id,
                    ts=response.message_ts,
                    text=formatted_message,
                )
                logger.info(
                    f"Updated standup response: schedule_id={schedule_id}, "
                    f"user_id={user_id}, message_ts={response.message_ts}"
                )
            else:
                # Post new message
                if schedule.post_location == "thread" and thread_ts:
                    # Post in thread
                    slack_response = await client.chat_postMessage(
                        channel=channel_id, text=formatted_message, thread_ts=thread_ts
                    )
                else:
                    # Post in channel
                    slack_response = await client.chat_postMessage(
                        channel=channel_id, text=formatted_message
                    )

                # Store message timestamp for future edits
                response.message_ts = slack_response["ts"]
                self.db.commit()

                logger.info(
                    f"Posted standup response: schedule_id={schedule_id}, "
                    f"user_id={user_id}, message_ts={response.message_ts}"
                )

        except SlackApiError as e:
            error_code = e.response.get("error", "")
            logger.error(
                f"Slack API error posting standup response: {error_code}, "
                f"schedule_id={schedule_id}"
            )
            # Don't raise - response is saved even if posting fails

        return response
