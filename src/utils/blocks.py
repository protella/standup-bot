"""Slack Block Kit UI builders."""
from typing import List, Dict, Optional
from src.utils.formatters import format_days_list, format_date_range, format_channel_list
from src.utils.timezone import convert_utc_to_local
from src.config import SUPPORTED_TIMEZONES


def build_standup_prompt_message(
    schedule_id: int,
    mention_here: bool,
    date: str,
    channel_id: str,
    thread_ts: Optional[str] = None,
) -> Dict:
    """Build standup prompt message with submit button."""
    text = "🌅 Daily Standup Time!\n\nClick the button below to submit your standup update."

    if mention_here:
        text = "<!here> " + text

    blocks = [
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": text},
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "Submit Update"},
                    "style": "primary",
                    "action_id": "submit_standup_button",
                    "value": f"{schedule_id}|{date}|{channel_id}|{thread_ts or ''}",
                }
            ],
        },
    ]

    return {"text": text, "blocks": blocks}


def build_schedule_creation_modal(initial_values: Optional[Dict] = None) -> Dict:
    """Build modal for creating a new standup schedule."""
    initial_values = initial_values or {}

    # Default questions
    default_questions = initial_values.get(
        "questions",
        [
            "What did you work on yesterday?",
            "What are you working on today?",
            "Any blockers?",
        ],
    )

    # Build timezone options
    timezone_options = [
        {"text": {"type": "plain_text", "text": tz}, "value": tz}
        for tz in SUPPORTED_TIMEZONES
    ]

    initial_timezone = initial_values.get("timezone", "America/New_York")
    initial_timezone_option = next(
        (opt for opt in timezone_options if opt["value"] == initial_timezone),
        timezone_options[0],
    )

    # Build hour options (1-12)
    hour_options = [
        {"text": {"type": "plain_text", "text": str(h)}, "value": str(h)}
        for h in range(1, 13)
    ]
    initial_hour = initial_values.get("hour", "9")
    initial_hour_option = next(
        (opt for opt in hour_options if opt["value"] == initial_hour), hour_options[8]
    )

    # Build minute options (00-59)
    minute_options = [
        {"text": {"type": "plain_text", "text": f"{m:02d}"}, "value": f"{m:02d}"}
        for m in range(0, 60)
    ]
    initial_minute = initial_values.get("minute", "00")
    initial_minute_option = next(
        (opt for opt in minute_options if opt["value"] == initial_minute),
        minute_options[0],
    )

    # Build period options (AM/PM)
    period_options = [
        {"text": {"type": "plain_text", "text": "AM"}, "value": "AM"},
        {"text": {"type": "plain_text", "text": "PM"}, "value": "PM"},
    ]
    initial_period = initial_values.get("period", "AM")
    initial_period_option = next(
        (opt for opt in period_options if opt["value"] == initial_period),
        period_options[0],
    )

    # Build active days checkboxes
    initial_days = initial_values.get("active_days", [0, 1, 2, 3, 4])
    day_options = [
        {"text": {"type": "plain_text", "text": "Monday"}, "value": "0"},
        {"text": {"type": "plain_text", "text": "Tuesday"}, "value": "1"},
        {"text": {"type": "plain_text", "text": "Wednesday"}, "value": "2"},
        {"text": {"type": "plain_text", "text": "Thursday"}, "value": "3"},
        {"text": {"type": "plain_text", "text": "Friday"}, "value": "4"},
        {"text": {"type": "plain_text", "text": "Saturday"}, "value": "5"},
        {"text": {"type": "plain_text", "text": "Sunday"}, "value": "6"},
    ]
    initial_day_options = [
        opt for opt in day_options if int(opt["value"]) in initial_days
    ]

    # Build post location radio options
    location_options = [
        {
            "text": {"type": "plain_text", "text": "Channel"},
            "value": "channel",
            "description": {
                "type": "plain_text",
                "text": "Post prompt directly in channel",
            },
        },
        {
            "text": {"type": "plain_text", "text": "Thread"},
            "value": "thread",
            "description": {
                "type": "plain_text",
                "text": "Create a thread for responses",
            },
        },
    ]
    initial_post_location = initial_values.get("post_location", "channel")
    initial_location_option = next(
        (opt for opt in location_options if opt["value"] == initial_post_location),
        location_options[0]
    )

    modal = {
        "type": "modal",
        "callback_id": "create_schedule_modal",
        "title": {"type": "plain_text", "text": "Create Standup Schedule"},
        "submit": {"type": "plain_text", "text": "Create"},
        "close": {"type": "plain_text", "text": "Cancel"},
        "blocks": [
            {
                "type": "input",
                "block_id": "schedule_name",
                "label": {"type": "plain_text", "text": "Schedule Name"},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "name_input",
                    "placeholder": {
                        "type": "plain_text",
                        "text": "e.g., DevOps Daily, Sprint Standup",
                    },
                    "initial_value": initial_values.get("name", ""),
                },
            },
            {
                "type": "section",
                "block_id": "time_section",
                "text": {"type": "mrkdwn", "text": "*Time*"},
            },
            {
                "type": "actions",
                "block_id": "time_selection",
                "elements": [
                    {
                        "type": "static_select",
                        "action_id": "hour_select",
                        "placeholder": {"type": "plain_text", "text": "Hour"},
                        "initial_option": initial_hour_option,
                        "options": hour_options,
                    },
                    {
                        "type": "static_select",
                        "action_id": "minute_select",
                        "placeholder": {"type": "plain_text", "text": "Minute"},
                        "initial_option": initial_minute_option,
                        "options": minute_options,
                    },
                    {
                        "type": "static_select",
                        "action_id": "period_select",
                        "placeholder": {"type": "plain_text", "text": "AM/PM"},
                        "initial_option": initial_period_option,
                        "options": period_options,
                    },
                ],
            },
            {
                "type": "input",
                "block_id": "timezone",
                "label": {"type": "plain_text", "text": "Timezone"},
                "element": {
                    "type": "static_select",
                    "action_id": "timezone_select",
                    "initial_option": initial_timezone_option,
                    "options": timezone_options,
                },
            },
            {
                "type": "input",
                "block_id": "active_days",
                "label": {"type": "plain_text", "text": "Active Days"},
                "element": {
                    "type": "checkboxes",
                    "action_id": "days_checkboxes",
                    "initial_options": initial_day_options,
                    "options": day_options,
                },
            },
            {
                "type": "input",
                "block_id": "post_location",
                "label": {"type": "plain_text", "text": "Post Location"},
                "element": {
                    "type": "radio_buttons",
                    "action_id": "location_radio",
                    "initial_option": initial_location_option,
                    "options": location_options,
                },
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
                            "text": {
                                "type": "plain_text",
                                "text": "Mention @here in standup prompt",
                            },
                            "value": "mention_here",
                        }
                    ],
                },
            },
            {
                "type": "input",
                "block_id": "questions",
                "label": {
                    "type": "plain_text",
                    "text": "Standup Questions (one per line)",
                },
                "element": {
                    "type": "plain_text_input",
                    "action_id": "questions_input",
                    "multiline": True,
                    "initial_value": "\n".join(default_questions),
                    "placeholder": {
                        "type": "plain_text",
                        "text": "What did you work on yesterday?\nWhat are you working on today?\nAny blockers?",
                    },
                },
            },
        ],
    }

    return modal


