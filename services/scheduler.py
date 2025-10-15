"""
Scheduler service for managing recurring tasks.
"""
import logging
from datetime import date
from apscheduler.schedulers.blocking import BlockingScheduler
import threading
from apscheduler.triggers.cron import CronTrigger
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR, EVENT_JOB_MISSED
import config
from services import standup as standup_service
from services import pto as pto_service
from utils.blocks import build_standup_prompt_blocks, build_pto_announcement_blocks

logger = logging.getLogger(__name__)


def job_executed_listener(event):
    """Log when jobs execute successfully."""
    logger.info(f"✓ Job executed: {event.job_id}")


def job_error_listener(event):
    """Log when jobs fail."""
    logger.error(f"✗ Job error: {event.job_id} - {event.exception}")


def job_missed_listener(event):
    """Log when jobs are missed."""
    logger.warning(f"⚠ Job missed: {event.job_id}")

# Global scheduler instance
scheduler = None
scheduler_thread = None

# Global slack client (will be set by app.py)
slack_client = None


def set_slack_client(client):
    """Set the Slack client for posting messages."""
    global slack_client
    slack_client = client


def _run_scheduler():
    """Run BlockingScheduler in dedicated thread."""
    global scheduler
    try:
        logger.info("Scheduler thread starting...")
        scheduler.start()  # This blocks until scheduler.shutdown()
        logger.info("Scheduler thread stopped")
    except Exception as e:
        logger.error(f"Scheduler thread error: {e}", exc_info=True)


def init_scheduler():
    """
    Initialize and start the APScheduler in a dedicated thread.
    """
    global scheduler, scheduler_thread

    if scheduler is not None:
        logger.warning("Scheduler already initialized")
        return scheduler

    # Configure scheduler with proper settings for reliable execution
    from apscheduler.executors.pool import ThreadPoolExecutor
    from apscheduler.jobstores.memory import MemoryJobStore

    jobstores = {
        'default': MemoryJobStore()
    }

    executors = {
        'default': ThreadPoolExecutor(10)  # Up to 10 concurrent job threads
    }

    job_defaults = {
        'coalesce': True,  # Combine multiple missed executions into one
        'max_instances': 3,  # Allow up to 3 instances of same job to run concurrently
        'misfire_grace_time': 15  # Only fire jobs up to 15 seconds late
    }

    # Use BlockingScheduler in dedicated thread for more reliable execution
    scheduler = BlockingScheduler(
        jobstores=jobstores,
        executors=executors,
        job_defaults=job_defaults
    )

    # Add event listeners for debugging
    scheduler.add_listener(job_executed_listener, EVENT_JOB_EXECUTED)
    scheduler.add_listener(job_error_listener, EVENT_JOB_ERROR)
    scheduler.add_listener(job_missed_listener, EVENT_JOB_MISSED)

    logger.info(f"Scheduler timezone: {scheduler.timezone}")

    # Load all active standup schedules from database and add jobs
    try:
        schedules = standup_service.get_all_active_schedules()
        for schedule in schedules:
            add_standup_job(
                schedule_id=schedule.id,
                schedule_time_utc=schedule.schedule_time,
                active_days=schedule.active_days
            )
        logger.info(f"Loaded {len(schedules)} active standup schedules")
    except Exception as e:
        logger.error(f"Error loading standup schedules: {e}", exc_info=True)

    # Add daily PTO announcement job
    try:
        add_daily_pto_job()
        logger.info("Added daily PTO announcement job")
    except Exception as e:
        logger.error(f"Error adding PTO job: {e}", exc_info=True)

    # Start scheduler in dedicated daemon thread
    scheduler_thread = threading.Thread(target=_run_scheduler, daemon=True, name="APScheduler")
    scheduler_thread.start()
    logger.info("Scheduler started in dedicated thread")

    return scheduler


def stop_scheduler():
    """
    Shutdown the scheduler gracefully.
    """
    global scheduler

    if scheduler is not None:
        scheduler.shutdown(wait=True)
        logger.info("Scheduler stopped")


def add_standup_job(schedule_id, schedule_time_utc, active_days):
    """
    Add a recurring standup job to the scheduler.

    Args:
        schedule_id: Unique schedule ID
        schedule_time_utc: Time in UTC (HH:MM format)
        active_days: List of weekday integers [0-6], 0=Monday

    Returns:
        Job ID
    """
    global scheduler

    if scheduler is None:
        logger.error("Scheduler not initialized")
        return None

    # Parse time
    hour, minute = map(int, schedule_time_utc.split(":"))

    # Convert day numbers to cron format (0=Mon in our system, 0=Mon in APScheduler)
    # APScheduler uses 0=Monday, 6=Sunday which matches our system
    day_of_week = ",".join(map(str, sorted(active_days)))

    # Create cron trigger
    trigger = CronTrigger(
        day_of_week=day_of_week,
        hour=hour,
        minute=minute,
        timezone="UTC"
    )

    # Add job
    job_id = f"standup_{schedule_id}"
    job = scheduler.add_job(
        trigger_standup_prompt,
        trigger=trigger,
        args=[schedule_id],
        id=job_id,
        replace_existing=True
    )

    logger.info(f"Added standup job {job_id} for {schedule_time_utc} UTC on days {day_of_week}")

    # Get next run time if scheduler is running
    if scheduler.running:
        next_run = scheduler.get_job(job_id).next_run_time
        logger.info(f"Job next run time: {next_run}")

    logger.info(f"Total scheduler jobs: {len(scheduler.get_jobs())}")
    return job_id


