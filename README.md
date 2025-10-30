# Standup Bot V2

A reliable Slack-based standup bot that enables teams to schedule recurring standup prompts and manage PTO/OOO announcements.

## Features

- **Daily Standup Prompts**: Schedule recurring standup reminders at specific times
- **Interactive Submissions**: Team members submit updates through easy-to-use modals
- **PTO Management**: Automatically announce team members who are out of office
- **Multi-Schedule Support**: Create multiple standup schedules per channel
- **Timezone-Aware**: Handles timezones and DST transitions correctly
- **Reliable Scheduling**: Custom asyncio-based polling scheduler ensures jobs fire on time

## Architecture

Built with:
- **Python 3.10+**
- **Slack Bolt SDK** (AsyncApp with Socket Mode)
- **SQLite** with WAL mode (easy upgrade path to PostgreSQL)
- **Custom asyncio polling scheduler** (no APScheduler - V2 reliability improvement)

See [docs/architecture.md](docs/architecture.md) for detailed architecture documentation.

## Setup

### Prerequisites

- Python 3.10 or higher
- Slack workspace with admin access
- Slack app with appropriate permissions

### 1. Clone Repository

```bash
cd /root/source/datassential/standup-bot
```

### 2. Install Dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure Slack App

1. Go to https://api.slack.com/apps
2. Create new app (from manifest or scratch)
3. Configure OAuth scopes:
   - `commands`
   - `chat:write`
   - `channels:read`
   - `users:read`
4. Enable Socket Mode and create App-Level Token
5. Install app to workspace

### 4. Configure Environment Variables

Copy `.env` file and update with your tokens:

```bash
# Slack Configuration
SLACK_BOT_TOKEN=xoxb-your-bot-token
SLACK_APP_TOKEN=xapp-your-app-token
SLACK_SIGNING_SECRET=your-signing-secret

# Database Configuration
DATA_DIR=./data
DATABASE_NAME=standup.db

# Timezone Configuration (for PTO daily posts)
DEFAULT_TIMEZONE=America/New_York
WORKDAY_START_TIME=09:00
```

### 5. Initialize Database

```bash
python scripts/init_db.py
```

### 6. Run the Bot

```bash
python3 app.py
```

Or:
```bash
python3 -m src.main
```

The bot will start and connect to Slack via Socket Mode.

## Usage

### Creating a Standup Schedule

1. In any Slack channel, run: `/standup`
2. Fill out the schedule form:
   - **Schedule Name**: Descriptive name (e.g., "DevOps Daily")
   - **Time**: Hour, minute, AM/PM
   - **Timezone**: Your local timezone
   - **Active Days**: Days of the week (default: Mon-Fri)
   - **Post Location**: Channel or Thread
   - **Mention @here**: Optional
   - **Questions**: One per line (default standup questions provided)
3. Click "Create"

### Managing Schedules

1. Run `/standup` to see all your schedules
2. Options:
   - **Edit**: Modify schedule configuration
   - **Pause/Resume**: Temporarily disable/enable
   - **Delete**: Permanently remove schedule

### Submitting Standup Updates

1. When the scheduled time arrives, a prompt appears in your channel
2. Click "Submit Update" button
3. Fill out answers to the standup questions
4. Click "Submit"

Your response will be posted to the channel (or thread, based on configuration).

### Managing PTO

1. Run `/pto` from any channel
2. Fill out the PTO form:
   - **Start Date**: First day out
   - **End Date**: Last day out
   - **Note**: Optional (e.g., "Vacation")
   - **Channels**: Where to announce
3. Click "Add PTO"

Daily announcements will be posted at the configured time (default: 9 AM).

## Development

### Project Structure

```
standup-bot/
├── src/
│   ├── models/           # Database models
│   ├── services/         # Business logic
│   ├── scheduler/        # Custom polling scheduler
│   ├── handlers/         # Slack event handlers
│   ├── utils/            # Utilities (blocks, formatters, timezone)
│   ├── config.py         # Configuration
│   ├── database.py       # Database setup
│   └── main.py          # Entry point
├── scripts/
│   └── init_db.py       # Database initialization
├── data/                # Database files (created at runtime)
├── docs/                # Documentation
├── .env                 # Environment variables (not in git)
├── requirements.txt     # Python dependencies
└── README.md
```

### Key Improvements in V2

**Reliability:**
- Eliminated APScheduler (V1 missed jobs by minutes/hours)
- Custom asyncio polling scheduler checks every 30 seconds
- Database-backed execution log prevents duplicate firing
- Jobs fire within 15-second window or are skipped (fail-fast)

**Architecture:**
- Single async process (no threading issues)
- Database as source of truth (survives restarts)
- Socket Mode for persistent WebSocket connection
- Structured logging for observability

## Troubleshooting

### Bot Not Starting

Check:
1. Environment variables are set correctly
2. Database directory exists and is writable
3. Slack tokens are valid
4. Python version is 3.10+

### Schedules Not Firing

Check:
1. Schedule is active (not paused)
2. Current day is in active days
3. Time is correct in UTC conversion
4. Bot is in the channel
5. Logs for error messages

### Modal Errors

If you see "channel_id not found" errors:
- Always run `/standup` from the channel you want to configure
- The bot stores schedules per channel

## Monitoring

Key logs to watch:
- `=== STANDUP JOB TRIGGERED ===` - Job fired successfully
- `=== PTO ANNOUNCEMENT TRIGGERED ===` - PTO announcement fired
- `Scheduler tick:` - Scheduler is running (every 30s)
- Errors related to Slack API

## Support

For issues, questions, or contributions:
1. Check [docs/architecture.md](docs/architecture.md) for design details
2. Check [docs/product_requirements.md](docs/product_requirements.md) for feature specs
3. Review logs for error details

## License

Internal use only.
