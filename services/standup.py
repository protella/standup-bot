"""
Business logic for standup operations.
"""
import logging
from datetime import datetime
from models.database import get_db_session
from models.schemas import StandupSchedule, StandupResponse
from utils.timezone import convert_time_to_utc, convert_time_from_utc, parse_time_input

logger = logging.getLogger(__name__)


def create_standup_schedule(channel_id, creator_user_id, schedule_data):
    """
    Create a new standup schedule.

    Args:
        channel_id: Slack channel ID
        creator_user_id: Slack user ID of creator
        schedule_data: Dict with schedule configuration
            - name: Schedule name/label
            - schedule_time: Time in local timezone (HH:MM)
            - timezone: Timezone string
            - active_days: List of day integers [0-6]
            - post_location: "channel" or "thread"
            - mention_here: Boolean
            - questions: List of question strings

    Returns:
        StandupSchedule model instance
    """
    # Validate and parse time
    parse_time_input(schedule_data["schedule_time"])

    # Convert local time to UTC
    utc_time = convert_time_to_utc(
        schedule_data["schedule_time"],
        schedule_data["timezone"]
    )

    with get_db_session() as session:
        schedule = StandupSchedule(
            name=schedule_data["name"],
            channel_id=channel_id,
            creator_user_id=creator_user_id,
            schedule_time=utc_time,
            timezone=schedule_data["timezone"],
            active_days=schedule_data["active_days"],
            post_location=schedule_data["post_location"],
            mention_here=schedule_data.get("mention_here", False),
            questions=schedule_data["questions"],
            is_active=True
        )
        session.add(schedule)
        session.flush()
        schedule_id = schedule.id

        # Expunge to detach from session before closing
        session.expunge(schedule)

    logger.info(f"Created standup schedule {schedule_id} for channel {channel_id}")
    return schedule


def get_user_schedules(user_id, channel_id=None):
    """
    Get all schedules created by a user, optionally filtered by channel.

    Args:
        user_id: Slack user ID
        channel_id: Optional channel ID to filter by

    Returns:
        List of StandupSchedule instances
    """
    with get_db_session() as session:
        query = session.query(StandupSchedule).filter(
            StandupSchedule.creator_user_id == user_id
        )

        if channel_id:
            query = query.filter(StandupSchedule.channel_id == channel_id)

        schedules = query.order_by(StandupSchedule.created_at.desc()).all()

        # Detach from session to use outside context
        session.expunge_all()
        return schedules


def get_schedule_by_id(schedule_id):
    """
    Get a schedule by ID.

    Args:
        schedule_id: Schedule database ID

    Returns:
        StandupSchedule instance or None
    """
    with get_db_session() as session:
        schedule = session.query(StandupSchedule).filter(
            StandupSchedule.id == schedule_id
        ).first()

        if schedule:
            session.expunge(schedule)
        return schedule


def update_standup_schedule(schedule_id, schedule_data):
    """
    Update an existing standup schedule.

    Args:
        schedule_id: Schedule database ID
        schedule_data: Dict with updated configuration

    Returns:
        Updated StandupSchedule instance
    """
    # Validate and parse time
    parse_time_input(schedule_data["schedule_time"])

    # Convert local time to UTC
    utc_time = convert_time_to_utc(
        schedule_data["schedule_time"],
        schedule_data["timezone"]
    )

    with get_db_session() as session:
        schedule = session.query(StandupSchedule).filter(
            StandupSchedule.id == schedule_id
        ).first()

        if not schedule:
            raise ValueError(f"Schedule {schedule_id} not found")

        schedule.name = schedule_data["name"]
        schedule.schedule_time = utc_time
        schedule.timezone = schedule_data["timezone"]
        schedule.active_days = schedule_data["active_days"]
        schedule.post_location = schedule_data["post_location"]
        schedule.mention_here = schedule_data.get("mention_here", False)
        schedule.questions = schedule_data["questions"]
        schedule.updated_at = datetime.utcnow()

        session.flush()
        session.expunge(schedule)

    logger.info(f"Updated standup schedule {schedule_id}")
    return schedule


def toggle_schedule_active(schedule_id):
    """
    Toggle a schedule's active status.

    Args:
        schedule_id: Schedule database ID

    Returns:
        Updated StandupSchedule instance
    """
    with get_db_session() as session:
        schedule = session.query(StandupSchedule).filter(
            StandupSchedule.id == schedule_id
        ).first()

        if not schedule:
            raise ValueError(f"Schedule {schedule_id} not found")

        schedule.is_active = not schedule.is_active
        schedule.updated_at = datetime.utcnow()

        new_status = schedule.is_active
        session.flush()
        session.expunge(schedule)

    logger.info(f"Toggled schedule {schedule_id} active status to {new_status}")
    return schedule


def delete_standup_schedule(schedule_id):
    """
    Delete a standup schedule.

    Args:
        schedule_id: Schedule database ID

    Returns:
        True if deleted successfully
    """
    with get_db_session() as session:
        schedule = session.query(StandupSchedule).filter(
            StandupSchedule.id == schedule_id
        ).first()

        if not schedule:
            raise ValueError(f"Schedule {schedule_id} not found")

        session.delete(schedule)

    logger.info(f"Deleted standup schedule {schedule_id}")
    return True


def get_user_response_today(schedule_id, user_id):
    """
    Get user's standup response for today if it exists.

    Args:
        schedule_id: Schedule database ID
        user_id: Slack user ID

    Returns:
        StandupResponse instance or None
    """
    from datetime import datetime, time

    with get_db_session() as session:
        # Get start and end of today in UTC
        today_start = datetime.combine(datetime.utcnow().date(), time.min)
        today_end = datetime.combine(datetime.utcnow().date(), time.max)

        response = session.query(StandupResponse).filter(
            StandupResponse.schedule_id == schedule_id,
            StandupResponse.user_id == user_id,
            StandupResponse.submitted_at >= today_start,
            StandupResponse.submitted_at <= today_end
        ).order_by(StandupResponse.submitted_at.desc()).first()

        if response:
            session.expunge(response)
        return response


def save_standup_response(schedule_id, user_id, channel_id, answers, thread_ts=None, response_id=None):
    """
    Save or update a user's standup response.

    Args:
        schedule_id: Schedule database ID
        user_id: Slack user ID
        channel_id: Slack channel ID
        answers: Dict mapping questions to answers
        thread_ts: Optional thread timestamp
        response_id: Optional existing response ID to update

    Returns:
        StandupResponse instance
    """
    with get_db_session() as session:
        if response_id:
            # Update existing response
            response = session.query(StandupResponse).filter(
                StandupResponse.id == response_id
            ).first()

            if response:
                response.answers = answers
                response.submitted_at = datetime.utcnow()
                session.flush()
                session.expunge(response)
                logger.info(f"Updated standup response {response_id} for user {user_id}")
                return response

        # Create new response
        response = StandupResponse(
            schedule_id=schedule_id,
            user_id=user_id,
            channel_id=channel_id,
            thread_ts=thread_ts,
            answers=answers
        )
        session.add(response)
        session.flush()
        response_id = response.id
        session.expunge(response)

    logger.info(f"Saved standup response {response_id} for user {user_id}")
    return response


def get_all_active_schedules():
    """
    Get all active schedules for scheduler initialization.

    Returns:
        List of active StandupSchedule instances
    """
    with get_db_session() as session:
        schedules = session.query(StandupSchedule).filter(
            StandupSchedule.is_active == True
        ).all()

        session.expunge_all()
        return schedules