def build_schedule_edit_modal(schedule: Dict) -> Dict:
    """Build modal for editing an existing standup schedule."""
    # Convert UTC time back to local time
    from src.utils.timezone import convert_utc_to_local, parse_time_12h

    local_time = convert_utc_to_local(schedule["schedule_time"], schedule["timezone"])
    hour, minute, period = parse_time_12h(local_time)

    initial_values = {
        "name": schedule["name"],
        "hour": str(hour),
        "minute": f"{minute:02d}",
        "period": period,
        "timezone": schedule["timezone"],
        "active_days": schedule["active_days"],
        "post_location": schedule["post_location"],
        "questions": schedule["questions"],
    }

    modal = build_schedule_creation_modal(initial_values)
    modal["callback_id"] = f"edit_schedule_modal|{schedule['id']}"
    modal["title"] = {"type": "plain_text", "text": "Edit Standup Schedule"}
    modal["submit"] = {"type": "plain_text", "text": "Save Changes"}

    # Add mention_here if it was checked
    if schedule.get("mention_here"):
        for block in modal["blocks"]:
            if block.get("block_id") == "mention_here":
                block["element"]["initial_options"] = [
                    {
                        "text": {
                            "type": "plain_text",
                            "text": "Mention @here in standup prompt",
                        },
                        "value": "mention_here",
                    }
                ]

    return modal


