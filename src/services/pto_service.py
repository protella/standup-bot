"""PTO service for managing out-of-office schedules and announcements."""
from typing import List, Dict, Optional
from datetime import datetime, date
from sqlalchemy.orm import Session
from sqlalchemy import and_
from aiohttp import ClientConnectionError
from slack_sdk.web.async_client import AsyncWebClient
from slack_sdk.errors import SlackApiError
from src.models.pto_schedule import PTOSchedule
from src.utils.formatters import format_pto_announcement
from src.utils.logger import get_logger
from src.utils.retry import retry_on_connection_error

logger = get_logger(__name__)


class PTOService:
    """Handles PTO/out-of-office management and announcements."""

    def __init__(self, db: Session):
        self.db = db

    def create_pto(
        self,
        user_id: str,
        user_name: str,
        start_date: date,
        end_date: date,
        note: str,
        announcement_channels: List[str],
    ) -> PTOSchedule:
        """
        Create a new PTO entry.

        Args:
            user_id: Slack user ID
            user_name: User's display name
            start_date: Start date
            end_date: End date
            note: Optional note about PTO
            announcement_channels: List of channel IDs

        Returns:
            Created PTOSchedule instance
        """
        pto = PTOSchedule(
            user_id=user_id,
            user_name=user_name,
            start_date=start_date,
            end_date=end_date,
            note=note,
            announcement_channels=announcement_channels,
        )

        self.db.add(pto)
        self.db.commit()
        self.db.refresh(pto)

        logger.info(
            f"Created PTO entry: id={pto.id}, user={user_id}, "
            f"dates={start_date} to {end_date}"
        )

        return pto

    def get_pto_for_user(self, user_id: str) -> List[PTOSchedule]:
        """
        Get all upcoming PTO entries for a user.

        Args:
            user_id: Slack user ID

        Returns:
            List of PTOSchedule instances
        """
        today = date.today()

        ptos = (
            self.db.query(PTOSchedule)
            .filter(
                PTOSchedule.user_id == user_id, PTOSchedule.end_date >= today
            )
            .order_by(PTOSchedule.start_date)
            .all()
        )

        return ptos

    def get_pto_by_id(self, pto_id: int) -> Optional[PTOSchedule]:
        """
        Get a PTO entry by ID.

        Args:
            pto_id: PTO entry ID

        Returns:
            PTOSchedule instance or None
        """
        return self.db.query(PTOSchedule).filter(PTOSchedule.id == pto_id).first()

    def update_pto(
        self,
        pto_id: int,
        start_date: date,
        end_date: date,
        note: Optional[str],
        announcement_channels: List[str],
    ) -> Optional[PTOSchedule]:
        """
        Update an existing PTO entry.

        Args:
            pto_id: PTO entry ID
            start_date: First day out
            end_date: Last day out
            note: Optional note
            announcement_channels: List of channel IDs for announcements

        Returns:
            Updated PTOSchedule instance or None if not found
        """
        pto = self.db.query(PTOSchedule).filter(PTOSchedule.id == pto_id).first()
        if not pto:
            return None

        pto.start_date = start_date
        pto.end_date = end_date
        pto.note = note
        pto.announcement_channels = announcement_channels

        self.db.commit()
        self.db.refresh(pto)

        logger.info(f"Updated PTO entry: id={pto_id}")

        return pto

    def delete_pto(self, pto_id: int) -> bool:
        """
        Delete a PTO entry.

        Args:
            pto_id: PTO entry ID

        Returns:
            True if deleted, False if not found
        """
        pto = self.db.query(PTOSchedule).filter(PTOSchedule.id == pto_id).first()
        if not pto:
            return False

        self.db.delete(pto)
        self.db.commit()

        logger.info(f"Deleted PTO entry: id={pto_id}")

        return True

    def get_users_out_today(self) -> List[PTOSchedule]:
        """
        Get all PTO entries that are active today.

        Returns:
            List of PTOSchedule instances for today
        """
        today = date.today()

        ptos = (
            self.db.query(PTOSchedule)
            .filter(
                and_(
                    PTOSchedule.start_date <= today,
                    PTOSchedule.end_date >= today,
                )
            )
            .all()
        )

        return ptos

    async def post_daily_pto_announcements(self, client: AsyncWebClient):
        """
        Post out-of-office announcements to all relevant channels.

        Args:
            client: Slack AsyncWebClient
        """
        ptos = self.get_users_out_today()

        if not ptos:
            logger.info("No PTO entries for today - skipping announcements")
            return

        # Group users by channel
        channel_users: Dict[str, List[Dict[str, str]]] = {}

        for pto in ptos:
            user_info = {
                "user_id": pto.user_id,
                "user_name": pto.user_name,
                "note": pto.note,
            }

            for channel_id in pto.announcement_channels:
                if channel_id not in channel_users:
                    channel_users[channel_id] = []
                channel_users[channel_id].append(user_info)

        # Post announcement to each channel
        for channel_id, users in channel_users.items():
            try:
                # Remove duplicates (same user might have multiple PTO entries)
                unique_users = {user["user_id"]: user for user in users}.values()

                message = format_pto_announcement(list(unique_users))

                await retry_on_connection_error(
                    lambda cid=channel_id, msg=message: client.chat_postMessage(
                        channel=cid, text=msg
                    ),
                    description=f"PTO announcement ({channel_id})",
                )

                logger.info(
                    f"Posted PTO announcement to {channel_id} with {len(unique_users)} users"
                )

            except SlackApiError as e:
                error_code = e.response.get("error", "")
                logger.warning(
                    f"Slack API error posting PTO announcement: {error_code}, "
                    f"channel={channel_id}"
                )
                # Continue with other channels
            except ClientConnectionError as e:
                logger.warning(
                    f"Connection error posting PTO announcement after retries, "
                    f"channel={channel_id}: {e}"
                )
                # Continue with other channels

        logger.info(f"Completed PTO announcements for {len(channel_users)} channels")
