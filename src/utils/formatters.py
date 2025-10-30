"""Message and text formatters."""
from typing import Dict, List


def format_standup_response(
    user_id: str, questions: List[str], answers: Dict[str, str], is_edited: bool = False
) -> str:
    """
    Format standup response for posting to Slack.

    Args:
        user_id: Slack user ID
        questions: List of questions
        answers: Dict mapping questions to answers
        is_edited: Whether this is an edited response

    Returns:
        Formatted message string
    """
    edited_tag = " _(edited)_" if is_edited else ""
    message = f"📊 *Standup Update* - <@{user_id}>{edited_tag}\n\n---\n\n"

    for question in questions:
        answer = answers.get(question, "")
        message += f"*{question}*\n{answer}\n\n"

    return message.strip()


def format_pto_announcement(users_out: List[Dict[str, str]]) -> str:
    """
    Format PTO announcement for posting to Slack.

    Args:
        users_out: List of dicts with keys 'user_id', 'user_name', 'note'

    Returns:
        Formatted message string
    """
    message = "🏖️ *Out of Office Today*\n\n---\n\n"

    # Sort by user name
    sorted_users = sorted(users_out, key=lambda x: x["user_name"].lower())

    for user in sorted_users:
        note = f" - {user['note']}" if user.get("note") else ""
        message += f"• {user['user_name']}{note}\n"

    message += "\n---\n\n_Have a great day, team!_"

    return message


def format_date_range(start_date: str, end_date: str) -> str:
    """
    Format date range for display.

    Args:
        start_date: Start date in format "YYYY-MM-DD"
        end_date: End date in format "YYYY-MM-DD"

    Returns:
        Formatted date range like "Oct 15, 2025" or "Oct 15 - 17, 2025"
    """
    from datetime import datetime

    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")

    if start == end:
        return start.strftime("%b %d, %Y")
    elif start.month == end.month and start.year == end.year:
        return f"{start.strftime('%b %d')} - {end.strftime('%d, %Y')}"
    else:
        return f"{start.strftime('%b %d, %Y')} - {end.strftime('%b %d, %Y')}"


def format_days_list(active_days: List[int]) -> str:
    """
    Format list of active days for display.

    Args:
        active_days: List of integers (0=Monday, 6=Sunday)

    Returns:
        Formatted string like "Mon, Tue, Wed, Thu, Fri"
    """
    day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return ", ".join([day_names[day] for day in sorted(active_days)])


def format_channel_list(channel_ids: List[str]) -> str:
    """
    Format list of channel IDs for display.

    Args:
        channel_ids: List of channel IDs

    Returns:
        Formatted string like "#general, #engineering"
    """
    return ", ".join([f"<#{channel_id}>" for channel_id in channel_ids])