def build_schedule_management_modal(schedules: List[Dict], channel_id: str) -> Dict:
    """Build modal for managing standup schedules."""
    blocks = []

    if not schedules:
        # This shouldn't happen, but handle it
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "No schedules found. Click 'Create New Schedule' to get started.",
                },
            }
        )
    else:
        for schedule in schedules:
            # Status emoji
            status_emoji = "✅" if schedule["is_active"] else "⏸️"
            status_text = "Active" if schedule["is_active"] else "Paused"

            # Format schedule details
            local_time = convert_utc_to_local(
                schedule["schedule_time"], schedule["timezone"]
            )
            days_text = format_days_list(schedule["active_days"])
            location = schedule["post_location"].capitalize()

            # Build schedule info text
            info_text = f"{status_emoji} *{schedule['name']}*\n"
            info_text += (
                f"Time: {local_time} {schedule['timezone']}\nDays: {days_text}\n"
            )
            info_text += f"Location: {location}\nStatus: {status_text}"

            blocks.append(
                {
                    "type": "section",
                    "block_id": f"schedule_{schedule['id']}",
                    "text": {"type": "mrkdwn", "text": info_text},
                    "accessory": {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "Edit"},
                        "action_id": f"edit_schedule|{schedule['id']}",
                    },
                }
            )

            # Pause/Resume and Delete buttons
            pause_button_text = "Resume" if not schedule["is_active"] else "Pause"
            blocks.append(
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": pause_button_text},
                            "action_id": f"toggle_schedule|{schedule['id']}",
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "Delete"},
                            "style": "danger",
                            "action_id": f"delete_schedule|{schedule['id']}",
                        },
                    ],
                }
            )

            blocks.append({"type": "divider"})

    # Add "Create New Schedule" button
    blocks.append(
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "➕ Create New Schedule"},
                    "style": "primary",
                    "action_id": "create_new_schedule_button",
                }
            ],
        }
    )

    return {
        "type": "modal",
        "callback_id": f"schedule_management|{channel_id}",
        "title": {"type": "plain_text", "text": "Manage Schedules"},
        "close": {"type": "plain_text", "text": "Close"},
        "blocks": blocks,
    }


def build_standup_submission_modal(
    schedule_id: int,
    questions: List[str],
    existing_answers: Optional[Dict[str, str]] = None,
    response_id: Optional[int] = None,
) -> Dict:
    """Build modal for submitting standup update."""
    existing_answers = existing_answers or {}
    is_edit = response_id is not None

    title = "Update Standup" if is_edit else "Submit Standup"
    submit_text = "Update" if is_edit else "Submit"

    blocks = []

    for i, question in enumerate(questions):
        blocks.append(
            {
                "type": "input",
                "block_id": f"question_{i}",
                "label": {"type": "plain_text", "text": question},
                "element": {
                    "type": "plain_text_input",
                    "action_id": f"answer_{i}",
                    "multiline": True,
                    "initial_value": existing_answers.get(question, ""),
                },
            }
        )

    callback_id = f"standup_submission|{schedule_id}"
    if response_id:
        callback_id += f"|{response_id}"

    return {
        "type": "modal",
        "callback_id": callback_id,
        "title": {"type": "plain_text", "text": title},
        "submit": {"type": "plain_text", "text": submit_text},
        "close": {"type": "plain_text", "text": "Cancel"},
        "blocks": blocks,
    }


