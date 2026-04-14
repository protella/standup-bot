"""Custom asyncio-based polling scheduler - the heart of V2's reliability."""
import asyncio
from datetime import datetime
from typing import List
import pytz
from slack_sdk.web.async_client import AsyncWebClient
from slack_sdk.errors import SlackApiError
from sqlalchemy.orm import Session
from src.models.standup_schedule import StandupSchedule
from src.models.job_execution_log import JobExecutionLog, PTOExecutionLog
from src.services.standup_service import StandupService
from src.services.schedule_manager import ScheduleManager
from src.services.pto_service import PTOService
from src.database import SessionLocal
from src.config import SCHEDULER_POLL_INTERVAL, DEFAULT_TIMEZONE, WORKDAY_START_TIME
from src.utils.timezone import get_current_weekday, get_current_date
from src.utils.logger import get_logger
from src.utils.retry import retry_on_connection_error

logger = get_logger(__name__)


async def get_due_standup_jobs(db: Session) -> List[StandupSchedule]:
    """
    Find all schedules that should fire right now.

    Criteria:
    1. Schedule is active (is_active=True)
    2. Current UTC time matches schedule_time (same minute)
    3. Current day (in schedule's timezone) is in active_days
    4. Not already executed today (check job_execution_log)

    Returns:
        List of StandupSchedule instances that should fire
    """
    current_time_utc = datetime.now(pytz.UTC)
    current_minute = current_time_utc.strftime("%H:%M")

    # Query active schedules matching current minute
    schedules = (
        db.query(StandupSchedule)
        .filter(
            StandupSchedule.is_active == True,
            StandupSchedule.schedule_time == current_minute,
        )
        .all()
    )

    due_jobs = []

    for schedule in schedules:
        # Check if today (in schedule's timezone) is an active day
        local_weekday = get_current_weekday(schedule.timezone)

        if local_weekday not in schedule.active_days:
            continue

        # Check if already executed today
        today_str = get_current_date(schedule.timezone)
        already_executed = (
            db.query(JobExecutionLog)
            .filter(
                JobExecutionLog.schedule_id == schedule.id,
                JobExecutionLog.execution_date == today_str,
            )
            .first()
        )

        if already_executed:
            continue

        due_jobs.append(schedule)

    return due_jobs


async def log_execution(db: Session, schedule_id: int, date: str):
    """
    Log job execution to prevent duplicate firing.

    Args:
        db: Database session
        schedule_id: Schedule ID
        date: Date string in format "YYYY-MM-DD"
    """
    execution = JobExecutionLog(
        schedule_id=schedule_id,
        execution_date=date,
        executed_at=datetime.now(pytz.UTC),
    )
    db.add(execution)
    db.commit()


async def fire_standup_job(schedule: StandupSchedule, client: AsyncWebClient):
    """
    Fire a single standup job.

    Steps:
    1. Log execution to prevent double-firing
    2. Post standup prompt to channel
    3. Handle errors gracefully

    Args:
        schedule: StandupSchedule instance
        client: Slack AsyncWebClient
    """
    db = SessionLocal()

    try:
        logger.info(f"=== STANDUP JOB TRIGGERED === Schedule ID: {schedule.id}")

        # Get current date in schedule's timezone
        today_str = get_current_date(schedule.timezone)

        # Log execution BEFORE posting (prevents double-fire on retry)
        await log_execution(db, schedule.id, today_str)

        # Post standup prompt with retry on transient connection errors.
        # log_execution above already reserved the slot, so if all retries
        # fail we lose this standup for the day — same as the pre-retry
        # behavior, just with a much wider blip-tolerance window.
        standup_service = StandupService(db)
        await retry_on_connection_error(
            lambda: standup_service.post_standup_prompt(schedule, client),
            description=f"standup post (schedule {schedule.id})",
        )

        logger.info(
            f"Posted standup prompt for schedule {schedule.id} in channel {schedule.channel_id}"
        )

    except SlackApiError as e:
        error_code = e.response.get("error", "")

        if error_code in ["channel_not_found", "not_in_channel", "is_archived"]:
            # Channel doesn't exist or bot not in channel - delete schedule
            logger.warning(
                f"Channel {schedule.channel_id} not accessible, deleting schedule {schedule.id}"
            )
            schedule_mgr = ScheduleManager(db)
            schedule_mgr.delete_schedule(schedule.id)
        else:
            logger.error(f"Slack API error posting standup: {error_code}")

    except Exception as e:
        logger.error(f"Error firing standup job {schedule.id}: {e}", exc_info=True)

    finally:
        db.close()


