# Standup Bot - Product Requirements Document (PRD)

**Version:** 2.0
**Last Updated:** 2025-10-10
**Status:** Requirements for V2 Re-architecture

---

## Executive Summary

A Slack-based standup bot that enables teams to schedule recurring standup prompts and manage PTO/OOO announcements. The bot must reliably trigger daily standup prompts at specified times across multiple timezones, allow users to submit standup updates through an interactive modal, and automatically announce team members who are out of office.

**Critical Requirement:** All scheduled events MUST fire exactly on time, every time. Previous implementation using APScheduler failed to meet this requirement, making the system unreliable and unacceptable for production use.

---

## Problem Statement

Teams need a lightweight, reliable way to:
1. Schedule daily standup prompts in Slack channels at specific times
2. Collect standup updates from team members through a simple interface
3. Announce PTO/OOO schedules to relevant channels automatically
4. Manage multiple standup schedules per channel with different configurations

**Pain Points:**
- Manual standup management is tedious and inconsistent
- Hard to track who is out of office across multiple channels
- Existing solutions are either too complex or unreliable
- Timezone handling is error-prone in manual processes

---

## User Personas

### Primary Users

**Team Lead / Scrum Master**
- Creates and manages standup schedules for their team channels
- Configures standup questions, timing, and posting preferences
- Monitors team participation (future: analytics)

**Team Member**
- Receives daily standup prompts
- Submits standup updates through bot interface
- Manages their PTO/OOO announcements

**Multi-team Member**
- Participates in multiple standups across different channels
- Needs PTO announcements to reach all relevant channels
- May have different standup times for different teams

---

## Core Features

### 1. Standup Schedule Management

#### 1.1 Create Standup Schedule

**User Story:** As a team lead, I want to create a recurring standup schedule so my team receives daily prompts automatically.

**Requirements:**

**Schedule Configuration:**
- **Schedule Name/Label** (Required)
  - User-defined name (e.g., "DevOps Daily", "Sprint Standup")
  - Helps distinguish multiple schedules in same channel
  - Unique IDs prevent conflicts even with duplicate names

- **Time Selection** (Required)
  - Hour: Dropdown 1-12
  - Minute: Dropdown 00-59 (1-minute granularity)
  - AM/PM: Dropdown
  - Controls displayed horizontally in single row
  - No text input - prevents format errors

- **Timezone** (Required)
  - Dropdown with common timezones
  - Canonical format: America/New_York (not US/Eastern)
  - Supported timezones:
    - US: Eastern, Central, Mountain, Phoenix (no DST), Pacific, Alaska, Hawaii
    - Europe: London, Paris, Berlin, Kyiv (Ukraine)
    - Asia: Tokyo, Shanghai, Dubai
    - Other: Sydney, Auckland, UTC
  - Sorted alphabetically

- **Active Days** (Required)
  - Checkboxes: Monday through Sunday
  - At least one day must be selected
  - Default: Monday-Friday pre-selected

- **Post Location** (Required)
  - Radio buttons: "Channel" or "Thread"
  - Channel: Posts standup prompt directly in channel
  - Thread: Creates a thread for standup responses

- **Mention @here** (Optional)
  - Checkbox to include `<!here>` in standup prompt
  - Alerts all active channel members
  - Default: Unchecked

- **Custom Questions** (Required)
  - Textarea: One question per line
  - Default questions provided:
    ```
    What did you work on yesterday?
    What are you working on today?
    Any blockers?
    ```
  - Minimum: 1 question
  - Maximum: 10 questions

**UI/UX Requirements:**
- Modal opens when user runs `/standup` command
- If user has existing schedules, show management view with "Create New Schedule" button
- If no schedules exist, open creation modal directly
- Form validation before submission:
  - Name cannot be empty
  - At least one day selected
  - At least one question provided
- Clear error messages inline for failed validations
- Success confirmation shown as ephemeral message (only visible to user)

