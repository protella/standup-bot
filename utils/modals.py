"""
Modal builders for Slack Block Kit modals.
"""
from typing import List, Dict, Any, Optional
from utils.timezone import get_all_timezones


def build_standup_schedule_modal(
    schedule_data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Build modal for creating or editing a standup schedule.

    Args:
        schedule_data: Optional existing schedule data for editing

    Returns:
        Modal view dict
    """
    is_edit = schedule_data is not None
    title = "Edit Standup Schedule" if is_edit else "Create Standup Schedule"

    # Default values
    default_time = schedule_data.get("schedule_time", "09:00") if schedule_data else "09:00"
    default_timezone = schedule_data.get("timezone", "America/New_York") if schedule_data else "America/New_York"
    default_days = schedule_data.get("active_days", [0, 1, 2, 3, 4]) if schedule_data else [0, 1, 2, 3, 4]
    default_location = schedule_data.get("post_location", "channel") if schedule_data else "channel"
    default_mention = schedule_data.get("mention_here", False) if schedule_data else False
    default_questions = schedule_data.get("questions", [
        "What did you work on yesterday?",
        "What are you working on today?",
        "Any blockers?"
    ]) if schedule_data else [
        "What did you work on yesterday?",
        "What are you working on today?",
        "Any blockers?"
    ]

    # Build timezone options
    timezone_options = []
    for tz in get_all_timezones():
        option = {
            "text": {"type": "plain_text", "text": tz},
            "value": tz
        }
        timezone_options.append(option)

    # Build day checkboxes
    days_of_week = [
        ("Monday", "0"),
        ("Tuesday", "1"),
        ("Wednesday", "2"),
        ("Thursday", "3"),
        ("Friday", "4"),
        ("Saturday", "5"),
        ("Sunday", "6")
    ]

    day_options = []
    initial_days = []
    for day_name, day_value in days_of_week:
        option = {
            "text": {"type": "plain_text", "text": day_name},
            "value": day_value
        }
        day_options.append(option)
        if int(day_value) in default_days:
            initial_days.append(option)

    modal = {
        "type": "modal",
        "callback_id": "standup_schedule_submission",
        "title": {"type": "plain_text", "text": title},
        "submit": {"type": "plain_text", "text": "Save"},
        "close": {"type": "plain_text", "text": "Cancel"},
        "blocks": [
            {
                "type": "input",
                "block_id": "schedule_time",
                "label": {"type": "plain_text", "text": "Standup Time"},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "time_input",
                    "placeholder": {"type": "plain_text", "text": "HH:MM (24-hour format)"},
                    "initial_value": default_time
                }
            },
            {
                "type": "input",
                "block_id": "timezone",
                "label": {"type": "plain_text", "text": "Timezone"},
                "element": {
                    "type": "static_select",
                    "action_id": "timezone_select",
                    "options": timezone_options,
                    "initial_option": {
                        "text": {"type": "plain_text", "text": default_timezone},
                        "value": default_timezone
                    }
                }
            },
            {
                "type": "input",
                "block_id": "active_days",
                "label": {"type": "plain_text", "text": "Active Days"},
                "element": {
                    "type": "checkboxes",
                    "action_id": "days_checkboxes",
                    "options": day_options,
                    "initial_options": initial_days
                }
            },
            {
                "type": "input",
                "block_id": "post_location",
                "label": {"type": "plain_text", "text": "Post Location"},
                "element": {
                    "type": "radio_buttons",
                    "action_id": "location_radio",
                    "options": [
                        {
                            "text": {"type": "plain_text", "text": "Channel (visible to all)"},
                            "value": "channel"
                        },
                        {
                            "text": {"type": "plain_text", "text": "Thread (grouped together)"},
                            "value": "thread"
                        }
                    ],
                    "initial_option": {
                        "text": {"type": "plain_text", "text": "Channel (visible to all)" if default_location == "channel" else "Thread (grouped together)"},
                        "value": default_location
                    }
                }
            },
            {
                "type": "input",
                "block_id": "mention_here",
                "label": {"type": "plain_text", "text": "Mention @here"},
                "optional": True,
                "element": {
                    "type": "checkboxes",
                    "action_id": "mention_checkbox",
                    "options": [
                        {
                            "text": {"type": "plain_text", "text": "Mention @here when posting standup prompt"},
                            "value": "yes"
                        }
                    ]
                }
            },
            {
                "type": "input",
                "block_id": "questions",
                "label": {"type": "plain_text", "text": "Standup Questions"},
                "hint": {"type": "plain_text", "text": "One question per line"},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "questions_input",
                    "multiline": True,
                    "initial_value": "\n".join(default_questions),
                    "placeholder": {"type": "plain_text", "text": "What did you work on yesterday?\nWhat are you working on today?\nAny blockers?"}
                }
            }
        ]
    }

    # Add initial_options for mention_here checkbox if default is True
    if default_mention:
        modal["blocks"][4]["element"]["initial_options"] = [
            {
                "text": {"type": "plain_text", "text": "Mention @here when posting standup prompt"},
                "value": "yes"
            }
        ]

    # Add schedule_id to private_metadata if editing
    if is_edit and "id" in schedule_data:
        modal["private_metadata"] = str(schedule_data["id"])

    return modal


def build_standup_submission_modal(
    schedule_id: int,
    questions: List[str],
    channel_id: str,
    message_ts: Optional[str] = None
) -> Dict[str, Any]:
    """
    Build modal for submitting standup updates.

    Args:
        schedule_id: ID of the standup schedule
        questions: List of question strings
        channel_id: Channel ID where standup was posted
        message_ts: Optional message timestamp for threading

    Returns:
        Modal view dict
    """
    blocks = []

    # Add input block for each question
    for idx, question in enumerate(questions):
        blocks.append({
            "type": "input",
            "block_id": f"question_{idx}",
            "label": {"type": "plain_text", "text": question},
            "element": {
                "type": "plain_text_input",
                "action_id": f"answer_{idx}",
                "multiline": True,
                "placeholder": {"type": "plain_text", "text": "Your answer..."}
            }
        })

    # Store metadata as JSON
    import json
    metadata = {
        "schedule_id": schedule_id,
        "channel_id": channel_id,
        "message_ts": message_ts,
        "questions": questions
    }

    modal = {
        "type": "modal",
        "callback_id": "standup_submission",
        "title": {"type": "plain_text", "text": "Submit Standup Update"},
        "submit": {"type": "plain_text", "text": "Submit"},
        "close": {"type": "plain_text", "text": "Cancel"},
        "private_metadata": json.dumps(metadata),
        "blocks": blocks
    }

    return modal


def build_pto_modal(
    existing_entries: List[Dict[str, Any]] = None,
    default_channel_id: str = None
) -> Dict[str, Any]:
    """
    Build modal for managing PTO entries.

    Args:
        existing_entries: List of existing PTO entries for this user
        default_channel_id: Default channel to select

    Returns:
        Modal view dict
    """
    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "Add PTO / Out of Office"}
        },
        {
            "type": "input",
            "block_id": "start_date",
            "label": {"type": "plain_text", "text": "Start Date"},
            "element": {
                "type": "datepicker",
                "action_id": "start_date_picker"
            }
        },
        {
            "type": "input",
            "block_id": "end_date",
            "label": {"type": "plain_text", "text": "End Date"},
            "element": {
                "type": "datepicker",
                "action_id": "end_date_picker"
            }
        },
        {
            "type": "input",
            "block_id": "note",
            "label": {"type": "plain_text", "text": "Note (optional)"},
            "optional": True,
            "element": {
                "type": "plain_text_input",
                "action_id": "note_input",
                "placeholder": {"type": "plain_text", "text": "e.g., Vacation, Sick leave, Personal day"}
            }
        },
        {
            "type": "input",
            "block_id": "channels",
            "label": {"type": "plain_text", "text": "Announcement Channels"},
            "hint": {"type": "plain_text", "text": "Select channels to post daily OOO announcements"},
            "element": {
                "type": "multi_channels_select",
                "action_id": "channels_select",
                "initial_channels": [default_channel_id] if default_channel_id else []
            }
        }
    ]

    # Add existing PTO entries section if any
    if existing_entries:
        blocks.append({"type": "divider"})
        blocks.append({
            "type": "header",
            "text": {"type": "plain_text", "text": "Your Scheduled PTO"}
        })

        for entry in existing_entries:
            from datetime import datetime
            start_str = entry["start_date"].strftime("%b %d, %Y")
            end_str = entry["end_date"].strftime("%b %d, %Y")
            date_range = f"{start_str} - {end_str}" if entry["start_date"] != entry["end_date"] else start_str

            note_text = f" - {entry['note']}" if entry.get("note") else ""
            channel_names = ", ".join([f"<#{ch}>" for ch in entry["announcement_channels"]])

            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*{date_range}*{note_text}\nChannels: {channel_names}"
                },
                "accessory": {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Delete"},
                    "action_id": f"delete_pto_{entry['id']}",
                    "style": "danger",
                    "value": str(entry["id"])
                }
            })

    modal = {
        "type": "modal",
        "callback_id": "pto_submission",
        "title": {"type": "plain_text", "text": "Manage PTO"},
        "submit": {"type": "plain_text", "text": "Add PTO"},
        "close": {"type": "plain_text", "text": "Close"},
        "blocks": blocks
    }

    return modal