def build_pto_modal(existing_ptos: List[Dict]) -> Dict:
    """Build modal for managing PTO entries."""
    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "Add New PTO Entry"},
        },
        {
            "type": "input",
            "block_id": "start_date",
            "label": {"type": "plain_text", "text": "Start Date"},
            "element": {
                "type": "datepicker",
                "action_id": "start_date_picker",
                "placeholder": {"type": "plain_text", "text": "Select start date"},
            },
        },
        {
            "type": "input",
            "block_id": "end_date",
            "label": {"type": "plain_text", "text": "End Date"},
            "element": {
                "type": "datepicker",
                "action_id": "end_date_picker",
                "placeholder": {"type": "plain_text", "text": "Select end date"},
            },
        },
        {
            "type": "input",
            "block_id": "note",
            "label": {"type": "plain_text", "text": "Note (optional)"},
            "optional": True,
            "element": {
                "type": "plain_text_input",
                "action_id": "note_input",
                "placeholder": {
                    "type": "plain_text",
                    "text": "e.g., Vacation, Sick leave, Conference",
                },
                "max_length": 100,
            },
        },
        {
            "type": "input",
            "block_id": "channels",
            "label": {"type": "plain_text", "text": "Announcement Channels"},
            "element": {
                "type": "multi_conversations_select",
                "action_id": "channels_select",
                "placeholder": {
                    "type": "plain_text",
                    "text": "Select channels for announcements",
                },
                "filter": {
                    "include": ["public", "private"],
                    "exclude_external_shared_channels": True,
                    "exclude_bot_users": True,
                },
            },
        },
        {"type": "divider"},
    ]

    # Add existing PTO entries
    if existing_ptos:
        blocks.append(
            {
                "type": "header",
                "text": {"type": "plain_text", "text": "Your Upcoming PTO"},
            }
        )

        for pto in existing_ptos:
            date_range = format_date_range(
                str(pto["start_date"]), str(pto["end_date"])
            )
            channels = format_channel_list(pto["announcement_channels"])
            note_text = f"\nNote: {pto['note']}" if pto.get("note") else ""

            info_text = f"📅 {date_range}{note_text}\nChannels: {channels}"

            blocks.append(
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": info_text},
                }
            )
            blocks.append(
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "Edit"},
                            "action_id": f"edit_pto|{pto['id']}",
                        },
                        {
                            "type": "button",
                            "text": {"type": "plain_text", "text": "Delete"},
                            "style": "danger",
                            "action_id": f"delete_pto|{pto['id']}",
                        },
                    ],
                }
            )
            blocks.append({"type": "divider"})
    else:
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "_No upcoming PTO scheduled._\nUse the form above to add your out-of-office dates.",
                },
            }
        )

    return {
        "type": "modal",
        "callback_id": "pto_modal",
        "title": {"type": "plain_text", "text": "Manage PTO"},
        "submit": {"type": "plain_text", "text": "Add PTO"},
        "close": {"type": "plain_text", "text": "Close"},
        "blocks": blocks,
    }


def build_pto_edit_modal(pto_data: Dict) -> Dict:
    """Build modal for editing an existing PTO entry."""
    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "Edit PTO Entry"},
        },
        {
            "type": "input",
            "block_id": "start_date",
            "label": {"type": "plain_text", "text": "Start Date"},
            "element": {
                "type": "datepicker",
                "action_id": "start_date_picker",
                "initial_date": str(pto_data["start_date"]),
                "placeholder": {"type": "plain_text", "text": "Select start date"},
            },
        },
        {
            "type": "input",
            "block_id": "end_date",
            "label": {"type": "plain_text", "text": "End Date"},
            "element": {
                "type": "datepicker",
                "action_id": "end_date_picker",
                "initial_date": str(pto_data["end_date"]),
                "placeholder": {"type": "plain_text", "text": "Select end date"},
            },
        },
        {
            "type": "input",
            "block_id": "note",
            "label": {"type": "plain_text", "text": "Note (optional)"},
            "optional": True,
            "element": {
                "type": "plain_text_input",
                "action_id": "note_input",
                "initial_value": pto_data.get("note", ""),
                "placeholder": {
                    "type": "plain_text",
                    "text": "e.g., Vacation, Sick leave, Conference",
                },
                "max_length": 100,
            },
        },
        {
            "type": "input",
            "block_id": "channels",
            "label": {"type": "plain_text", "text": "Announcement Channels"},
            "element": {
                "type": "multi_conversations_select",
                "action_id": "channels_select",
                "initial_conversations": pto_data["announcement_channels"],
                "placeholder": {
                    "type": "plain_text",
                    "text": "Select channels for announcements",
                },
                "filter": {
                    "include": ["public", "private"],
                    "exclude_external_shared_channels": True,
                    "exclude_bot_users": True,
                },
            },
        },
    ]

    return {
        "type": "modal",
        "callback_id": f"edit_pto_modal|{pto_data['id']}",
        "title": {"type": "plain_text", "text": "Edit PTO"},
        "submit": {"type": "plain_text", "text": "Update"},
        "close": {"type": "plain_text", "text": "Cancel"},
        "blocks": blocks,
    }
