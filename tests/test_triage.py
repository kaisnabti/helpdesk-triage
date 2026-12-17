from datetime import datetime

import pytest

from triage import triage
from triage.engine import find_duplicate
from triage.evaluate import cross_validate
from triage.classifier import load_rows
from triage.sla import add_working_minutes, due_time

MONDAY_10 = datetime(2026, 12, 14, 10, 0)
FRIDAY_17 = datetime(2026, 12, 18, 17, 0)


@pytest.mark.parametrize("text,category", [
    ("I forgot my password and I'm locked out", "access"),
    ("The printer on floor 2 is jammed again", "printer"),
    ("VPN will not connect from home", "network"),
    ("I clicked a link in an email and typed my password", "security"),
    ("Outlook keeps asking for my password", "email"),
    ("My laptop screen is cracked", "hardware"),
    ("Please install Zoom on my laptop", "software"),
])
def test_categories(text, category):
    assert triage(text, created=MONDAY_10).category == category


def test_security_is_always_p1_and_escalated():
    r = triage("I think I opened a phishing attachment", created=MONDAY_10)
    assert r.priority == "P1" and r.escalate


def test_outage_for_everyone_is_p1():
    r = triage("The whole office has lost internet, nobody can work", created=MONDAY_10)
    assert r.priority == "P1"


def test_simple_request_is_p4():
    assert triage("Please install Zoom on my laptop", created=MONDAY_10).priority == "P4"


def test_urgent_and_vip_raise_priority():
    normal = triage("I cannot connect to the VPN", created=MONDAY_10)
    urgent = triage("I cannot connect to the VPN, urgent, client call in an hour", created=MONDAY_10)
    vip = triage("I cannot connect to the VPN", vip=True, created=MONDAY_10)
    assert normal.priority == "P3"
    assert urgent.priority == "P2" and vip.priority == "P2"


def test_deadline_skips_the_weekend():
    # 4 working hours from Friday 17:00: 30 minutes on Friday, the rest on Monday
    assert due_time("P3", FRIDAY_17) == datetime(2026, 12, 21, 12, 30)


def test_ticket_logged_at_night_starts_next_morning():
    night = datetime(2026, 12, 15, 22, 0)
    assert add_working_minutes(night, 60) == datetime(2026, 12, 16, 10, 0)


def test_p1_clock_runs_out_of_hours():
    saturday = datetime(2026, 12, 19, 3, 0)
    assert due_time("P1", saturday) == datetime(2026, 12, 19, 3, 15)


def test_duplicate_is_found():
    open_tickets = [(4, "The printer on the first floor is jammed"), (9, "VPN will not connect")]
    assert find_duplicate("first floor printer is jammed again", open_tickets) == 4
    assert find_duplicate("my keyboard is broken", open_tickets) is None


def test_reply_uses_first_name():
    assert triage("printer jammed", requester="Sam Taylor", created=MONDAY_10).reply.startswith("Hi Sam,")


def test_accuracy_stays_above_80_percent():
    _, full, _ = cross_validate(load_rows())
    assert full > 0.80
