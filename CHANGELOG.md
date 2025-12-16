# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [2.0.0] - 2025-12-16

Complete rewrite for reliability. V1 used APScheduler which frequently missed scheduled jobs by minutes or hours. V2 replaces this with a custom asyncio polling scheduler.

### Added
- Custom asyncio polling scheduler that checks database every 30 seconds
- Database-backed job execution log to prevent duplicate firing
- PTO/out-of-office management with daily announcements
- PTO edit functionality for updating existing entries
- Multi-channel PTO announcements
- Timezone-aware scheduling with DST support
- Thread posting option for standup responses
- Schedule pause/resume functionality
- Ephemeral confirmation messages

### Changed
- Replaced APScheduler with custom polling scheduler
- Jobs now fire within 15-second window or are skipped (fail-fast)
- Switched to Socket Mode for persistent WebSocket connection
- Single async process architecture (no threading)
- Database is now source of truth (survives restarts)

### Fixed
- Jobs no longer miss scheduled times
- Duplicate job execution prevented via execution log
- DST transitions handled correctly
- Bot survives restarts without losing scheduled jobs

### Removed
- APScheduler dependency
- Threading-based job execution

## [1.0.0] - 2025-10-01

Initial release.

### Added
- Daily standup schedule creation via `/standup` command
- Interactive standup submission modals
- Configurable standup questions
- Multi-schedule support per channel
- Basic timezone support

### Known Issues
- APScheduler frequently missed scheduled jobs (fixed in v2.0.0)
