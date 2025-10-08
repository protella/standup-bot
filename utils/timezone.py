"""
Timezone utilities for handling time conversions.
"""
from datetime import datetime, time
from typing import List, Tuple, Dict, Any
import pytz


def get_all_timezones() -> List[str]:
    """
    Get list of all common timezones.
    Returns a filtered list of practical timezones.
    """
    # Use canonical timezone names (America/* format, not US/*)
    common_timezones = [
        "America/New_York",      # US Eastern
        "America/Chicago",       # US Central
        "America/Denver",        # US Mountain
        "America/Phoenix",       # US Arizona (no DST)
        "America/Los_Angeles",   # US Pacific
        "America/Anchorage",     # US Alaska
        "America/Adak",          # US Hawaii-Aleutian
        "Pacific/Honolulu",      # US Hawaii
        "Europe/London",         # UK
        "Europe/Paris",          # France
        "Europe/Berlin",         # Germany
        "Europe/Kyiv",           # Ukraine
        "Asia/Tokyo",            # Japan
        "Asia/Shanghai",         # China
        "Asia/Dubai",            # UAE
        "Australia/Sydney",      # Australia
        "Pacific/Auckland",      # New Zealand
        "UTC"
    ]
    return sorted(common_timezones)


def get_timezone_options() -> List[Dict[str, Any]]:
    """
    Get timezone options formatted for Slack select menus.

    Returns:
        List of option dicts for Slack Block Kit
    """
    options = []
    for tz in get_all_timezones():
        options.append({
            "text": {
                "type": "plain_text",
                "text": tz
            },
            "value": tz
        })
    return options


def convert_time_to_utc(local_time_str: str, timezone_str: str) -> str:
    """
    Convert a local time to UTC.

    Args:
        local_time_str: Time string in HH:MM format (24-hour)
        timezone_str: Timezone name (e.g., "America/New_York")

    Returns:
        UTC time string in HH:MM format

    Example:
        convert_time_to_utc("09:00", "America/New_York") -> "14:00" (during EST)
    """
    tz = pytz.timezone(timezone_str)

    # Parse the time
    hour, minute = map(int, local_time_str.split(":"))

    # Create a datetime object for today at the specified time
    now = datetime.now(tz)
    local_dt = tz.localize(datetime(now.year, now.month, now.day, hour, minute))

    # Convert to UTC
    utc_dt = local_dt.astimezone(pytz.UTC)

    # Return as HH:MM string
    return utc_dt.strftime("%H:%M")


def convert_time_from_utc(utc_time_str: str, timezone_str: str) -> str:
    """
    Convert a UTC time to local time.

    Args:
        utc_time_str: UTC time string in HH:MM format (24-hour)
        timezone_str: Timezone name (e.g., "America/New_York")

    Returns:
        Local time string in HH:MM format

    Example:
        convert_time_from_utc("14:00", "America/New_York") -> "09:00" (during EST)
    """
    tz = pytz.timezone(timezone_str)

    # Parse the time
    hour, minute = map(int, utc_time_str.split(":"))

    # Create a UTC datetime object
    now_utc = datetime.now(pytz.UTC)
    utc_dt = pytz.UTC.localize(datetime(now_utc.year, now_utc.month, now_utc.day, hour, minute))

    # Convert to target timezone
    local_dt = utc_dt.astimezone(tz)

    # Return as HH:MM string
    return local_dt.strftime("%H:%M")


def get_current_weekday() -> int:
    """
    Get current day of week as integer.

    Returns:
        Integer 0-6, where 0=Monday, 6=Sunday
    """
    return datetime.now().weekday()


def parse_time_input(time_str: str) -> Tuple[int, int]:
    """
    Parse time string into hour and minute.

    Args:
        time_str: Time string in HH:MM format

    Returns:
        Tuple of (hour, minute)

    Raises:
        ValueError: If time format is invalid
    """
    try:
        hour, minute = map(int, time_str.split(":"))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError("Invalid time range")
        return hour, minute
    except (ValueError, AttributeError):
        raise ValueError(f"Invalid time format: {time_str}. Expected HH:MM (24-hour format)")


def validate_timezone(timezone_str: str) -> bool:
    """
    Validate if a timezone string is valid.

    Args:
        timezone_str: Timezone name to validate

    Returns:
        True if valid, False otherwise
    """
    try:
        pytz.timezone(timezone_str)
        return True
    except pytz.exceptions.UnknownTimeZoneError:
        return False