def remove_standup_job(schedule_id):
    """
    Remove a standup job from the scheduler.

    Args:
        schedule_id: Schedule ID to remove
    """
    global scheduler

    if scheduler is None:
        logger.warning("Scheduler not initialized")
        return

    job_id = f"standup_{schedule_id}"

    try:
        scheduler.remove_job(job_id)
        logger.info(f"Removed standup job {job_id}")
    except Exception as e:
        logger.warning(f"Could not remove job {job_id}: {e}")


def add_daily_pto_job():
    """
    Add daily PTO announcement job to the scheduler.
    """
    global scheduler

    if scheduler is None:
        logger.error("Scheduler not initialized")
        return

    # Parse WORKDAY_START_TIME
    hour, minute = map(int, config.WORKDAY_START_TIME.split(":"))

    # Create daily trigger
    trigger = CronTrigger(
        hour=hour,
        minute=minute,
        timezone=config.DEFAULT_TIMEZONE
    )

    # Add job
    scheduler.add_job(
        trigger_daily_pto_announcement,
        trigger=trigger,
        id="daily_pto_announcement",
        replace_existing=True
    )

    logger.info(f"Added daily PTO announcement job at {config.WORKDAY_START_TIME} {config.DEFAULT_TIMEZONE}")


def trigger_standup_prompt(schedule_id):
    """
    Callback function for standup schedule trigger.
    Posts the standup prompt to the channel.

    Args:
        schedule_id: Schedule database ID
    """
    global slack_client

    logger.info(f"=== STANDUP JOB TRIGGERED === Schedule ID: {schedule_id}")
    logger.info(f"Slack client available: {slack_client is not None}")

    if slack_client is None:
        logger.error("Slack client not set")
        return

    try:
        # Load schedule from database
        schedule = standup_service.get_schedule_by_id(schedule_id)

        if not schedule or not schedule.is_active:
            logger.warning(f"Schedule {schedule_id} not found or inactive")
            return

        # Build standup prompt blocks with today's date
        from datetime import datetime
        post_date = datetime.utcnow().date().isoformat()
        blocks = build_standup_prompt_blocks(mention_here=schedule.mention_here, post_date=post_date)

        # Post to channel
        response = slack_client.chat_postMessage(
            channel=schedule.channel_id,
            blocks=blocks,
            text="Daily Standup Time!"
        )

        message_ts = response["ts"]

        # If threading, we could store message_ts in schedule for future reference
        # For now, users can submit from any standup prompt in the channel

        logger.info(f"Posted standup prompt for schedule {schedule_id} in channel {schedule.channel_id}")

    except Exception as e:
        from slack_sdk.errors import SlackApiError

        # If channel not found, deactivate the schedule
        if isinstance(e, SlackApiError) and e.response.get("error") == "channel_not_found":
            logger.warning(f"Channel not found for schedule {schedule_id}, deactivating schedule")
            try:
                standup_service.delete_schedule(schedule_id)
                remove_standup_job(schedule_id)
                logger.info(f"Deactivated orphaned schedule {schedule_id}")
            except Exception as cleanup_error:
                logger.error(f"Failed to cleanup schedule {schedule_id}: {cleanup_error}")
        else:
            logger.error(f"Error triggering standup for schedule {schedule_id}: {e}", exc_info=True)


def trigger_daily_pto_announcement():
    """
    Callback function for daily PTO announcements.
    Posts PTO announcements to all configured channels.
    """
    global slack_client

    logger.info("Daily PTO announcement triggered")

    if slack_client is None:
        logger.error("Slack client not set")
        return

    try:
        # Get today's date
        today = date.today()

        # Get PTO entries for today grouped by channel
        channel_users = pto_service.get_pto_for_date(today)

        if not channel_users:
            logger.info("No PTO entries for today")
            return

        # Post announcement to each channel
        for channel_id, users in channel_users.items():
            try:
                blocks = build_pto_announcement_blocks(users)

                slack_client.chat_postMessage(
                    channel=channel_id,
                    blocks=blocks,
                    text="Out of Office Today"
                )

                logger.info(f"Posted PTO announcement to channel {channel_id} ({len(users)} users out)")

            except Exception as e:
                logger.error(f"Error posting PTO announcement to {channel_id}: {e}", exc_info=True)

    except Exception as e:
        logger.error(f"Error in daily PTO announcement: {e}", exc_info=True)
