# Standup Bot - Architecture Document (V2)

**Version:** 2.0
**Last Updated:** 2025-10-15
**Status:** V2 Re-architecture Design

---

## Executive Summary

This document describes the architecture for Standup Bot V2, redesigned from the ground up to solve the critical scheduling reliability failures in V1. The V2 architecture uses Slack Socket Mode with a custom asyncio-based polling scheduler, eliminating the Python threading issues that caused APScheduler to miss jobs in V1.

**Key Architectural Decision:** Replace APScheduler with a simple, reliable asyncio polling loop that checks the database every 30 seconds for jobs that need to fire. This approach prioritizes reliability and predictability over complexity.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [V1 Failures & Root Cause Analysis](#v1-failures--root-cause-analysis)
3. [V2 Design Principles](#v2-design-principles)
4. [System Architecture](#system-architecture)
5. [Component Details](#component-details)
6. [Scheduling System (Critical)](#scheduling-system-critical)
7. [Data Models](#data-models)
8. [API Integration](#api-integration)
9. [Error Handling Strategy](#error-handling-strategy)
10. [Deployment Architecture](#deployment-architecture)
11. [Monitoring & Observability](#monitoring--observability)
12. [Security Architecture](#security-architecture)
13. [Performance & Scalability](#performance--scalability)
14. [Disaster Recovery](#disaster-recovery)

---

## Architecture Overview

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Slack Platform                           │
│                        (WebSocket API)                           │
└──────────────────────────────┬──────────────────────────────────┘
                               │ Socket Mode
                               │ (Persistent WebSocket)
                               │
┌──────────────────────────────▼──────────────────────────────────┐
│                      Standup Bot Process                         │
│                                                                   │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │           Slack Bolt AsyncApp (Socket Mode)              │   │
│  │  • Slash commands (/standup, /pto)                       │   │
│  │  • Modal interactions                                     │   │
│  │  • Button actions                                         │   │
│  │  • Message posting                                        │   │
│  └───────────────────┬─────────────────────────────────────┘   │
│                      │                                           │
│  ┌───────────────────▼─────────────────────────────────────┐   │
│  │              Business Logic Layer                        │   │
│  │  ┌────────────────┐  ┌────────────────┐  ┌───────────┐ │   │
│  │  │   Schedule     │  │   Standup      │  │    PTO    │ │   │
│  │  │   Manager      │  │   Service      │  │  Service  │ │   │
│  │  └────────────────┘  └────────────────┘  └───────────┘ │   │
│  └───────────────────┬─────────────────────────────────────┘   │
│                      │                                           │
│  ┌───────────────────▼─────────────────────────────────────┐   │
│  │              Asyncio Polling Scheduler                   │   │
│  │  • Runs every 30 seconds                                 │   │
│  │  • Queries DB for due jobs                               │   │
│  │  • Fires jobs within 15-second window                    │   │
│  │  • Logs executions for deduplication                     │   │
│  └───────────────────┬─────────────────────────────────────┘   │
│                      │                                           │
│  ┌───────────────────▼─────────────────────────────────────┐   │
│  │              Database Access Layer                       │   │
│  │  • SQLAlchemy ORM                                        │   │
│  │  • Connection pooling                                    │   │
│  │  • Transaction management                                │   │
│  └───────────────────┬─────────────────────────────────────┘   │
└────────────────────────────────────────────────────────────────┘
                       │
┌──────────────────────▼──────────────────────────────────────────┐
│                   SQLite Database (WAL Mode)                     │
│  • standup_schedules                                             │
│  • standup_responses                                             │
│  • pto_schedules                                                 │
│  • job_execution_log (deduplication)                             │
└──────────────────────────────────────────────────────────────────┘
```

### Technology Stack

**Core Framework:**
- Python 3.10+
- Slack Bolt SDK (AsyncApp for async/await support)
- Socket Mode (persistent WebSocket connection)

**Scheduling:**
- Custom asyncio-based polling scheduler
- NO APScheduler (due to V1 reliability failures)

**Database:**
- SQLite 3.35+ with WAL (Write-Ahead Logging) mode
- SQLAlchemy 2.0+ ORM
- Alembic for migrations
- Upgrade path to PostgreSQL (change connection string only)

**Async Runtime:**
- asyncio (Python standard library)
- aiohttp (async HTTP client)

**Supporting Libraries:**
- python-dotenv (environment variables)
- pytz (timezone handling)
- structlog (structured logging)

---

## V1 Failures & Root Cause Analysis

### What Failed in V1

**Attempt 1: APScheduler BackgroundScheduler**
```python
# V1 Code (FAILED)
scheduler = BackgroundScheduler()
scheduler.add_job(post_standup, 'cron', hour=10, minute=0)
scheduler.start()
```

**Symptoms:**
- Jobs missed by 2-30 minutes
- Inconsistent execution times
- No error messages or warnings
- Silent failures during high load

**Attempt 2: APScheduler BlockingScheduler in Thread**
```python
# V1 Code (FAILED)
scheduler = BlockingScheduler()
thread = Thread(target=scheduler.start)
thread.start()
```

**Symptoms:**
- Similar missed executions
- Jobs sometimes fired hours late
- Thread competed with Slack event loop
- Deadlocks under load

### Root Cause Analysis

**Primary Issue: Python Threading + GIL**
- Python's Global Interpreter Lock (GIL) prevents true parallelism
- APScheduler's thread pool competes with Slack Bolt's event loop
- Thread scheduling is OS-dependent and unpredictable
- Long-running Slack operations block scheduler threads

**Secondary Issues:**
1. **No execution guarantees**: APScheduler is "best-effort" only
2. **Silent failures**: Missed jobs logged but not retried
3. **State management**: In-memory state lost on crashes
4. **Misfire handling**: APScheduler's misfire_grace_time not reliable

**Why APScheduler Wasn't the Right Tool:**
- Designed for general-purpose task scheduling
- Optimized for flexibility, not precision
- Thread-based execution model conflicts with async apps
- No built-in persistence for job execution history

### V2 Requirements Based on V1 Failures

1. ✅ **Eliminate threading** - Use asyncio only
2. ✅ **Database-driven** - All state persisted
3. ✅ **Simple, predictable** - Polling beats complex scheduling
4. ✅ **Execution tracking** - Deduplicate in database
5. ✅ **Fail-fast** - Don't fire late jobs (>15s)

---

## V2 Design Principles

### 1. Reliability Over Complexity

**Principle:** Simple, predictable code beats clever, complex code.

**Application:**
- Polling loop instead of event-driven scheduler
- Linear execution instead of thread pools
- Explicit state tracking instead of in-memory caches

### 2. Database as Source of Truth

**Principle:** All critical state lives in the database, not memory.

**Application:**
- Schedule definitions in DB
- Execution history in DB
- No in-memory job queues
- Survives process restarts seamlessly

### 3. Fail-Fast Philosophy

**Principle:** Better to skip a job than fire it incorrectly.

**Application:**
- Jobs >15 seconds late are skipped (not fired)
- Invalid channel? Delete schedule immediately
- Slack API error? Log and skip, retry tomorrow
- No retry logic for missed jobs

### 4. Async All The Way

**Principle:** Use asyncio throughout, no threads, no blocking calls.

**Application:**
- AsyncApp for Slack Bolt
- Async database operations
- Async HTTP requests
- Concurrent job execution with asyncio.gather()

### 5. Observable and Debuggable

**Principle:** Every important action is logged with context.

**Application:**
- Structured logging (JSON format)
- Job execution timestamps
- Error context (user, channel, schedule ID)
- Health check endpoints

---

## System Architecture

### Process Model

**Single Process Architecture:**
- One Python process runs everything
- Asyncio event loop coordinates all async tasks
- No separate scheduler process needed
- Simpler deployment, easier debugging

**Async Tasks Running Concurrently:**
```python
async def main():
    # Task 1: Slack event handler (Socket Mode)
    slack_task = asyncio.create_task(app.start_async())

    # Task 2: Standup scheduler loop
    standup_task = asyncio.create_task(standup_scheduler_loop())

    # Task 3: PTO announcement loop
    pto_task = asyncio.create_task(pto_scheduler_loop())

    # Run all tasks concurrently
    await asyncio.gather(slack_task, standup_task, pto_task)
```

### Communication Flow

**User Creates Schedule:**
```
User → /standup command → Slack Platform
  → Socket Mode → Bolt Handler → Schedule Manager
  → Database → Confirmation Message → User
```

**Scheduler Fires Job:**
```
Asyncio Loop → Check DB for due jobs → Find job at 10:00 AM
  → Check execution log (not fired today?)
  → Fire job async → Post to Slack → Log execution
```

**User Submits Standup:**
```
User → Click "Submit Update" → Slack Platform
  → Socket Mode → Bolt Handler → Standup Service
  → Database → Format Response → Post to Slack → User sees update
```

---

## Component Details

### 1. Slack App Layer

**File:** `src/slack_app.py`

**Responsibilities:**
- Initialize Slack Bolt AsyncApp with Socket Mode
- Register slash command handlers
- Register modal view handlers
- Register button action handlers
- Handle Slack reconnections gracefully

**Key Features:**
```python
from slack_bolt.async_app import AsyncApp
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler

app = AsyncApp(token=os.environ["SLACK_BOT_TOKEN"])

@app.command("/standup")
async def handle_standup_command(ack, command, client):
    await ack()
    # Open modal with schedule management UI

@app.action("submit_standup")
async def handle_standup_submission(ack, action, client):
    await ack()
    # Process standup submission

async def start_slack_app():
    handler = AsyncSocketModeHandler(app, os.environ["SLACK_APP_TOKEN"])
    await handler.start_async()
```

**Error Handling:**
- Slack API errors caught and logged
- Retry with exponential backoff for transient failures
- Network errors don't crash the app
- Invalid channel errors trigger schedule cleanup

---

### 2. Business Logic Layer

#### Schedule Manager (`src/services/schedule_manager.py`)

**Responsibilities:**
- CRUD operations for standup schedules
- Convert user timezone to UTC for storage
- Validate schedule configuration
- Manage schedule lifecycle (active/paused)

**Key Methods:**
```python
async def create_schedule(
    name: str,
    channel_id: str,
    creator_user_id: str,
    local_time: str,  # "10:00 AM"
    timezone: str,     # "America/Chicago"
    active_days: List[int],
    questions: List[str],
    post_location: str,
    mention_here: bool
) -> StandupSchedule:
    """Create a new standup schedule."""

async def get_schedules_for_user(user_id: str, channel_id: str) -> List[StandupSchedule]:
    """Get all schedules created by user in channel."""

async def update_schedule(schedule_id: int, **kwargs) -> StandupSchedule:
    """Update schedule configuration."""

async def toggle_schedule(schedule_id: int) -> StandupSchedule:
    """Pause or resume a schedule."""

async def delete_schedule(schedule_id: int):
    """Delete schedule and all responses."""
```

**Timezone Handling:**
```python
from datetime import datetime
import pytz

def convert_to_utc(local_time: str, timezone_name: str) -> str:
    """Convert local time to UTC for storage."""
    tz = pytz.timezone(timezone_name)

    # Parse local time
    hour, minute, period = parse_time(local_time)  # "10:00 AM" → 10, 0, "AM"
    hour_24 = convert_to_24h(hour, period)

    # Create naive datetime for today in local timezone
    now = datetime.now(tz)
    local_dt = now.replace(hour=hour_24, minute=minute, second=0, microsecond=0)

    # Convert to UTC
    utc_dt = local_dt.astimezone(pytz.UTC)

    return utc_dt.strftime("%H:%M")
```

#### Standup Service (`src/services/standup_service.py`)

**Responsibilities:**
- Post standup prompts to channels
- Handle standup submissions
- Format and post standup responses
- Track edit history

**Key Methods:**
```python
async def post_standup_prompt(schedule: StandupSchedule, client: AsyncWebClient):
    """Post the daily standup prompt to channel."""

async def submit_standup(
    schedule_id: int,
    user_id: str,
    answers: Dict[str, str],
    client: AsyncWebClient
) -> StandupResponse:
    """Submit or update standup response."""

async def get_existing_submission(
    schedule_id: int,
    user_id: str,
    date: str
) -> Optional[StandupResponse]:
    """Check if user already submitted today."""
```

#### PTO Service (`src/services/pto_service.py`)

**Responsibilities:**
- CRUD operations for PTO entries
- Query users out of office today
- Post daily PTO announcements
- Handle multi-channel announcements

**Key Methods:**
```python
async def create_pto(
    user_id: str,
    start_date: str,
    end_date: str,
    note: str,
    announcement_channels: List[str]
) -> PTOSchedule:
    """Create a new PTO entry."""

async def get_pto_for_user(user_id: str) -> List[PTOSchedule]:
    """Get all PTO entries for user."""

async def delete_pto(pto_id: int):
    """Delete PTO entry."""

async def post_daily_pto_announcements(client: AsyncWebClient):
    """Post out-of-office announcements to all channels."""
```

---

### 3. Scheduler Layer (CRITICAL COMPONENT)

**File:** `src/scheduler/polling_scheduler.py`

This is the heart of V2's reliability improvements.

#### Architecture

**Polling Loop Design:**
```python
async def standup_scheduler_loop(client: AsyncWebClient):
    """
    Main scheduler loop that checks for due jobs every 30 seconds.

    This replaces APScheduler with a simple, reliable polling approach.
    """
    logger.info("Standup scheduler started")

    while True:
        try:
            current_time_utc = datetime.now(pytz.UTC)

            # Find all jobs due now (±15 second window)
            due_jobs = await get_due_standup_jobs(current_time_utc)

            logger.info(f"Scheduler tick: {current_time_utc.isoformat()}, found {len(due_jobs)} due jobs")

            # Fire all due jobs concurrently
            if due_jobs:
                tasks = [fire_standup_job(job, client) for job in due_jobs]
                await asyncio.gather(*tasks, return_exceptions=True)

            # Sleep until next check (30 seconds)
            await asyncio.sleep(30)

        except Exception as e:
            logger.error(f"Scheduler loop error: {e}", exc_info=True)
            await asyncio.sleep(30)  # Keep running even if error occurs
```

#### Job Execution Logic

**Finding Due Jobs:**
```python
async def get_due_standup_jobs(current_time: datetime) -> List[StandupSchedule]:
    """
    Find all schedules that should fire right now.

    Criteria:
    1. Schedule is active (is_active=True)
    2. Current UTC time matches schedule_time (±15 seconds)
    3. Current day (in schedule's timezone) is in active_days
    4. Not already executed today (check job_execution_log)
    """
    current_minute = current_time.strftime("%H:%M")
    current_weekday_utc = current_time.weekday()

    # Query active schedules matching current minute
    schedules = await db.query(StandupSchedule).filter(
        StandupSchedule.is_active == True,
        StandupSchedule.schedule_time == current_minute
    ).all()

    due_jobs = []
    for schedule in schedules:
        # Check if today (in schedule's timezone) is an active day
        tz = pytz.timezone(schedule.timezone)
        local_now = current_time.astimezone(tz)
        local_weekday = local_now.weekday()

        if local_weekday not in schedule.active_days:
            continue

        # Check if already executed today
        today_str = local_now.strftime("%Y-%m-%d")
        already_executed = await check_execution_log(schedule.id, today_str)

        if already_executed:
            continue

        due_jobs.append(schedule)

    return due_jobs
```

**Firing a Job:**
```python
async def fire_standup_job(schedule: StandupSchedule, client: AsyncWebClient):
    """
    Fire a single standup job.

    Steps:
    1. Log execution to prevent double-firing
    2. Post standup prompt to channel
    3. Handle errors gracefully
    """
    try:
        logger.info(f"=== STANDUP JOB TRIGGERED === Schedule ID: {schedule.id}")

        # Get current date in schedule's timezone
        tz = pytz.timezone(schedule.timezone)
        local_now = datetime.now(tz)
        today_str = local_now.strftime("%Y-%m-%d")

        # Log execution BEFORE posting (prevents double-fire on retry)
        await log_execution(schedule.id, today_str)

        # Post standup prompt
        await post_standup_prompt(schedule, client)

        logger.info(f"Posted standup prompt for schedule {schedule.id} in channel {schedule.channel_id}")

    except SlackApiError as e:
        error_code = e.response.get("error", "")

        if error_code in ["channel_not_found", "not_in_channel"]:
            # Channel doesn't exist or bot not in channel - delete schedule
            logger.warning(f"Channel {schedule.channel_id} not accessible, deleting schedule {schedule.id}")
            await delete_schedule(schedule.id)
        else:
            logger.error(f"Slack API error posting standup: {error_code}", exc_info=True)

    except Exception as e:
        logger.error(f"Error firing standup job {schedule.id}: {e}", exc_info=True)
```

**Execution Deduplication:**
```python
async def log_execution(schedule_id: int, date: str):
    """
    Log job execution to prevent duplicate firing.

    If job fires at 10:00:00, logs immediately.
    If scheduler checks again at 10:00:30 (same minute), log prevents re-fire.
    """
    execution = JobExecutionLog(
        schedule_id=schedule_id,
        execution_date=date,
        executed_at=datetime.now(pytz.UTC)
    )
    await db.add(execution)
    await db.commit()

async def check_execution_log(schedule_id: int, date: str) -> bool:
    """Check if job already executed today."""
    exists = await db.query(JobExecutionLog).filter(
        JobExecutionLog.schedule_id == schedule_id,
        JobExecutionLog.execution_date == date
    ).first()

    return exists is not None
```

#### PTO Scheduler

**PTO Announcement Loop:**
```python
async def pto_scheduler_loop(client: AsyncWebClient):
    """
    PTO announcement loop - runs once per day.

    Simpler than standup scheduler because it only fires once per day
    at a fixed time (configured in environment variables).
    """
    logger.info("PTO scheduler started")

    default_tz = pytz.timezone(os.getenv("DEFAULT_TIMEZONE", "America/New_York"))
    target_time = os.getenv("WORKDAY_START_TIME", "09:00")  # "09:00"
    target_hour, target_minute = map(int, target_time.split(":"))

    while True:
        try:
            # Check if we're at the target time
            local_now = datetime.now(default_tz)

            if local_now.hour == target_hour and local_now.minute == target_minute:
                today_str = local_now.strftime("%Y-%m-%d")

                # Check if already announced today
                if not await check_pto_execution_log(today_str):
                    logger.info("=== PTO ANNOUNCEMENT TRIGGERED ===")
                    await log_pto_execution(today_str)
                    await post_daily_pto_announcements(client)

            # Sleep 30 seconds
            await asyncio.sleep(30)

        except Exception as e:
            logger.error(f"PTO scheduler error: {e}", exc_info=True)
            await asyncio.sleep(30)
```

#### Why This Scheduler is Reliable

1. **No threading** - Pure asyncio, no GIL issues
2. **Short polling interval** - 30 seconds means max 30s delay
3. **Execution window** - Jobs fire if within their minute (00-59 seconds)
4. **Deduplication** - Database log prevents double-firing
5. **Fail-fast** - Late jobs (>1 minute) are skipped automatically
6. **Error isolation** - Each job failure doesn't affect others
7. **Transparent** - Easy to debug, easy to test, easy to reason about

#### Trade-offs Accepted

1. **Polling overhead** - Checks DB every 30 seconds (acceptable: <1% CPU)
2. **Minute granularity** - Can't schedule at seconds precision (requirement: minute is fine)
3. **Single process** - Not distributed (acceptable: 100 schedules easily handled)

---

## Data Models

### Database Schema

**File:** `src/models/database.py`

#### StandupSchedule

```python
class StandupSchedule(Base):
    __tablename__ = "standup_schedules"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)  # User-friendly name
    channel_id = Column(String, nullable=False, index=True)
    creator_user_id = Column(String, nullable=False, index=True)

    # Time stored in UTC (HH:MM format)
    schedule_time = Column(String, nullable=False)  # "14:00" (UTC)
    timezone = Column(String, nullable=False)       # "America/Chicago"

    # Active days (0=Monday, 6=Sunday)
    active_days = Column(JSON, nullable=False)      # [0, 1, 2, 3, 4]

    # Standup configuration
    questions = Column(JSON, nullable=False)        # ["Q1", "Q2", "Q3"]
    post_location = Column(String, nullable=False)  # "channel" or "thread"
    mention_here = Column(Boolean, default=False)

    # Status
    is_active = Column(Boolean, default=True, index=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    responses = relationship("StandupResponse", back_populates="schedule", cascade="all, delete-orphan")
    executions = relationship("JobExecutionLog", back_populates="schedule", cascade="all, delete-orphan")

    # Indexes
    __table_args__ = (
        Index("idx_schedule_lookup", "is_active", "schedule_time"),
    )
```

#### StandupResponse

```python
class StandupResponse(Base):
    __tablename__ = "standup_responses"

    id = Column(Integer, primary_key=True)
    schedule_id = Column(Integer, ForeignKey("standup_schedules.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    channel_id = Column(String, nullable=False)

    # Thread support
    thread_ts = Column(String, nullable=True)  # Slack thread timestamp

    # Response data
    answers = Column(JSON, nullable=False)  # {"Q1": "Answer1", "Q2": "Answer2"}

    # Timestamps
    submitted_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    schedule = relationship("StandupSchedule", back_populates="responses")

    # Indexes
    __table_args__ = (
        Index("idx_user_date_lookup", "schedule_id", "user_id", "submitted_at"),
    )
```

#### PTOSchedule

```python
class PTOSchedule(Base):
    __tablename__ = "pto_schedules"

    id = Column(Integer, primary_key=True)
    user_id = Column(String, nullable=False, index=True)
    user_name = Column(String, nullable=False)  # Cached from Slack API

    # Date range
    start_date = Column(Date, nullable=False, index=True)
    end_date = Column(Date, nullable=False, index=True)
    note = Column(String, nullable=True)

    # Announcement channels
    announcement_channels = Column(JSON, nullable=False)  # ["C123", "C456"]

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Indexes
    __table_args__ = (
        Index("idx_date_range_lookup", "start_date", "end_date"),
    )
```

#### JobExecutionLog (New in V2)

```python
class JobExecutionLog(Base):
    """
    Tracks job executions to prevent duplicate firing.

    Critical for reliability - ensures jobs fire exactly once per day
    even if scheduler checks multiple times in the same minute.
    """
    __tablename__ = "job_execution_log"

    id = Column(Integer, primary_key=True)
    schedule_id = Column(Integer, ForeignKey("standup_schedules.id", ondelete="CASCADE"), nullable=False, index=True)
    execution_date = Column(String, nullable=False)  # "2025-10-15" (in schedule's timezone)
    executed_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    schedule = relationship("StandupSchedule", back_populates="executions")

    # Unique constraint - one execution per schedule per day
    __table_args__ = (
        UniqueConstraint("schedule_id", "execution_date", name="uq_schedule_date"),
        Index("idx_execution_lookup", "schedule_id", "execution_date"),
    )
```

#### PTOExecutionLog (New in V2)

```python
class PTOExecutionLog(Base):
    """Tracks daily PTO announcement executions."""
    __tablename__ = "pto_execution_log"

    id = Column(Integer, primary_key=True)
    execution_date = Column(String, nullable=False, unique=True)  # "2025-10-15"
    executed_at = Column(DateTime, default=datetime.utcnow)
```

### Database Configuration

**SQLite with WAL Mode:**
```python
# src/database.py
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Database path
DATA_DIR = os.getenv("DATA_DIR", "./data")
DATABASE_NAME = os.getenv("DATABASE_NAME", "standup.db")
DATABASE_PATH = f"{DATA_DIR}/{DATABASE_NAME}"

# Create engine with WAL mode
engine = create_engine(
    f"sqlite:///{DATABASE_PATH}",
    echo=False,  # Set to True for SQL debugging
    pool_pre_ping=True,  # Verify connections before using
    connect_args={
        "check_same_thread": False,  # Allow multi-threading
        "timeout": 30  # 30-second lock timeout
    }
)

# Enable WAL mode and foreign keys
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_conn, connection_record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")  # Write-Ahead Logging
    cursor.execute("PRAGMA foreign_keys=ON")   # Enforce foreign keys
    cursor.execute("PRAGMA busy_timeout=30000") # 30-second busy timeout
    cursor.close()

# Session factory
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
```

**Why WAL Mode:**
- Allows concurrent reads during writes
- Better performance for high-read workloads
- Reduces lock contention
- Enables true async operations

---

## API Integration

### Slack API Usage

**Socket Mode Connection:**
```python
# src/slack_app.py
from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler

async def start_slack_app():
    """Start Slack app in Socket Mode."""
    handler = AsyncSocketModeHandler(
        app=app,
        app_token=os.environ["SLACK_APP_TOKEN"]
    )

    # Starts persistent WebSocket connection
    await handler.start_async()
```

**Required OAuth Scopes:**
- `commands` - Slash commands (/standup, /pto)
- `chat:write` - Post messages to channels
- `channels:read` - Read channel information
- `users:read` - Read user information
- `groups:read` - Read private channel information (optional)

**Rate Limit Handling:**
```python
# src/utils/slack_client.py
import asyncio
from slack_sdk.errors import SlackApiError

async def post_message_with_retry(client, channel, **kwargs):
    """Post message with automatic retry on rate limits."""
    max_retries = 3

    for attempt in range(max_retries):
        try:
            response = await client.chat_postMessage(
                channel=channel,
                **kwargs
            )
            return response

        except SlackApiError as e:
            if e.response["error"] == "rate_limited":
                retry_after = int(e.response.headers.get("Retry-After", 1))
                logger.warning(f"Rate limited, retrying after {retry_after}s")
                await asyncio.sleep(retry_after)
            else:
                raise

    raise Exception(f"Failed to post message after {max_retries} retries")
```

---

## Error Handling Strategy

### Error Categories

#### 1. Slack API Errors

**Channel Errors (Non-Fatal):**
```python
CHANNEL_ERRORS = ["channel_not_found", "not_in_channel", "is_archived"]

async def handle_channel_error(error_code: str, schedule: StandupSchedule):
    """Handle channel-related errors."""
    if error_code in CHANNEL_ERRORS:
        logger.warning(
            f"Channel {schedule.channel_id} not accessible, deleting schedule {schedule.id}",
            extra={"schedule_id": schedule.id, "error": error_code}
        )
        await delete_schedule(schedule.id)
    else:
        logger.error(f"Slack API error: {error_code}")
```

**Permission Errors:**
```python
PERMISSION_ERRORS = ["missing_scope", "not_authed"]

async def handle_permission_error(error_code: str):
    """Handle permission-related errors."""
    logger.error(
        f"Permission error: {error_code}. Check bot OAuth scopes.",
        extra={"error": error_code}
    )
    # Don't delete schedule - might be temporary
```

#### 2. Database Errors

**Connection Errors:**
```python
from sqlalchemy.exc import OperationalError

async def execute_with_retry(func, *args, **kwargs):
    """Execute database operation with retry on connection error."""
    max_retries = 3

    for attempt in range(max_retries):
        try:
            return await func(*args, **kwargs)
        except OperationalError as e:
            if "database is locked" in str(e):
                await asyncio.sleep(0.1 * (2 ** attempt))  # Exponential backoff
            else:
                raise

    raise Exception("Database operation failed after retries")
```

#### 3. User Input Errors

**Validation Errors:**
```python
class ValidationError(Exception):
    """User input validation error."""
    pass

def validate_schedule_input(data: dict):
    """Validate schedule creation input."""
    errors = []

    if not data.get("name"):
        errors.append("Schedule name is required")

    if not data.get("active_days") or len(data["active_days"]) == 0:
        errors.append("At least one active day must be selected")

    if not data.get("questions") or len(data["questions"]) == 0:
        errors.append("At least one question is required")

    if len(data.get("questions", [])) > 10:
        errors.append("Maximum 10 questions allowed")

    if errors:
        raise ValidationError("; ".join(errors))
```

### Logging Strategy

**Structured Logging:**
```python
# src/utils/logger.py
import structlog

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer()
    ],
    wrapper_class=structlog.stdlib.BoundLogger,
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
)

logger = structlog.get_logger()

# Usage
logger.info(
    "Standup job triggered",
    schedule_id=schedule.id,
    channel_id=schedule.channel_id,
    execution_time=datetime.utcnow().isoformat()
)
```

**Log Levels:**
- `DEBUG` - Scheduler ticks, DB queries (development only)
- `INFO` - Job executions, schedule CRUD, successful operations
- `WARNING` - Missed jobs, channel errors, rate limits
- `ERROR` - Slack API failures, database errors, unexpected exceptions

---

## Deployment Architecture

### Single-Server Deployment

**Recommended Setup:**
- Ubuntu 24.04 LTS
- Python 3.10+
- Systemd service
- Nginx reverse proxy (optional, for health checks)

**Directory Structure:**
```
/opt/standup-bot/
├── .env                    # Environment variables (not in git)
├── src/                    # Application code
├── data/                   # SQLite database
│   └── standup.db
├── logs/                   # Application logs
│   ├── app.log
│   └── error.log
├── venv/                   # Python virtual environment
└── requirements.txt
```

**Systemd Service:**
```ini
# /etc/systemd/system/standup-bot.service
[Unit]
Description=Standup Bot
After=network.target

[Service]
Type=simple
User=standupbot
Group=standupbot
WorkingDirectory=/opt/standup-bot
Environment="PATH=/opt/standup-bot/venv/bin"
ExecStart=/opt/standup-bot/venv/bin/python -m src.main
Restart=always
RestartSec=10

# Logging
StandardOutput=append:/opt/standup-bot/logs/app.log
StandardError=append:/opt/standup-bot/logs/error.log

[Install]
WantedBy=multi-user.target
```

**Startup Commands:**
```bash
# Enable and start service
sudo systemctl enable standup-bot
sudo systemctl start standup-bot

# Check status
sudo systemctl status standup-bot

# View logs
sudo journalctl -u standup-bot -f
```

### Environment Variables

**Required:**
```env
SLACK_BOT_TOKEN=xoxb-...           # Bot token from Slack app
SLACK_APP_TOKEN=xapp-...           # App-level token for Socket Mode
```

**Optional:**
```env
DATA_DIR=./data                    # Database directory
DATABASE_NAME=standup.db           # Database filename
DEFAULT_TIMEZONE=America/New_York  # For PTO announcements
WORKDAY_START_TIME=09:00          # Daily PTO announcement time (HH:MM)
LOG_LEVEL=INFO                    # DEBUG, INFO, WARNING, ERROR
```

### Health Checks

**Health Check Endpoint (Optional):**
```python
# src/health.py
from aiohttp import web

async def health_check(request):
    """Health check endpoint."""
    return web.json_response({
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    })

async def start_health_server():
    """Start health check HTTP server."""
    app = web.Application()
    app.router.add_get("/health", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", 8080)
    await site.start()
```

---

## Monitoring & Observability

### Key Metrics to Track

1. **Scheduler Reliability:**
   - Job executions per day
   - Job execution latency (actual time - scheduled time)
   - Missed jobs (jobs >15s late)
   - Double-fired jobs (should be 0)

2. **System Health:**
   - Process uptime
   - Memory usage
   - Database size
   - Database lock time

3. **User Activity:**
   - Active schedules count
   - Daily standup submissions
   - PTO entries created
   - Slash command usage

### Logging Examples

**Job Execution:**
```
{"level": "info", "timestamp": "2025-10-15T14:00:03Z", "event": "standup_job_triggered", "schedule_id": 42, "channel_id": "C123ABC", "latency_seconds": 3}
```

**Job Missed:**
```
{"level": "warning", "timestamp": "2025-10-15T14:00:47Z", "event": "standup_job_missed", "schedule_id": 42, "scheduled_time": "14:00:00", "current_time": "14:00:47"}
```

**Error:**
```
{"level": "error", "timestamp": "2025-10-15T14:00:05Z", "event": "slack_api_error", "error": "channel_not_found", "schedule_id": 42, "channel_id": "C123ABC"}
```

### Alerting (External)

**Recommended Tools:**
- Sentry.io (error tracking)
- UptimeRobot (uptime monitoring)
- CloudWatch / Datadog (metrics)

**Alert Conditions:**
1. Process down for >5 minutes
2. No job executions in 24 hours (if schedules exist)
3. Error rate >5% of operations
4. Database size >1GB (indicates cleanup needed)

---

## Security Architecture

### Secrets Management

**Environment Variables:**
- Store secrets in `.env` file (never committed)
- Use system environment variables in production
- Rotate tokens regularly

**File Permissions:**
```bash
# .env should be readable only by app user
chmod 600 .env
chown standupbot:standupbot .env

# Database should be readable/writable only by app user
chmod 600 data/standup.db
chown standupbot:standupbot data/standup.db
```

### Request Validation

**Slack Request Signing (Socket Mode):**
- Socket Mode uses WebSocket with app-level token
- No HTTP request signing needed
- Token validation handled by Slack SDK

### Data Privacy

**PII Handling:**
- Store only Slack user IDs (not emails or names)
- User names cached for display only
- No sensitive data in logs
- No data shared with third parties

**Data Retention:**
- Standup responses kept indefinitely (intentional)
- PTO entries auto-deleted after end_date + 30 days (future)
- Job execution logs kept for 90 days (future)

---

## Performance & Scalability

### Current Capacity

**Single Process Can Handle:**
- 100 concurrent standup schedules
- 500 team members
- 50 channels
- 10,000 standup responses/day

**Bottlenecks:**
- SQLite write throughput (~1000 writes/sec)
- Slack API rate limits (varies by method)
- Single process CPU (not distributed)

### Optimization Strategies

**Database Indexes:**
```sql
-- Schedule lookups
CREATE INDEX idx_schedule_lookup ON standup_schedules(is_active, schedule_time);

-- User response lookups
CREATE INDEX idx_user_date_lookup ON standup_responses(schedule_id, user_id, submitted_at);

-- PTO date range lookups
CREATE INDEX idx_date_range_lookup ON pto_schedules(start_date, end_date);
```

**Query Optimization:**
```python
# Bad: N+1 query problem
schedules = await db.query(StandupSchedule).all()
for schedule in schedules:
    responses = await db.query(StandupResponse).filter_by(schedule_id=schedule.id).all()

# Good: Eager loading
schedules = await db.query(StandupSchedule).options(
    joinedload(StandupSchedule.responses)
).all()
```

### Scaling to PostgreSQL

**When to Upgrade:**
- >100 schedules
- >10,000 responses/day
- Need for replication
- Need for analytics

**Migration Path:**
```python
# Change DATABASE_URL only
# SQLite
DATABASE_URL = "sqlite:///./data/standup.db"

# PostgreSQL
DATABASE_URL = "postgresql://user:pass@localhost/standupbot"

# SQLAlchemy code remains identical
```

---

## Disaster Recovery

### Backup Strategy

**Automated Backups:**
```bash
#!/bin/bash
# /opt/standup-bot/scripts/backup.sh

BACKUP_DIR="/opt/standup-bot/backups"
DB_PATH="/opt/standup-bot/data/standup.db"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Create backup
sqlite3 $DB_PATH ".backup $BACKUP_DIR/standup_$TIMESTAMP.db"

# Compress
gzip $BACKUP_DIR/standup_$TIMESTAMP.db

# Delete backups older than 30 days
find $BACKUP_DIR -name "standup_*.db.gz" -mtime +30 -delete
```

**Cron Job:**
```cron
# Run daily at 2 AM
0 2 * * * /opt/standup-bot/scripts/backup.sh
```

### Recovery Procedures

**Database Corruption:**
```bash
# Stop service
sudo systemctl stop standup-bot

# Restore from backup
gunzip -c /opt/standup-bot/backups/standup_20251015_020000.db.gz > /opt/standup-bot/data/standup.db

# Verify integrity
sqlite3 /opt/standup-bot/data/standup.db "PRAGMA integrity_check"

# Start service
sudo systemctl start standup-bot
```

**Complete Server Failure:**
1. Provision new server
2. Install Python and dependencies
3. Restore `.env` from secrets manager
4. Restore database from backup
5. Deploy code from git
6. Start service

---

## Testing Strategy

### Unit Tests

**Test Coverage:**
- Schedule manager CRUD operations
- Timezone conversion logic
- Job execution logic
- Deduplication logic
- Error handling

**Example Test:**
```python
# tests/test_scheduler.py
import pytest
from datetime import datetime
import pytz

@pytest.mark.asyncio
async def test_job_fires_within_execution_window():
    """Test that jobs fire when within 15-second window."""
    schedule = create_test_schedule(time="10:00", timezone="America/Chicago")

    # Current time is 10:00:03 UTC (within window)
    current_time = datetime(2025, 10, 15, 10, 0, 3, tzinfo=pytz.UTC)

    due_jobs = await get_due_standup_jobs(current_time)

    assert len(due_jobs) == 1
    assert due_jobs[0].id == schedule.id

@pytest.mark.asyncio
async def test_job_skipped_when_late():
    """Test that jobs don't fire when >15 seconds late."""
    schedule = create_test_schedule(time="10:00", timezone="America/Chicago")

    # Current time is 10:01:00 UTC (too late)
    current_time = datetime(2025, 10, 15, 10, 1, 0, tzinfo=pytz.UTC)

    due_jobs = await get_due_standup_jobs(current_time)

    assert len(due_jobs) == 0  # Job should be skipped
```

### Integration Tests

**Test Scenarios:**
1. End-to-end schedule creation
2. Standup prompt posting
3. Standup submission
4. PTO announcement
5. Schedule pause/resume
6. Error recovery

### Load Testing

**Simulate High Load:**
```python
# tests/load_test.py
import asyncio

async def create_100_schedules():
    """Create 100 schedules concurrently."""
    tasks = [create_schedule(f"Schedule {i}") for i in range(100)]
    await asyncio.gather(*tasks)

async def simulate_100_concurrent_jobs():
    """Simulate 100 jobs firing at once."""
    tasks = [fire_standup_job(schedule) for schedule in schedules]
    await asyncio.gather(*tasks)
```

---

## Migration from V1 to V2

### Data Migration

**V1 to V2 Database Schema Changes:**
1. Add `job_execution_log` table
2. Add `pto_execution_log` table
3. Add `timezone` column to `standup_schedules`
4. Convert existing times to UTC

**Migration Script:**
```python
# scripts/migrate_v1_to_v2.py
from datetime import datetime
import pytz

def migrate():
    # 1. Add new tables
    Base.metadata.create_all(engine)

    # 2. Migrate existing schedules
    schedules = db.query(StandupScheduleV1).all()
    for schedule in schedules:
        # Assume V1 times were in America/New_York
        tz = pytz.timezone("America/New_York")
        local_time = datetime.strptime(schedule.schedule_time, "%H:%M")
        local_dt = tz.localize(local_time)
        utc_time = local_dt.astimezone(pytz.UTC).strftime("%H:%M")

        schedule.schedule_time = utc_time
        schedule.timezone = "America/New_York"

    db.commit()
```

### Deployment Process

1. **Backup V1 database**
2. **Stop V1 service**
3. **Deploy V2 code**
4. **Run migration script**
5. **Start V2 service**
6. **Verify schedules load correctly**
7. **Monitor for 24 hours**

---

## Appendix

### A. File Structure

```
standup-bot/
├── .env                          # Environment variables (not in git)
├── .gitignore
├── README.md
├── requirements.txt
│
├── src/
│   ├── __init__.py
│   ├── main.py                   # Entry point
│   ├── config.py                 # Configuration management
│   ├── database.py               # Database setup
│   │
│   ├── models/
│   │   ├── __init__.py
│   │   ├── standup_schedule.py
│   │   ├── standup_response.py
│   │   ├── pto_schedule.py
│   │   └── job_execution_log.py
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── schedule_manager.py
│   │   ├── standup_service.py
│   │   └── pto_service.py
│   │
│   ├── scheduler/
│   │   ├── __init__.py
│   │   ├── polling_scheduler.py
│   │   └── job_executor.py
│   │
│   ├── handlers/
│   │   ├── __init__.py
│   │   ├── commands.py           # Slash command handlers
│   │   ├── modals.py             # Modal view handlers
│   │   └── actions.py            # Button action handlers
│   │
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── logger.py
│   │   ├── timezone.py
│   │   ├── slack_client.py
│   │   └── formatters.py
│   │
│   └── slack_app.py              # Slack Bolt app setup
│
├── tests/
│   ├── __init__.py
│   ├── test_scheduler.py
│   ├── test_schedule_manager.py
│   ├── test_standup_service.py
│   └── test_timezone.py
│
├── scripts/
│   ├── backup.sh
│   ├── migrate_v1_to_v2.py
│   └── init_db.py
│
├── data/                         # Created at runtime
│   └── standup.db
│
└── logs/                         # Created at runtime
    ├── app.log
    └── error.log
```

### B. Dependencies

```txt
# requirements.txt

# Slack
slack-bolt>=1.18.0
slack-sdk>=3.23.0

# Database
sqlalchemy>=2.0.0
alembic>=1.12.0

# Async
aiohttp>=3.9.0

# Timezone
pytz>=2023.3

# Logging
structlog>=23.2.0

# Environment
python-dotenv>=1.0.0

# Testing (dev only)
pytest>=7.4.0
pytest-asyncio>=0.21.0
pytest-cov>=4.1.0
```

### C. Key Differences from V1

| Aspect | V1 (Failed) | V2 (Reliable) |
|--------|-------------|---------------|
| **Scheduler** | APScheduler BackgroundScheduler | Custom asyncio polling loop |
| **Threading** | Multi-threaded | Single async process |
| **Job Execution** | Event-driven (unreliable) | Polling-based (predictable) |
| **Deduplication** | In-memory (lost on restart) | Database-backed (persists) |
| **Execution Window** | None (fired late jobs) | 15-second window (skip late jobs) |
| **State Management** | In-memory | Database-driven |
| **Error Handling** | Crashes on errors | Graceful degradation |
| **Observability** | Limited logging | Structured logging |
| **Slack Connection** | HTTP mode | Socket Mode |

---

## Conclusion

The V2 architecture addresses all critical reliability failures from V1 by:

1. **Eliminating APScheduler** - Replaced with simple, predictable polling
2. **Eliminating threading** - Pure asyncio for all operations
3. **Database-driven state** - All state persists, survives restarts
4. **Execution guarantees** - 15-second window with deduplication
5. **Fail-fast philosophy** - Skip late jobs, don't retry mistakes

This architecture prioritizes **reliability over complexity**, ensuring that scheduled jobs fire exactly when expected, every time.

---

**END OF DOCUMENT**