async def standup_scheduler_loop(client: AsyncWebClient):
    """
    Main scheduler loop that checks for due jobs every 30 seconds.

    This replaces APScheduler with a simple, reliable polling approach.

    Args:
        client: Slack AsyncWebClient
    """
    logger.info("Standup scheduler started")

    while True:
        try:
            db = SessionLocal()

            try:
                current_time_utc = datetime.now(pytz.UTC)

                # Find all jobs due now
                due_jobs = await get_due_standup_jobs(db)

                if due_jobs:
                    logger.info(
                        f"Scheduler tick: {current_time_utc.isoformat()}, "
                        f"found {len(due_jobs)} due jobs"
                    )

                    # Fire all due jobs concurrently
                    tasks = [fire_standup_job(job, client) for job in due_jobs]
                    await asyncio.gather(*tasks, return_exceptions=True)
                else:
                    # Only log every 10 minutes to reduce noise
                    if current_time_utc.minute % 10 == 0:
                        logger.debug(
                            f"Scheduler tick: {current_time_utc.isoformat()}, no due jobs"
                        )

            finally:
                db.close()

            # Sleep until next check (30 seconds)
            await asyncio.sleep(SCHEDULER_POLL_INTERVAL)

        except Exception as e:
            logger.error(f"Scheduler loop error: {e}", exc_info=True)
            await asyncio.sleep(SCHEDULER_POLL_INTERVAL)


async def check_pto_execution_log(db: Session, date: str) -> bool:
    """
    Check if PTO announcement already ran today.

    Args:
        db: Database session
        date: Date string in format "YYYY-MM-DD"

    Returns:
        True if already executed, False otherwise
    """
    exists = (
        db.query(PTOExecutionLog)
        .filter(PTOExecutionLog.execution_date == date)
        .first()
    )
    return exists is not None


async def log_pto_execution(db: Session, date: str):
    """
    Log PTO announcement execution.

    Args:
        db: Database session
        date: Date string in format "YYYY-MM-DD"
    """
    execution = PTOExecutionLog(
        execution_date=date, executed_at=datetime.now(pytz.UTC)
    )
    db.add(execution)
    db.commit()


async def pto_scheduler_loop(client: AsyncWebClient):
    """
    PTO announcement loop - runs once per day.

    Simpler than standup scheduler because it only fires once per day
    at a fixed time (configured in environment variables).

    Args:
        client: Slack AsyncWebClient
    """
    logger.info(f"PTO scheduler started - will fire at {WORKDAY_START_TIME} {DEFAULT_TIMEZONE}")

    default_tz = pytz.timezone(DEFAULT_TIMEZONE)
    target_hour, target_minute = map(int, WORKDAY_START_TIME.split(":"))

    while True:
        try:
            db = SessionLocal()

            try:
                # Check if we're at the target time (check current minute matches target)
                local_now = datetime.now(default_tz)
                current_time = local_now.strftime("%H:%M")
                target_time = f"{target_hour:02d}:{target_minute:02d}"

                if current_time == target_time:
                    today_str = local_now.strftime("%Y-%m-%d")

                    # Check if already announced today
                    if not await check_pto_execution_log(db, today_str):
                        logger.info(f"=== PTO ANNOUNCEMENT TRIGGERED === at {current_time} {DEFAULT_TIMEZONE}")
                        await log_pto_execution(db, today_str)

                        pto_service = PTOService(db)
                        await pto_service.post_daily_pto_announcements(client)
                    else:
                        logger.debug(f"PTO announcement already fired today ({today_str})")

            finally:
                db.close()

            # Sleep 30 seconds
            await asyncio.sleep(SCHEDULER_POLL_INTERVAL)

        except Exception as e:
            logger.error(f"PTO scheduler error: {e}", exc_info=True)
            await asyncio.sleep(SCHEDULER_POLL_INTERVAL)
