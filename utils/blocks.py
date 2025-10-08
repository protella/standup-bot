"""
Slack Block Kit utilities for building UI components.
"""
from typing import List, Dict, Any


def build_text_block(text: str, markdown: bool = True) -> Dict[str, Any]:
    """Build a simple text block."""
    return {
        "type": "section",
        "text": {
            "type": "mrkdwn" if markdown else "plain_text",
            "text": text
        }
    }


def build_divider() -> Dict[str, Any]:
    """Build a divider block."""
    return {"type": "divider"}


def build_button(text: str, action_id: str, value: str = "", style: str = None) -> Dict[str, Any]:
    """Build a button element."""
    button = {
        "type": "button",
        "text": {
            "type": "plain_text",
            "text": text
        },
        "action_id": action_id
    }
    if value:
        button["value"] = value
    if style:  # "primary" or "danger"
        button["style"] = style
    return button


def build_actions_block(elements: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Build an actions block with multiple elements (buttons, selects, etc.)."""
    return {
        "type": "actions",
        "elements": elements
    }


def build_standup_prompt_blocks(mention_here: bool = False, post_date: str = None) -> List[Dict[str, Any]]:
    """
    Build blocks for the daily standup prompt message.

    Args:
        mention_here: Whether to include @here mention
        post_date: ISO format date string (YYYY-MM-DD) for the standup day

    Returns:
        List of Block Kit blocks
    """
    from datetime import datetime

    # Default to today if not provided
    if not post_date:
        post_date = datetime.utcnow().date().isoformat()

    blocks = []

    # Header text with optional @here mention
    header_text = "<!here> 🌅 *Daily Standup Time!*" if mention_here else "🌅 *Daily Standup Time!*"
    blocks.append(build_text_block(header_text))

    # Instructions
    blocks.append(build_text_block("Click the button below to submit your standup update."))

    # Submit button with post_date in value
    blocks.append(
        build_actions_block([
            build_button("Submit Update", "submit_standup", value=post_date, style="primary")
        ])
    )

    return blocks


def build_standup_response_blocks(user_id: str, answers: Dict[str, str], is_edit: bool = False) -> List[Dict[str, Any]]:
    """
    Build blocks for displaying a user's standup response.

    Args:
        user_id: Slack user ID
        answers: Dict mapping questions to answers
        is_edit: Whether this is an edit of an existing response

    Returns:
        List of Block Kit blocks
    """
    blocks = []

    # Header with edit indicator
    edit_indicator = " _(edited)_" if is_edit else ""
    blocks.append(build_text_block(f"📊 *Standup Update* - <@{user_id}>{edit_indicator}"))
    blocks.append(build_divider())

    # Questions and answers
    for question, answer in answers.items():
        blocks.append(build_text_block(f"*{question}*\n{answer}"))

    return blocks


def build_pto_announcement_blocks(users_out: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """
    Build blocks for daily PTO announcement.

    Args:
        users_out: List of dicts with 'user_id', 'user_name', and 'note'

    Returns:
        List of Block Kit blocks
    """
    blocks = []

    # Header
    blocks.append(build_text_block("🏖️ *Out of Office Today*"))
    blocks.append(build_divider())

    # User list
    user_lines = []
    for user in users_out:
        user_id = user["user_id"]
        note = user.get("note")
        if note:
            user_lines.append(f"• <@{user_id}> - {note}")
        else:
            user_lines.append(f"• <@{user_id}>")

    blocks.append(build_text_block("\n".join(user_lines)))

    # Footer
    blocks.append(build_divider())
    blocks.append(build_text_block("_Have a great day, team!_"))

    return blocks


def build_error_blocks(error_message: str) -> List[Dict[str, Any]]:
    """Build error message blocks."""
    return [
        build_text_block(f"❌ *Error*\n{error_message}")
    ]


def build_success_blocks(message: str) -> List[Dict[str, Any]]:
    """Build success message blocks."""
    return [
        build_text_block(f"✓ {message}")
    ]
