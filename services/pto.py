"""
Business logic for PTO operations.
"""
import logging
from datetime import date
from collections import defaultdict
from models.database import get_db_session
from models.schemas import PTOSchedule

logger = logging.getLogger(__name__)


def create_pto_entry(user_id, user_name, start_date, end_date, note, channels):
    """
    Create a new PTO entry.

    Args:
        user_id: Slack user ID
        user_name: User's display name
        start_date: Start date (date object)
        end_date: End date (date object)
        note: Optional note text
        channels: List of channel IDs to announce in

    Returns:
        PTOSchedule instance
    """
    with get_db_session() as session:
        pto = PTOSchedule(
            user_id=user_id,
            user_name=user_name,
            start_date=start_date,
            end_date=end_date,
            note=note,
            announcement_channels=channels
        )
        session.add(pto)
        session.flush()
        pto_id = pto.id

    logger.info(f"Created PTO entry {pto_id} for user {user_id}: {start_date} to {end_date}")
    return pto


def get_user_pto_entries(user_id):
    """
    Get all PTO entries for a user.

    Args:
        user_id: Slack user ID

    Returns:
        List of PTOSchedule instances
    """
    with get_db_session() as session:
        entries = session.query(PTOSchedule).filter(
            PTOSchedule.user_id == user_id
        ).order_by(PTOSchedule.start_date.desc()).all()

        # Detach from session
        session.expunge_all()
        return entries


def delete_pto_entry(pto_id, user_id):
    """
    Delete a PTO entry (only if user owns it).

    Args:
        pto_id: PTO database ID
        user_id: Slack user ID (for ownership verification)

    Returns:
        True if deleted successfully
    """
    with get_db_session() as session:
        pto = session.query(PTOSchedule).filter(
            PTOSchedule.id == pto_id,
            PTOSchedule.user_id == user_id
        ).first()

        if not pto:
            raise ValueError(f"PTO entry {pto_id} not found or you don't have permission to delete it")

        session.delete(pto)

    logger.info(f"Deleted PTO entry {pto_id}")
    return True


def get_pto_for_date(target_date):
    """
    Get all users with PTO on a specific date.

    Args:
        target_date: Date object

    Returns:
        Dict mapping channel IDs to list of user dicts
    """
    with get_db_session() as session:
        # Query PTOs that overlap with target_date
        pto_entries = session.query(PTOSchedule).filter(
            PTOSchedule.start_date <= target_date,
            PTOSchedule.end_date >= target_date
        ).all()

        # Group by announcement channels
        channel_users = defaultdict(list)

        for pto in pto_entries:
            user_info = {
                "user_id": pto.user_id,
                "user_name": pto.user_name,
                "note": pto.note
            }

            # Add user to each of their announcement channels
            for channel_id in pto.announcement_channels:
                channel_users[channel_id].append(user_info)

        return dict(channel_users)
