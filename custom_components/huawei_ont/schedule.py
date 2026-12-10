"""Weekly local-time restart rules."""
from collections.abc import Mapping
import re

from .const import DAYS

CLOCK = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])(?::00)?")


def normalize_periods(raw):
    """Validate the whole schedule before saving any part of it."""
    if not isinstance(raw, list):
        raise ValueError("invalid_schedule")
    periods = []
    for item in raw:
        if not isinstance(item, Mapping):
            raise ValueError("invalid_schedule")
        clock = item.get("time")
        if not isinstance(clock, str) or not CLOCK.fullmatch(clock):
            raise ValueError("invalid_time")
        days = item.get("days")
        if (
            not isinstance(days, list)
            or not days
            or any(day not in DAYS for day in days)
        ):
            raise ValueError("select_days")
        periods.append(
            {"days": [day for day in DAYS if day in days], "time": clock[:5]}
        )
    return periods


def periods_for(options):
    if "periods" in options:
        return options["periods"]
    # v1.1 stored one shared time. Preserve the selection even when switched off.
    days = options.get("days", ["sun"])
    return (
        normalize_periods(
            [{"days": days, "time": options.get("restart_time", "04:00")[:5]}]
        )
        if days
        else []
    )


def restart_due(options, data, local):
    if not options.get("restart_enabled"):
        return False
    today, minute = local.date().isoformat(), local.strftime("%H:%M")
    runs = data.get("restart_runs")
    if runs and runs["date"] == today and minute in runs["times"]:
        return False
    if (
        not runs
        and data.get("last_restart_date") == today
        and minute == options.get("restart_time", "04:00")[:5]
    ):
        return False
    return any(
        DAYS[local.weekday()] in p["days"] and p["time"] == minute
        for p in periods_for(options)
    )


def record_restart(data, local):
    today = local.date().isoformat()
    previous = data.get("restart_runs", {})
    times = previous["times"] if previous.get("date") == today else []
    return {
        **data,
        "restart_runs": {"date": today, "times": [*times, local.strftime("%H:%M")]},
    }
