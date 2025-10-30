"""Schedule manager service for CRUD operations on standup schedules."""
from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from src.models.standup_schedule import StandupSchedule
from src.utils.timezone import convert_local_to_utc
from src.utils.logger import get_logger

logger = get_logger(__name__)


class ScheduleManager:
    """Manages standup schedule CRUD operations."""

    def __init__(self, db: Session):
        self.db = db

    def create_schedule(
        self,
        name: str,
        channel_id: str,
        creator_user_id: str,
        local_time: str,
        timezone: str,
        active_days: List[int],
        questions: List[str],
        post_location: str,
        mention_here: bool,
    ) -> StandupSchedule:
        """
        Create a new standup schedule.

        Args:
            name: User-friendly name for the schedule
            channel_id: Slack channel ID
            creator_user_id: Slack user ID of creator
            local_time: Time in format "10:00 AM" (local timezone)
            timezone: Timezone name (e.g., "America/Chicago")
            active_days: List of active days (0=Monday, 6=Sunday)
            questions: List of standup questions
            post_location: "channel" or "thread"
            mention_here: Whether to mention @here

        Returns:
            Created StandupSchedule instance
        """
        # Convert local time to UTC for storage
        utc_time = convert_local_to_utc(local_time, timezone)

        schedule = StandupSchedule(
            name=name,
            channel_id=channel_id,
            creator_user_id=creator_user_id,
            schedule_time=utc_time,
            timezone=timezone,
            active_days=active_days,
            questions=questions,
            post_location=post_location,
            mention_here=mention_here,
            is_active=True,
        )

        self.db.add(schedule)
        self.db.commit()
        self.db.refresh(schedule)

        logger.info(
            f"Created standup schedule: id={schedule.id}, name={name}, "
            f"channel={channel_id}, time={utc_time} UTC"
        )

        return schedule

    def get_schedule_by_id(self, schedule_id: int) -> Optional[StandupSchedule]:
        """Get schedule by ID."""
        return (
            self.db.query(StandupSchedule)
            .filter(StandupSchedule.id == schedule_id)
            .first()
        )

    def get_schedules_for_user(
        self, user_id: str, channel_id: str
    ) -> List[StandupSchedule]:
        """
        Get all schedules created by user in a specific channel.

        Args:
            user_id: Slack user ID
            channel_id: Slack channel ID

        Returns:
            List of StandupSchedule instances
        """
        schedules = (
            self.db.query(StandupSchedule)
            .filter(
                StandupSchedule.creator_user_id == user_id,
                StandupSchedule.channel_id == channel_id,
            )
            .order_by(StandupSchedule.created_at)
            .all()
        )

        return schedules

    def update_schedule(
        self,
        schedule_id: int,
        name: Optional[str] = None,
        local_time: Optional[str] = None,
        timezone: Optional[str] = None,
        active_days: Optional[List[int]] = None,
        questions: Optional[List[str]] = None,
        post_location: Optional[str] = None,
        mention_here: Optional[bool] = None,
    ) -> Optional[StandupSchedule]:
        """
        Update an existing schedule.

        Args:
            schedule_id: Schedule ID to update
            **kwargs: Fields to update

        Returns:
            Updated StandupSchedule instance or None if not found
        """
        schedule = self.get_schedule_by_id(schedule_id)
        if not schedule:
            return None

        if name is not None:
            schedule.name = name
        if local_time is not None and timezone is not None:
            # Convert local time to UTC
            schedule.schedule_time = convert_local_to_utc(local_time, timezone)
            schedule.timezone = timezone
        if active_days is not None:
            schedule.active_days = active_days
        if questions is not None:
            schedule.questions = questions
        if post_location is not None:
            schedule.post_location = post_location
        if mention_here is not None:
            schedule.mention_here = mention_here

        schedule.updated_at = datetime.utcnow()

        self.db.commit()
        self.db.refresh(schedule)

        logger.info(f"Updated standup schedule: id={schedule_id}")

        return schedule

    def toggle_schedule(self, schedule_id: int) -> Optional[StandupSchedule]:
        """
        Toggle schedule active status (pause/resume).

        Args:
            schedule_id: Schedule ID to toggle

        Returns:
            Updated StandupSchedule instance or None if not found
        """
        schedule = self.get_schedule_by_id(schedule_id)
        if not schedule:
            return None

        schedule.is_active = not schedule.is_active
        schedule.updated_at = datetime.utcnow()

        self.db.commit()
        self.db.refresh(schedule)

        status = "active" if schedule.is_active else "paused"
        logger.info(f"Toggled standup schedule: id={schedule_id}, now {status}")

        return schedule

    def delete_schedule(self, schedule_id: int) -> bool:
        """
        Delete a schedule and all associated responses.

        Args:
            schedule_id: Schedule ID to delete

        Returns:
            True if deleted, False if not found
        """
        schedule = self.get_schedule_by_id(schedule_id)
        if not schedule:
            return False

        self.db.delete(schedule)
        self.db.commit()

        logger.info(f"Deleted standup schedule: id={schedule_id}")

        return True

    def get_all_active_schedules(self) -> List[StandupSchedule]:
        """
        Get all active schedules (for scheduler).

        Returns:
            List of active StandupSchedule instances
        """
        schedules = (
            self.db.query(StandupSchedule)
            .filter(StandupSchedule.is_active == True)
            .all()
        )

        return schedules