**Success Criteria:**
- Schedule saved to database with all configuration
- Scheduler job created for specified time/days
- User receives confirmation message with next run time
- Schedule appears in management view

---

#### 1.2 View/Manage Standup Schedules

**User Story:** As a user, I want to see all my standup schedules and manage them in one place.

**Requirements:**

**Management View (Modal):**
- Triggered by `/standup` command
- Shows all schedules created by user in current channel
- For each schedule, display:
  - ✅/⏸️ Status emoji (Active/Paused)
  - **Schedule Name** (bold)
  - Time: `HH:MM AM/PM Timezone` (local time)
  - Days: `Mon, Tue, Wed` (abbreviated)
  - Location: `Channel` or `Thread` (capitalized)
  - Status: `Active` or `Paused` (text)
  - **[Edit]** button (right-aligned)
  - **[Pause/Resume]** button (below)
  - **[Delete]** button (below, red)
- Divider line between schedules
- **[➕ Create New Schedule]** button at bottom (blue/primary)
- **[Close]** button to dismiss modal

**Interaction Requirements:**
- Edit: Opens pre-filled modal with current schedule configuration
- Pause/Resume: Toggles `is_active` status without opening modal
  - Shows confirmation: "✅ Schedule is now *paused*" (ephemeral)
  - Updates scheduler jobs (removes when paused, re-adds when resumed)
- Delete: Removes schedule and shows confirmation
  - If last schedule, closes modal automatically
  - Shows confirmation: "✅ Schedule deleted" (ephemeral)
- Create New: Pushes new modal on top (modal stacking)

**Permissions:**
- Users can only see/manage schedules they created
- Multiple users can create schedules in same channel
- All schedules fire independently

