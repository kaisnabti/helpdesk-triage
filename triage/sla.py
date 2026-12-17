"""Working-hours maths for response deadlines.

The desk works Monday to Friday, 09:00 to 17:30. A P3 ticket logged at
17:00 on Friday with a 4 hour target is due at 12:30 on Monday.
"""
from datetime import datetime, time, timedelta

OPEN = time(9, 0)
CLOSE = time(17, 30)

# first response target, in working minutes
TARGET_MIN = {"P1": 15, "P2": 60, "P3": 240, "P4": 510}


def _next_open(dt):
    """Move dt forward to the next moment the desk is open."""
    while True:
        if dt.weekday() >= 5:                       # weekend
            dt = datetime.combine(dt.date() + timedelta(days=1), OPEN)
        elif dt.time() < OPEN:
            dt = datetime.combine(dt.date(), OPEN)
        elif dt.time() >= CLOSE:
            dt = datetime.combine(dt.date() + timedelta(days=1), OPEN)
        else:
            return dt


def add_working_minutes(start, minutes):
    dt = _next_open(start)
    left = minutes
    while left > 0:
        closing = datetime.combine(dt.date(), CLOSE)
        room = int((closing - dt).total_seconds() // 60)
        if left <= room:
            return dt + timedelta(minutes=left)
        left -= room
        dt = _next_open(closing)
    return dt


def due_time(priority, created):
    # P1 is treated as round the clock: someone gets called
    if priority == "P1":
        return created + timedelta(minutes=TARGET_MIN["P1"])
    return add_working_minutes(created, TARGET_MIN[priority])
