#!/usr/bin/env python3
"""
Test script to manually trigger PTO announcements.

This allows you to test PTO announcements immediately without waiting
for the scheduled time (9:00 AM by default).

Usage:
    python scripts/test_pto_announcement.py
"""

import asyncio
import os
import sys
from pathlib import Path

# Add parent directory to Python path
parent_dir = Path(__file__).parent.parent
sys.path.insert(0, str(parent_dir))

from dotenv import load_dotenv
from slack_sdk.web.async_client import AsyncWebClient

from src.database import SessionLocal
from src.services.pto_service import PTOService


async def test_pto_announcement():
    """Manually trigger PTO announcement for today."""

    # Load environment variables
    load_dotenv()

    slack_bot_token = os.getenv("SLACK_BOT_TOKEN")
    if not slack_bot_token:
        print("❌ SLACK_BOT_TOKEN not found in environment variables")
        return

    # Initialize Slack client
    client = AsyncWebClient(token=slack_bot_token)

    # Initialize database session
    db = SessionLocal()

    try:
        print("🔍 Checking for PTO entries active today...")

        # Create PTO service
        pto_service = PTOService(db)

        # Get users out today
        ptos = pto_service.get_users_out_today()

        if not ptos:
            print("ℹ️  No PTO entries for today.")
            print("   Add a PTO entry with today's date using /pto command to test.")
            return

        print(f"✅ Found {len(ptos)} PTO entry/entries for today:")
        for pto in ptos:
            print(f"   - {pto.user_name} ({pto.start_date} to {pto.end_date})")
            print(f"     Channels: {', '.join(pto.announcement_channels)}")
            if pto.note:
                print(f"     Note: {pto.note}")

        print("\n📢 Posting PTO announcements...")

        # Post announcements
        await pto_service.post_daily_pto_announcements(client)

        print("✅ PTO announcements posted successfully!")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(test_pto_announcement())
