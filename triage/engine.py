"""Takes the raw text of a support request and decides what to do with it."""
import math
import re
from dataclasses import dataclass, field, asdict
from datetime import datetime

from .classifier import get_model, tokens
from .sla import due_time

# Words that point strongly at one category. Each hit adds weight to the
# model's score, so a clear word can overrule a weak statistical guess,
# and two clues for different categories are weighed against each other.
KEYWORDS = {
    "security": r"phish|clicked (a|the|on) |(typed|entered|gave) (in )?my password|suspicious|fake|ransom|virus|malware|infected|hacked|stolen|taken from|lost my (work )?(laptop|phone)|gift cards?|bank (details|account)|wrong (person|recipient)|did not (make|request|create)|by mistake|stranger|pretending",
    "printer": r"\bprint(er|ing|s|ed)?\b|toner|scann?(er|s|ing)?\b|copier|plotter",
    "access": r"password|locked out|unlock|account (is )?(locked|disabled)|\bmfa\b|two.factor|authenticator|log ?in|sign in|permission|access to|admin rights|username",
    "network": r"\bvpn\b|wi-?fi|wireless|internet|ethernet|network|connection|router|\bdns\b",
    "email": r"outlook|mailbox|inbox|e-?mails?\b|calendar|distribution list|out of office|junk folder",
    "software": r"install|licen[cs]e|crash|update|upgrade|\bapp(lication)?\b|excel|word|teams|windows|macro|error (code|message)",
    "hardware": r"screen|monitor|battery|keyboard|mouse|charger|dock|webcam|headset|speaker|usb|power button|touchpad|fan|boot|turn on",
}
KEYWORD_WEIGHT = 2.5
# a security clue counts double: missing one costs more than a false alarm
EXTRA = {"security": 2.0}

MANY = r"everyone|whole (office|team|company)|all (staff|users)|nobody can|no one can|entire"
URGENT = r"urgent|asap|immediately|right now|deadline|client (meeting|call)|cannot work|can't work|unable to work"
BLOCKED = r"cannot|can't|unable|will not|won't|not working|stopped|dead|locked|lost|down"
REQUEST = r"please (install|add|create|set up|give)|need (a|an|the|access)|new starter|licen[cs]e|replacement"

FIRST_STEPS = {
    "access": ["Confirm who the user is before changing anything",
               "Check whether the account is locked or the password expired",
               "Reset or unlock, then ask the user to sign in while you wait",
               "If MFA is the problem, re-register the device"],
    "hardware": ["Ask for the asset tag and exactly what happens",
                 "Try a different charger, cable or port to rule out accessories",
                 "Check the warranty and book a repair or a loan device"],
    "network": ["Find out if one person or several are affected",
                "Check the service status page and the router or access point",
                "Ask the user to reconnect, then test with a wired connection",
                "Escalate to second line with the test results if several users are down"],
    "software": ["Note the exact error message and the app version",
                 "Restart the app, then the device",
                 "Check the licence, then repair or reinstall",
                 "For install requests, check it is on the approved list"],
    "email": ["Check the mailbox size and the service status",
              "Test in webmail to see if the problem is Outlook or the mailbox",
              "Check rules, junk and quarantine for missing mail",
              "Rebuild the Outlook profile if only the desktop app fails"],
    "printer": ["Check for paper jams, toner and error lights",
                "Clear the print queue and restart the printer",
                "Remove and re-add the printer on the user's device",
                "Log a supplier call if the fault is mechanical"],
    "security": ["Do not ask the user to forward the email, take a screenshot",
                 "If a password was entered, reset it now and sign out all sessions",
                 "Disconnect the device from the network if malware is suspected",
                 "Escalate to the security lead straight away and record the time"],
}

REPLY = {
    "P1": "Hi {name}, thanks for telling us. We are treating this as a top priority and someone is working on it now. We will update you within 15 minutes.",
    "P2": "Hi {name}, thanks for getting in touch. I can see this is stopping you from working, so it is near the front of the queue. You will hear from us within the hour.",
    "P3": "Hi {name}, thanks for your message. Your request is logged and a technician will contact you within four working hours.",
    "P4": "Hi {name}, thanks for your request. It is logged and we will complete it within one working day.",
}


@dataclass
class Result:
    category: str
    priority: str
    confidence: float
    due: datetime
    reasons: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    reply: str = ""
    escalate: bool = False
    duplicate_of: int | None = None
    needs_review: bool = False

    def to_dict(self):
        d = asdict(self)
        d["due"] = self.due.isoformat(timespec="minutes")
        return d


def pick_category(text):
    low = text.lower()
    scores = get_model().scores(text)
    hits = {}
    for cat, pattern in KEYWORDS.items():
        n = len(set(m.group(0) for m in re.finditer(pattern, low)))
        if n:
            hits[cat] = n
            scores[cat] += KEYWORD_WEIGHT * n * EXTRA.get(cat, 1.0)
    best = max(scores, key=scores.get)
    top = max(scores.values())
    exp = {c: math.exp(v - top) for c, v in scores.items()}
    conf = exp[best] / sum(exp.values())
    if best in hits:
        why = f"{best}: clear wording plus the model ({conf:.0%} sure)"
    else:
        why = f"{best}: model guess ({conf:.0%} sure)"
    return best, conf, why


def pick_priority(text, category, vip=False):
    low = text.lower()
    reasons = []
    many = bool(re.search(MANY, low))
    blocked = bool(re.search(BLOCKED, low))
    urgent = bool(re.search(URGENT, low))
    request = bool(re.search(REQUEST, low)) and not blocked

    if category == "security":
        reasons.append("security tickets always start at P1")
        return "P1", reasons
    if many and blocked:
        reasons.append("several people are affected and work is blocked")
        return "P1", reasons
    if many:
        reasons.append("several people are affected")
        level = 2
    elif blocked:
        reasons.append("one person cannot work")
        level = 3
    elif request:
        reasons.append("a request, nothing is broken")
        level = 4
    else:
        level = 3
    if urgent and level > 2:
        level -= 1
        reasons.append("the user says it is urgent")
    if vip and level > 2:
        level -= 1
        reasons.append("requester is on the priority list")
    return f"P{level}", reasons


def similarity(a, b):
    ta, tb = set(tokens(a)), set(tokens(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def find_duplicate(text, open_tickets, threshold=0.5):
    """open_tickets is a list of (id, text). Returns the id of the closest match."""
    best_id, best = None, threshold
    for tid, other in open_tickets:
        s = similarity(text, other)
        if s >= best:
            best_id, best = tid, s
    return best_id


def triage(text, requester="there", vip=False, created=None, open_tickets=()):
    created = created or datetime.now()
    category, conf, why = pick_category(text)
    priority, reasons = pick_priority(text, category, vip)
    reasons.insert(0, why)
    name = requester.split()[0] if requester else "there"
    return Result(
        category=category,
        priority=priority,
        confidence=round(conf, 2),
        due=due_time(priority, created),
        reasons=reasons,
        steps=FIRST_STEPS[category],
        reply=REPLY[priority].format(name=name),
        escalate=category == "security" or priority == "P1",
        duplicate_of=find_duplicate(text, open_tickets),
        # below this the guess is shaky, so a person should confirm the category
        needs_review=conf < 0.6,
    )
