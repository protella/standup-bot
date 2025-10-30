# Testing Standup Bot V2

## Setup Complete ✅

The following has been completed:
- ✅ Virtual environment created (`venv/`)
- ✅ Dependencies installed
- ✅ Database initialized (`data/standup.db`)
- ✅ All imports validated
- ✅ Code compiles successfully

## Running the Bot

### 1. Activate Virtual Environment

```bash
source venv/bin/activate
```

### 2. Verify Environment Variables

Make sure `.env` has your Slack tokens:

```bash
cat .env
```

Required variables:
- `SLACK_BOT_TOKEN` - Bot token from Slack app
- `SLACK_APP_TOKEN` - App-level token for Socket Mode
- `SLACK_SIGNING_SECRET` - Signing secret from Slack app

### 3. Start the Bot

```bash
python3 app.py
```

Or alternatively:
```bash
python3 -m src.main
```

Expected output:
```
2025-10-15 XX:XX:XX,XXX - src.main - INFO - Starting Standup Bot V2...
2025-10-15 XX:XX:XX,XXX - src.main - INFO - Initializing database...
2025-10-15 XX:XX:XX,XXX - src.main - INFO - Database initialized
2025-10-15 XX:XX:XX,XXX - src.main - INFO - Starting async tasks...
2025-10-15 XX:XX:XX,XXX - src.scheduler.polling_scheduler - INFO - Standup scheduler started
2025-10-15 XX:XX:XX,XXX - src.scheduler.polling_scheduler - INFO - PTO scheduler started
⚡️ Bolt app is running! (Socket Mode)
```

### 4. Test in Slack

1. Invite the bot to a channel: `/invite @StandupBot`
2. Create a schedule: `/standup`
3. Fill out the form and submit
4. Wait for the scheduled time (or set it to fire in 1-2 minutes for testing)
5. Click "Submit Update" when the prompt appears
6. Verify your standup response posts correctly

## Testing Checklist

### Schedule Management
- [ ] `/standup` command opens modal
- [ ] Create schedule with all fields
- [ ] Schedule appears in management view
- [ ] Edit schedule changes persist
- [ ] Pause/Resume toggles status
- [ ] Delete schedule removes it

### Standup Prompts
- [ ] Prompt posts at scheduled time (±30 seconds)
- [ ] Prompt includes schedule name
- [ ] `@here` mention appears if enabled
- [ ] Button opens submission modal
- [ ] Questions appear in modal

### Standup Submissions
- [ ] Submit new standup
- [ ] Response posts to channel/thread
- [ ] Edit existing standup (click button again)
- [ ] "edited" tag appears on updated responses
- [ ] Old button shows warning

### PTO Management
- [ ] `/pto` command opens modal
- [ ] Create PTO entry
- [ ] PTO appears in list
- [ ] Delete PTO removes it
- [ ] Daily announcement posts at configured time

### Scheduler Reliability
- [ ] Jobs fire within 15 seconds of scheduled time
- [ ] No duplicate jobs (check execution_log table)
- [ ] Bot survives restart (restart app, jobs resume)
- [ ] Scheduler logs appear every 30 seconds

## Database Inspection

Check database contents:

```bash
sqlite3 data/standup.db

# View all tables
.tables

# View schedules
SELECT * FROM standup_schedules;

# View execution log
SELECT * FROM job_execution_log ORDER BY executed_at DESC LIMIT 10;

# View responses
SELECT * FROM standup_responses ORDER BY submitted_at DESC LIMIT 10;

# Exit
.quit
```

## Logs

Watch logs in real-time:

```bash
# Just run the app - logs go to stdout
python3 -m src.main | tee app.log
```

Key log patterns to look for:
- `Standup scheduler started` - Scheduler is running
- `=== STANDUP JOB TRIGGERED ===` - Job fired
- `Posted standup prompt for schedule X` - Prompt sent successfully
- `Scheduler tick: ...` - Scheduler polling (every 30s)

## Common Issues

### "Module not found" errors
```bash
source venv/bin/activate
pip install -r requirements.txt
```

### Bot not starting
- Check Slack tokens are set in `.env`
- Verify tokens are valid in Slack app settings
- Check Socket Mode is enabled

### Jobs not firing
- Check schedule is active (not paused)
- Verify time is correct in schedule's timezone
- Check bot is in the channel
- Look for errors in logs

### Modal errors
- Always run `/standup` from the channel you want to configure
- Ensure bot has necessary permissions

## Architecture

This is V2 with these key improvements over V1:

**Reliability:**
- Custom asyncio polling scheduler (no APScheduler)
- Checks database every 30 seconds for due jobs
- Database-backed execution log prevents duplicates
- Fail-fast: jobs >15s late are skipped

**Design:**
- Single async process (no threading)
- Socket Mode for persistent connection
- Database as source of truth (survives restarts)

See [docs/architecture.md](docs/architecture.md) for full details.

## Ready to Test

The implementation is complete and ready for testing. All core functionality is in place:

1. ✅ Schedule management (create, edit, pause, delete)
2. ✅ Daily standup prompts (time-based, timezone-aware)
3. ✅ Standup submissions (new and edit)
4. ✅ PTO management and daily announcements
5. ✅ Custom asyncio polling scheduler
6. ✅ Database persistence
7. ✅ Error handling

Start the bot and test away!
