# Standup Bot - Architecture & Implementation Plan

## Overview

A Slack bot for managing daily standups and PTO announcements. Teams can schedule recurring standups per channel, and users can manage their PTO with multi-channel announcements.

## Technology Stack

- **Framework**: Slack Bolt for Python (HTTP mode)
- **Web Server**: Flask (built into Bolt) + Gunicorn for production
- **Database**: SQLite (easy upgrade path to PostgreSQL)
- **Scheduler**: APScheduler (handles cron-like scheduling)
- **Timezone**: pytz for timezone handling

## Architecture

### Data Models

#### StandupSchedule
```python
- id (primary key)
- channel_id
- creator_user_id
- schedule_time (UTC)
- timezone (e.g., "America/New_York")
- active_days (JSON: [0-6] where 0=Monday)
- post_location ("channel" or "thread")
- mention_here (boolean)  # @here mention option
- questions (JSON: customizable questions)
- is_active (boolean)
- created_at
- updated_at
```

#### StandupResponse
```python
- id (primary key)
- schedule_id (foreign key)
- user_id
- channel_id
- thread_ts (if threaded)
- answers (JSON: {question: answer})
- submitted_at
```

#### PTOSchedule
```python
- id (primary key)
- user_id
- user_name (cached for display)
- start_date (date)
- end_date (date)
- note (optional text)
- announcement_channels (JSON array: ["C123", "C456"])  # Multi-channel support
- created_at
- updated_at
```

### Environment Variables

```env
# Slack Configuration
SLACK_BOT_TOKEN=
SLACK_SIGNING_SECRET=
SLACK_APP_TOKEN=

# Server Configuration
PORT=3000
HOST=0.0.0.0

# Database Configuration
DATA_DIR=./data
DATABASE_NAME=standup.db

# Timezone Configuration (for PTO daily posts)
DEFAULT_TIMEZONE=America/New_York
WORKDAY_START_TIME=09:00
```

### Project Structure

```
standup-bot/
├── .env                    # Secrets (user fills in)
├── .gitignore              # Python, .env, data/, venv/
├── requirements.txt        # Dependencies (unpinned, latest)
├── README.md              # Setup instructions
├── app.py                 # Main entry point
├── config.py              # Configuration loader
├── data/                  # Created from DATA_DIR env var
│   └── standup.db         # SQLite database
├── docs/
│   ├── architecture_and_implementation_plan.md  # This file
│   └── competing_slackapp_standup.txt
├── models/
│   ├── __init__.py
│   ├── database.py        # SQLite setup, engine, session
│   └── schemas.py         # SQLAlchemy models
├── handlers/
│   ├── __init__.py
│   ├── commands.py        # /standup and /pto slash command handlers
│   ├── actions.py         # Button/modal interaction handlers
│   └── views.py           # Modal view submissions
├── services/
│   ├── __init__.py
│   ├── scheduler.py       # APScheduler setup & job triggers
│   ├── standup.py         # Standup business logic
│   └── pto.py             # PTO business logic
├── utils/
│   ├── __init__.py
│   ├── blocks.py          # Slack Block Kit builders
│   └── timezone.py        # Timezone utilities
└── scripts/
    └── init_db.py         # Database initialization
```

## User Workflows

### Standup Management

#### 1. Schedule Creation
- User: `/standup` in a channel
- Bot: Shows modal with existing schedules + "Create New" button
- User: Clicks "Create New"
- Bot: Shows configuration modal:
  - Time picker (HH:MM)
  - Timezone selector
  - Days of week (checkboxes: Mon-Sun)
  - Post location (radio: Channel / Thread)
  - Mention @here (checkbox)
  - Custom questions (textarea, one per line, defaults provided)
- User: Submits
- Bot: Saves schedule, confirms in ephemeral message

#### 2. Daily Standup Trigger
- Scheduler: Triggers at configured time (converted to UTC)
- Bot: Posts to channel or creates thread:
  ```
  <!here> 🌅 Daily Standup Time!  # @here only if enabled
  Click below to submit your update.
  [Submit Update] button
  ```
- Stores message_ts for threading if needed

#### 3. Standup Submission
- User: Clicks "Submit Update" button
- Bot: Opens modal with the configured questions
- User: Fills answers and submits
- Bot: Posts formatted response:
  ```
  📊 Standup Update - @username

  ❓ What did you work on yesterday?
  Answer here...

  ❓ What are you working on today?
  Answer here...

  ❓ Any blockers?
  Answer here...
  ```
- Location: Channel or thread based on schedule config

#### 4. Schedule Management
- User: `/standup`
- Bot: Shows list with "Edit", "Pause", "Delete" buttons for their schedules
- Edit: Opens pre-filled modal with current settings
- Pause: Toggles is_active flag
- Delete: Confirmation → removes schedule

**Permissions:**
- Any user can create a schedule
- Only the creator can edit/pause/delete their schedules
- Multiple schedules per channel are allowed

### PTO Management

#### 1. PTO Submission
- User: `/pto` in any channel
- Bot: Shows modal:
  - Start date (date picker)
  - End date (date picker)
  - Note (optional text input, e.g., "Vacation")
  - Announcement Channels (multi-select, defaults to current channel)
  - List of existing PTO entries with channel info and [Delete] buttons
- User: Submits new PTO
- Bot: Saves with selected channels array, confirms in ephemeral message

#### 2. Daily PTO Announcement
- Scheduler: Triggers at WORKDAY_START_TIME (in DEFAULT_TIMEZONE)
- Bot: Queries all PTO records active today
- Bot: Groups users by announcement channel
- Bot: Posts to each channel:
  ```
  🏖️ Out of Office Today

  • @john.doe - Vacation
  • @jane.smith - Personal day

  Have a great day, team!
  ```