**Edge Cases:**
- Empty state: If no schedules exist, skip management view and open creation modal directly
- Single schedule: Show management view normally (don't skip to edit)
- Deleted channels: Schedules auto-cleanup when channel no longer exists

---

#### 1.3 Edit Standup Schedule

**User Story:** As a user, I want to update my standup schedule configuration without recreating it.

**Requirements:**
- Triggered by clicking **[Edit]** button in management view
- Opens modal pre-filled with current schedule values:
  - Name field populated
  - Time dropdowns show current hour/minute/AM-PM
  - Timezone dropdown shows current timezone
  - Active days checkboxes pre-selected
  - Post location radio pre-selected
  - Mention @here checkbox pre-selected if enabled
  - Questions textarea populated with current questions (one per line)
- Form validation same as creation
- On submit:
  - Updates database record
  - Removes old scheduler job
  - Creates new scheduler job with updated config
  - Closes edit modal AND management modal (clears entire modal stack)
  - Shows confirmation: "✅ Standup schedule updated successfully! Run `/standup` to view your schedules." (ephemeral)

**UI/UX:**
- Modal title: "Edit Standup Schedule"
- Submit button text: "Save Changes"
- User should not have to click "Close" twice
- Single action closes all modals

---

#### 1.4 Pause/Resume Schedule

**User Story:** As a user, I want to temporarily disable a standup schedule without deleting it.

**Requirements:**
- Triggered by clicking **[Pause]** or **[Resume]** button
- No modal/confirmation dialog - immediate action
- Toggles `is_active` flag in database
- Updates scheduler:
  - Pause: Removes job from scheduler
  - Resume: Re-adds job to scheduler with existing config
- Updates management modal to reflect new status
- Shows confirmation (ephemeral):
  - Pause: "✅ Schedule is now *paused*"
  - Resume: "✅ Schedule is now *active*"

**Visual Feedback:**
- Status emoji changes: ✅ → ⏸️ or vice versa
- Button text changes: "Pause" ↔ "Resume"
- Status text changes: "Active" ↔ "Paused"

---

#### 1.5 Delete Schedule

**User Story:** As a user, I want to permanently remove a standup schedule I no longer need.

**Requirements:**
- Triggered by clicking **[Delete]** button (red/danger style)
- No confirmation dialog - immediate deletion (use red color as warning)
- Removes schedule from database
- Removes scheduler job
- Updates management modal:
  - If other schedules exist: Refreshes list
  - If last schedule: Closes modal automatically
- Shows confirmation: "✅ Schedule deleted" (ephemeral)
  - If last schedule: "✅ Last schedule deleted"

**Cascade Behavior:**
- Deleting schedule also deletes all associated standup responses
- Historical data is removed (intentional - keeps database clean)

---

### 2. Daily Standup Prompts

#### 2.1 Automated Standup Trigger

**User Story:** As a team, we want to receive standup prompts automatically at our configured time, every time, without fail.

**Requirements:**

**Trigger Reliability (CRITICAL):**
- Jobs MUST fire within 15 seconds of scheduled time
- Jobs that are >15 seconds late should NOT fire (prevents confusion)
- System must handle:
  - Long-running processes without blocking scheduler
  - Network disconnections/reconnections
  - Server restarts (jobs resume from database)
  - Timezone changes (DST transitions)
- **Zero tolerance for missed executions** - this is non-negotiable

**Prompt Message:**
- Posted to configured channel or thread
- Format:
  ```
  [<!here> ]🌅 Daily Standup Time!

  Click the button below to submit your standup update.

  [Submit Update]
  ```
- `<!here>` only included if `mention_here` is enabled
- Button labeled "Submit Update" (blue/primary style)
- Button includes metadata:
  - Schedule ID
  - Post date (YYYY-MM-DD format)
  - Channel ID
  - Message timestamp (for threading)

**Post Location:**
- **Channel mode**: Posts directly in channel
- **Thread mode**: Creates thread, posts prompt as parent message

**Day Filtering:**
- Only triggers on days configured in `active_days`
- Uses day-of-week in schedule's timezone (not UTC)
- Monday=0, Tuesday=1, ..., Sunday=6

**Logging:**
- Log when job is scheduled: `Added standup job standup_X for HH:MM UTC on days [0,1,2,3,4]`
- Log when job fires: `=== STANDUP JOB TRIGGERED === Schedule ID: X`
- Log when prompt is posted: `Posted standup prompt for schedule X in channel Y`
- Log if job is missed: `⚠ Job missed: standup_X`
- **Never fire a missed job** (prevents late/duplicate prompts)

**Error Handling:**
- If channel doesn't exist: Auto-delete schedule, log warning
- If bot not in channel: Log warning, show ephemeral error to creator
- If Slack API fails: Log error, retry next day
- All errors must not crash the scheduler

---

#### 2.2 Standup Submission

**User Story:** As a team member, I want to quickly submit my standup update by clicking a button.

**Requirements:**

**Button Click Validation:**
- Check if button is from today's prompt
  - Button value contains post date (YYYY-MM-DD)
  - Compare to current date (UTC)
  - If dates don't match: Show warning (ephemeral)
    ```
    ⚠️ This standup is from a previous day.
    Please use today's standup prompt to submit your update.
    ```
  - Prevent submission from old buttons

**One Submission Per Day:**
- Check if user already submitted standup for this schedule today
  - Query: `schedule_id`, `user_id`, `submitted_at` within today (UTC)
- If existing submission found:
  - Pre-fill modal with previous answers
  - Change modal title: "Update Standup" (instead of "Submit Standup")
  - Change button text: "Update" (instead of "Submit")
  - Store `response_id` for update operation

**Modal Display:**
- Title: "Submit Standup" or "Update Standup" (based on edit state)
- Dynamic questions: One text input per question from schedule config
- Questions display in configured order
- Each input is multi-line textarea (allows longer answers)
- Submit button: "Submit" or "Update" (based on edit state)
- Cancel button: "Cancel" (closes modal)

**Form Validation:**
- All questions must have non-empty answers
- Show inline error if user tries to submit with empty answers
- Error message: "Please answer all questions"

**Submission Success:**
- Save to database:
  - New submission: Create `StandupResponse` record
  - Update: Update existing `StandupResponse` record, change `submitted_at` timestamp
- Post formatted response to channel/thread
- Close modal
- User sees their response immediately

---

#### 2.3 Standup Response Display

**User Story:** As a team, we want to see everyone's standup updates in a clear, formatted way.

**Requirements:**

**Response Format:**
```
📊 *Standup Update* - @username[ _(edited)_]

---

*Question 1 from config?*
User's answer here...

*Question 2 from config?*
User's answer here...

*Question 3 from config?*
User's answer here...
```

**Formatting Rules:**
- Header: "📊 *Standup Update* - @username"
- If edited: Append " _(edited)_" in italics after username
- Divider line after header
- Each question:
  - Bold question text with asterisks
  - Answer on next line (not bold)
  - Blank line between Q&A pairs

**Post Location:**
- **Channel mode**: Post response directly in channel
- **Thread mode**: Post response in thread created by prompt
  - Use `thread_ts` from prompt message

**Edit Indicator:**
- First submission: No indicator
- Updated submission: Show "_(edited)_" after username
- Timestamp updated to reflect latest edit time

**User Mentions:**
- @username automatically links to Slack user profile
- Clicking mention opens user's profile in Slack

---

### 3. PTO/Out of Office Management

#### 3.1 Add PTO Entry

**User Story:** As a team member, I want to notify relevant channels when I'll be out of office.

**Requirements:**

**PTO Form (Modal):**
- Triggered by `/pto` command in any channel
- Fields:
  - **Start Date** (Required)
    - Date picker
    - Cannot be in the past (validation)
    - Default: Today
  - **End Date** (Required)
    - Date picker
    - Must be >= start date (validation)
    - Default: Today
  - **Note** (Optional)
    - Text input, single line
    - Placeholder: "e.g., Vacation, Sick leave, Conference"
    - Max length: 100 characters
  - **Announcement Channels** (Required)
    - Multi-channel selector
    - Default: Current channel pre-selected
    - User can add/remove channels
    - At least one channel required
- Existing PTO list shown below form (read-only display)

**Form Validation:**
- Start date not in past
- End date >= start date
- At least one channel selected
- Show inline errors for invalid inputs

**Submission Success:**
- Save to database with:
  - User ID
  - User name (cached from Slack API)
  - Date range
  - Note
  - Array of channel IDs
- Close modal
- Show confirmation (ephemeral):
  ```
  ✅ PTO scheduled for [date range]
  Announcements will be posted to: #channel1, #channel2
  ```

**Storage:**
- Store each PTO entry independently (no date range expansion)
- Query checks if current date falls within range at announcement time

---

#### 3.2 View PTO Entries

**User Story:** As a user, I want to see all my upcoming PTO entries in one place.

**Requirements:**

**PTO List Display:**
- Shown in modal when user runs `/pto`
- Below the PTO form (add new entry at top, list below)
- For each entry:
  ```
  📅 [Start Date] - [End Date]
  Note: [User's note]
  Channels: #channel1, #channel2, #channel3
  [Delete] button (red)

  ---
  ```
- Date format: `Oct 15, 2025` or `Oct 15 - 17, 2025` (if multi-day)
- Single day: Show just one date
- Multi-day: Show range
- Sorted by start date (earliest first)

**Empty State:**
- If no PTO entries: Show placeholder text
  ```
  No upcoming PTO scheduled.
  Use the form above to add your out-of-office dates.
  ```

---

#### 3.3 Delete PTO Entry

**User Story:** As a user, I want to cancel a PTO entry if my plans change.

**Requirements:**
- Triggered by clicking **[Delete]** button on PTO entry
- No confirmation dialog - immediate deletion
- Removes from database
- Updates modal to remove entry from list
- Show confirmation (ephemeral): "✅ PTO entry deleted"

**Effect:**
- Entry removed immediately
- No announcements will be posted for this PTO
- Historical announcements already posted are not removed (intentional)

---

#### 3.4 Daily PTO Announcements

**User Story:** As a team, we want to know who is out of office each day without manual announcements.

**Requirements:**

**Trigger Schedule:**
- Runs once per day at configured time
  - Time: `WORKDAY_START_TIME` env var (default: 09:00)
  - Timezone: `DEFAULT_TIMEZONE` env var (default: America/New_York)
- Fires 7 days a week (no day filtering)

**Query Logic:**
- Find all PTO entries where:
  - `start_date <= today <= end_date`
- Group users by `announcement_channels`
- For each channel, collect list of users out today

**Announcement Format:**
```
🏖️ *Out of Office Today*

---

• @john.doe - Vacation
• @jane.smith - Personal day
• @bob.jones

---

_Have a great day, team!_
```

**Formatting Rules:**
- Header: "🏖️ *Out of Office Today*"
- Divider after header
- One line per user: `• @username[ - Note]`
- If note exists: Show after username with dash
- If no note: Just show username
- Sorted alphabetically by user name
- Divider after list
- Footer: "_Have a great day, team!_" (italics)

**Multi-Channel Logic:**
- User A: [#general, #team-alpha]
- User B: [#general, #engineering]
- Result:
  - #general: Announcement with A, B
  - #team-alpha: Announcement with A
  - #engineering: Announcement with B

**Edge Cases:**
- If no one out today: Don't post anything (silent)
- If bot not in channel: Log warning, skip that channel
- If Slack API fails: Log error, retry next day
- If multiple users with same name: Use Slack user ID (guaranteed unique)

---

### 4. Error Handling & Edge Cases

#### 4.1 Channel Access Errors

**Scenarios:**
- Bot not invited to channel
- Channel deleted
- Bot removed from channel
- Channel archived

**Handling:**
- Detect Slack API errors: `channel_not_found`, `not_in_channel`, `missing_scope`
- Log warning (not error): `Slack API error: channel_not_found (user: X, channel: Y)`
- Do NOT show stack traces
- For scheduled jobs: Auto-delete orphaned schedules
- For user actions: Show ephemeral message:
  ```
  ❌ Cannot access this channel.
  Please invite the bot to the channel first.
  ```

---

#### 4.2 Invalid User Input

**Time Selection:**
- Dropdowns prevent invalid time formats
- No text input = no parsing errors

**Date Selection:**
- Date pickers prevent invalid dates
- Validation ensures end >= start

**Questions:**
- At least one question required
- Each question must be non-empty
- Show inline errors if validation fails

---

#### 4.3 Concurrent Edits

**Scenario:** Two users editing same schedule simultaneously

**Handling:**
- Last write wins (simple, acceptable for MVP)
- Schedule ID used for updates (not channel+time lookup)
- No optimistic locking required

---

#### 4.4 Timezone/DST Changes

**Requirements:**
- Store times in UTC in database
- Convert from user's selected timezone at schedule creation
- Scheduler uses UTC cron times (immune to DST)
- User sees local time in UI
- Handle DST transitions gracefully:
  - 2 AM → 3 AM (spring forward): Job fires at 3 AM
  - 2 AM → 1 AM (fall back): Job fires once at 2 AM (first occurrence)

---

#### 4.5 Bot Restart/Deployment

**Requirements:**
- On startup: Load all active schedules from database
- Re-create scheduler jobs for each schedule
- Log: "Loaded X active standup schedules"
- Jobs resume exactly where they left off
- No duplicate prompts
- No missed prompts

---

### 5. Non-Functional Requirements

#### 5.1 Reliability (CRITICAL)

**Uptime:**
- 99.9% uptime target
- Scheduled jobs must fire within 15 seconds of target time
- Zero tolerance for missed executions

**Monitoring:**
- Log all job executions
- Log all errors with context
- Alert if job fails to fire (external monitoring required)

**Data Integrity:**
- No data loss on restart
- Database transactions for all writes
- Foreign key constraints enforced

---

#### 5.2 Performance

**Response Times:**
- Slash commands: < 3 seconds
- Modal opens: < 1 second
- Standup submission: < 2 seconds
- Message posting: < 2 seconds

**Scalability:**
- Support 100 concurrent standup schedules
- Support 500 team members
- Support 50 channels
- Database: SQLite sufficient for MVP (easy upgrade to PostgreSQL)

---

#### 5.3 Security

**Data Protection:**
- Secrets in environment variables (never committed)
- Slack signing secret validates all requests
- Database outside web root
- No PII beyond what Slack provides

**Authentication:**
- Slack handles user authentication
- Bot validates requests via signing secret
- No separate login system required

**Authorization:**
- Users can only edit/delete schedules they created
- Users can only delete their own PTO entries
- No admin roles required for MVP

---

#### 5.4 Usability

**Learning Curve:**
- New users should understand within 5 minutes
- No training required
- Self-explanatory UI
- Inline help text where needed

**Accessibility:**
- Works in Slack mobile app
- Works in Slack desktop app
- Works in Slack web app
- Compatible with screen readers (Slack handles this)

**Error Messages:**
- Clear, actionable error messages
- No technical jargon
- Suggest fixes when possible

---

### 6. Technical Constraints

#### 6.1 Platform

**Slack Integration:**
- Slack Bolt framework required
- Socket Mode OR HTTP mode (to be determined in V2)
- OAuth scopes: `commands`, `chat:write`, `channels:read`, `users:read`

**Deployment:**
- Linux server (Ubuntu 24.04+)
- Python 3.10+
- Must handle restarts gracefully
- Must survive server reboots

---

#### 6.2 Database

**Storage:**
- SQLite for MVP (single file, easy backups)
- PostgreSQL upgrade path (change connection string only)
- WAL mode for better concurrency

**Schema:**
- Three tables: `standup_schedules`, `standup_responses`, `pto_schedules`
- Foreign keys enforced
- Indexes on frequently queried columns

---

#### 6.3 Scheduling (V2 MUST SOLVE)

**Requirements:**
- **Reliable job execution** - MUST fire on time
- **Database-driven** - Jobs resume after restart
- **Timezone-aware** - Handle DST correctly
- **No missed jobs** - Zero tolerance

**V1 Failed Approach:**
- APScheduler BackgroundScheduler: Jobs missed by minutes/hours
- APScheduler BlockingScheduler in thread: Still missed jobs
- Root cause: Python threading unreliable for precise timing

**V2 Constraints:**
- DO NOT use APScheduler unless proven reliable
- Consider: System cron + database polling
- Consider: External job queue (Celery, RQ)
- Consider: Cloud scheduler (AWS EventBridge, GCP Scheduler)
- **Solution must be proven in production environments**

---

### 7. Future Enhancements (Out of Scope for V2)

**Not Required for V2, but keep architecture flexible for:**

- Standup analytics dashboard
  - Participation rates
  - Response times
  - Question insights
- Standup reminders
  - DM users who haven't submitted after X hours
  - Configurable reminder schedule
- Holiday calendar integration
  - Skip standups on holidays
  - Auto-detect holidays by timezone
- Recurring PTO
  - "Every Friday" patterns
  - Work-from-home schedules
- Custom announcement templates
  - Let users customize PTO announcement format
  - Branded messages
- Multi-workspace support
  - Same bot across multiple Slack workspaces
  - Centralized management
- Web dashboard
  - Manage schedules outside Slack
  - View analytics
  - Export data

---

## Success Metrics

### Launch Criteria (V2)

- [ ] All scheduled jobs fire within 15 seconds of target time
- [ ] Zero missed executions over 7-day test period
- [ ] Zero "missed by" warnings in logs
- [ ] Bot survives server restart without missing jobs
- [ ] Bot handles Slack reconnections without missing jobs
- [ ] All CRUD operations work correctly
- [ ] All error cases handled gracefully
- [ ] No stack traces in production logs (only warnings)

### Post-Launch Metrics

**Reliability:**
- Uptime > 99.9%
- Job execution accuracy > 99.99%
- Zero unhandled exceptions

**Adoption:**
- 5+ teams using within first week
- 20+ standup schedules created
- 100+ standup responses submitted

**User Satisfaction:**
- Zero complaints about missed standups
- < 2% support tickets related to bugs
- Positive feedback from team leads

---

## Appendices

### A. UI Text Examples

**Ephemeral Messages (Only Visible to User):**
```
✅ Standup schedule created! Daily standup will run at 10:00 AM America/Chicago
✅ Standup schedule updated successfully! Run /standup to view your schedules.
✅ Schedule is now *paused*
✅ Schedule is now *active*
✅ Schedule deleted
✅ Last schedule deleted
✅ PTO scheduled for Oct 15-17, 2025
   Announcements will be posted to: #general, #team-alpha
✅ PTO entry deleted
❌ Cannot access this channel. Please invite the bot to the channel first.
⚠️ This standup is from a previous day. Please use today's standup prompt to submit your update.
```

**Channel Messages (Visible to All):**
```
<!here> 🌅 Daily Standup Time!

Click the button below to submit your standup update.

[Submit Update]
```

```
📊 *Standup Update* - @johndoe

---

*What did you work on yesterday?*
Fixed the authentication bug and deployed to staging.

*What are you working on today?*
Working on the API performance improvements.

*Any blockers?*
Waiting for design approval on the new dashboard.
```

```
📊 *Standup Update* - @janedoe _(edited)_

---

*What did you work on yesterday?*
Code review and database optimization.

*What are you working on today?*
Writing unit tests for the new feature.

*Any blockers?*
None at the moment.
```

```
🏖️ *Out of Office Today*

---

• @johndoe - Vacation
• @janedoe - Conference
• @bobsmith

---

_Have a great day, team!_
```

---

### B. Data Models Summary

**StandupSchedule:**
- id, name, channel_id, creator_user_id
- schedule_time (UTC HH:MM), timezone
- active_days (JSON array [0-6])
- post_location, mention_here
- questions (JSON array)
- is_active, created_at, updated_at

**StandupResponse:**
- id, schedule_id, user_id, channel_id
- thread_ts (nullable)
- answers (JSON dict)
- submitted_at

**PTOSchedule:**
- id, user_id, user_name
- start_date, end_date, note
- announcement_channels (JSON array)
- created_at, updated_at

---

### C. Slash Commands

**/standup**
- Description: "Manage daily standup schedules"
- Opens: Management modal (if schedules exist) OR Creation modal (if none)
- Available: In all channels where bot is member

**/pto**
- Description: "Manage out of office / PTO announcements"
- Opens: PTO management modal with form and list
- Available: In all channels (works from any channel)

---

### D. Environment Variables

**Required:**
```env
SLACK_BOT_TOKEN=xoxb-...           # Bot token from Slack app
SLACK_APP_TOKEN=xapp-...           # App-level token (Socket Mode only)
SLACK_SIGNING_SECRET=...           # For request verification (HTTP mode only)
```

**Optional:**
```env
DATA_DIR=./data                    # Database directory
DATABASE_NAME=standup.db           # Database filename
DEFAULT_TIMEZONE=America/New_York  # For PTO announcements
WORKDAY_START_TIME=09:00          # Daily PTO announcement time (HH:MM)
PORT=3000                         # HTTP server port (if using HTTP mode)
```

---

## Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2025-10-07 | Initial architecture document |
| 2.0 | 2025-10-10 | Converted to PRD format, added all implemented features, removed architecture, documented scheduling failure, added critical reliability requirements |

---

**END OF DOCUMENT**
