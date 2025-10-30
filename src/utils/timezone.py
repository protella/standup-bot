"""Timezone utilities."""
from datetime import datetime
import pytz


def parse_time_12h(time_str: str) -> tuple[int, int, str]:
    """
    Parse 12-hour time format.

    Args:
        time_str: Time string like "10:30 AM"

    Returns:
        Tuple of (hour, minute, period)
    """
    parts = time_str.strip().split()
    time_part = parts[0]
    period = parts[1] if len(parts) > 1 else "AM"

    hour_str, minute_str = time_part.split(":")
    hour = int(hour_str)
    minute = int(minute_str)

    return hour, minute, period


def convert_to_24h(hour: int, period: str) -> int:
    """
    Convert 12-hour format to 24-hour format.

    Args:
        hour: Hour in 12-hour format (1-12)
        period: "AM" or "PM"

    Returns:
        Hour in 24-hour format (0-23)
    """
    if period.upper() == "AM":
        if hour == 12:
            return 0
        return hour
    else:  # PM
        if hour == 12:
            return 12
        return hour + 12


def convert_local_to_utc(local_time: str, timezone_name: str) -> str:
    """
    Convert local time to UTC for storage.

    Args:
        local_time: Time in format "10:00 AM"
        timezone_name: Timezone like "America/Chicago"

    Returns:
        UTC time in format "HH:MM"
    """
    tz = pytz.timezone(timezone_name)

    # Parse local time
    hour, minute, period = parse_time_12h(local_time)
    hour_24 = convert_to_24h(hour, period)

    # Create naive datetime for today in local timezone
    now = datetime.now(tz)
    local_dt = now.replace(hour=hour_24, minute=minute, second=0, microsecond=0)

    # Convert to UTC
    utc_dt = local_dt.astimezone(pytz.UTC)

    return utc_dt.strftime("%H:%M")


def convert_utc_to_local(utc_time: str, timezone_name: str) -> str:
    """
    Convert UTC time to local time for display.

    Args:
        utc_time: Time in format "HH:MM" (UTC)
        timezone_name: Timezone like "America/Chicago"

    Returns:
        Local time in format "HH:MM AM/PM"
    """
    tz = pytz.timezone(timezone_name)

    # Parse UTC time
    hour, minute = map(int, utc_time.split(":"))

    # Create UTC datetime
    now_utc = datetime.now(pytz.UTC)
    utc_dt = now_utc.replace(hour=hour, minute=minute, second=0, microsecond=0)

    # Convert to local timezone
    local_dt = utc_dt.astimezone(tz)

    # Format as 12-hour time
    hour_12 = local_dt.hour % 12
    if hour_12 == 0:
        hour_12 = 12
    period = "AM" if local_dt.hour < 12 else "PM"

    return f"{hour_12}:{local_dt.minute:02d} {period}"


def get_current_weekday(timezone_name: str) -> int:
    """
    Get current weekday in a specific timezone.

    Args:
        timezone_name: Timezone like "America/Chicago"

    Returns:
        Weekday as integer (0=Monday, 6=Sunday)
    """
    tz = pytz.timezone(timezone_name)
    local_now = datetime.now(tz)
    return local_now.weekday()


def get_current_date(timezone_name: str) -> str:
    """
    Get current date in a specific timezone.

    Args:
        timezone_name: Timezone like "America/Chicago"

    Returns:
        Date string in format "YYYY-MM-DD"
    """
    tz = pytz.timezone(timezone_name)
    local_now = datetime.now(tz)
    return local_now.strftime("%Y-%m-%d")