**Multi-Channel Logic:**
- User A selects [#general, #team-alpha]
- User B selects [#general, #engineering]
- Result:
  - #general gets announcement with Users A, B
  - #team-alpha gets announcement with User A
  - #engineering gets announcement with User B

#### 3. PTO Deletion
- User: `/pto`
- Bot: Shows modal with existing PTO entries
- User: Clicks [Delete] on an entry
- Bot: Removes PTO, confirms in ephemeral message

## Slack App Configuration

### OAuth Scopes Required
- `commands` - For slash commands
- `chat:write` - Post messages
- `channels:read` - Read channel info
- `users:read` - Get user info

### Slash Commands Setup
1. `/standup`
   - Request URL: `https://your-server.com/slack/events`
   - Description: "Manage daily standup schedules"

2. `/pto`
   - Request URL: `https://your-server.com/slack/events`
   - Description: "Manage out of office / PTO announcements"

### Interactivity & Shortcuts
- Request URL: `https://your-server.com/slack/events`
- Handles: buttons, modals, view submissions

## Dependencies

```txt
slack-bolt
python-dotenv
APScheduler
pytz
SQLAlchemy
gunicorn
```

All dependencies unpinned to use latest versions.

## Deployment

### Server Requirements
- Ubuntu 24.04 server
- Python 3.10+
- Public domain with SSL/TLS certificate
- Nginx reverse proxy

### Deployment Setup
1. Systemd service for Gunicorn (keeps bot running)
2. Nginx reverse proxy (SSL termination, proxy to local port)
3. Let's Encrypt certificate for HTTPS
4. DATA_DIR with proper permissions

### Environment
- Bot runs in HTTP mode (no Socket Mode needed)
- Port configurable via PORT env var (default: 3000)
- Database path: `{DATA_DIR}/{DATABASE_NAME}`
- Scheduler runs in-process with APScheduler

## Implementation Plan

### Phase 1: Project Foundation
1. Initialize git repository with .gitignore (Python, .env, data/, venv/, __pycache__)
2. Create project directory structure (models/, handlers/, services/, utils/, scripts/, data/)
3. Create requirements.txt with unpinned latest dependencies
4. Create .env template with all required variables (empty values for user to fill)
5. Create config.py to load environment variables and construct DATABASE_URL from DATA_DIR

### Phase 2: Database Layer
6. Create SQLAlchemy models (StandupSchedule with mention_here, StandupResponse, PTOSchedule with announcement_channels as JSON array)
7. Create database.py with engine, session, and initialization logic (creates DATA_DIR if not exists)
8. Create init_db.py script to initialize database schema
9. Add database utilities for common queries

### Phase 3: Slack Integration Foundation
10. Create app.py with Slack Bolt HTTP mode setup
11. Create basic slash command handlers for /standup and /pto (stub responses)
12. Create Block Kit utilities (blocks.py) for modals, messages, and buttons
13. Create timezone utilities (timezone.py) for conversions and validation

### Phase 4: Standup Feature
14. Build standup schedule creation modal (time, timezone, days of week, post location, mention @here checkbox, custom questions)
15. Implement modal submission handler to save StandupSchedule
16. Create /standup command to list user's schedules with Edit/Pause/Delete buttons
17. Implement edit schedule modal (pre-filled with existing data)
18. Implement pause/delete action handlers for schedules
19. Build standup prompt posting logic (with optional <!here> mention, channel vs thread)
20. Create standup submission modal with dynamic questions
21. Format and post standup responses to correct location (channel or thread)

### Phase 5: PTO Feature
22. Build PTO management modal (date pickers, note, multi_channels_select with default to current channel)
23. Implement PTO submission handler to save PTOSchedule with announcement_channels array
24. Display existing PTO entries in modal showing all channels with delete buttons
25. Implement PTO deletion handler
26. Create PTO daily announcement logic (group by channel, format message with all users out)

### Phase 6: Scheduler
27. Set up APScheduler in scheduler.py
28. Implement standup schedule triggers (convert schedule config to cron jobs)
29. Implement daily PTO announcement trigger at WORKDAY_START_TIME
30. Add error handling, logging, and retry logic for scheduled jobs

### Phase 7: Deployment & Documentation
31. Create systemd service file for gunicorn
32. Create nginx reverse proxy configuration template
33. Write README.md with setup, Slack app configuration, and deployment instructions
34. Document .env variables and their purposes
35. Test end-to-end workflows (standup CRUD, submission, PTO with multi-channel, daily posts)

## Technical Notes

### Timezone Handling
- All times stored in database as UTC
- User selects timezone during schedule creation
- Conversion happens at scheduling time using pytz
- PTO announcements use DEFAULT_TIMEZONE from .env

### Scheduler Details
- APScheduler BackgroundScheduler runs in-process
- Standup schedules → CronTrigger (dynamically created from schedule config)
- PTO announcements → CronTrigger (daily at WORKDAY_START_TIME)
- Jobs persist across restarts by querying database on startup

### Security
- SLACK_SIGNING_SECRET validates all incoming requests
- .env file never committed to git
- DATABASE stored in DATA_DIR (outside web root)
- No user authentication needed (Slack handles it)

### Scalability Considerations
- SQLite sufficient for small-medium teams (< 1000 users)
- Easy migration path to PostgreSQL (change DATABASE_URL only)
- Scheduler runs single-process (no distributed locking needed yet)
- Can scale horizontally with external job queue (Celery) if needed

## Future Enhancements (Not in MVP)
- Standup analytics/reports
- Customizable PTO announcement templates
- Recurring PTO schedules (e.g., every Friday)
- Skip standup on holidays
- Standup reminders (DM users who haven't submitted)
- Multi-workspace support
- Web dashboard for schedule management
