import re
from datetime import datetime

from dateutil import parser as date_parser


_MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
_MONTH += r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|"
_MONTH += r"Nov(?:ember)?|Dec(?:ember)?)"
_DATE = rf"(?:\d{{1,2}}[/-]\d{{1,2}}(?:[/-]\d{{2,4}})?|{_MONTH}\s+\d{{1,2}}(?:,\s*\d{{4}})?)"
_DATE_PATTERN = re.compile(rf"(?P<date>{_DATE})", re.IGNORECASE)
_ASSIGNMENT_WORDS = re.compile(
    r"\b(assignment|homework|quiz|exam|test|midterm|final|project|paper|lab|presentation)\b",
    re.IGNORECASE,
)
_WEIGHT_PATTERN = re.compile(
    r"(?P<weight>\d+(?:\.\d+)?)\s*(?:%|percent(?:age)?(?:\s+points?)?)",
    re.IGNORECASE,
)


def parse_assignments(text, default_year=None):
    """Extract likely assignment rows from syllabus text.

    This intentionally uses conservative keyword/date matching. Lines that do
    not look like coursework are ignored so dates such as office hours or
    holidays do not become calendar assignments.
    """
    default_year = default_year or datetime.now().year
    results = []
    seen = set()

    for raw_line in text.splitlines():
        line = " ".join(raw_line.split())
        date_match = _DATE_PATTERN.search(line)
        if not date_match or not _ASSIGNMENT_WORDS.search(line):
            continue

        date_text = date_match.group("date")
        try:
            due = date_parser.parse(
                date_text,
                default=datetime(default_year, 1, 1),
                fuzzy=False,
            ).date()
        except (TypeError, ValueError, OverflowError):
            continue

        name = line[:date_match.start()]
        name = re.sub(r"[\s:;,.\-–—]+$", "", name)
        name = re.sub(r"\b(due|is due|deadline)\b\s*$", "", name, flags=re.IGNORECASE)
        name = re.sub(r"^[\s:;,.\-–—]+", "", name).strip()
        if not name:
            continue

        key = (name.casefold(), due)
        if key in seen:
            continue
        seen.add(key)

        weight_match = _WEIGHT_PATTERN.search(line)
        hours_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?)\b", line, re.IGNORECASE)
        results.append({
            "name": name,
            "due": due,
            "weight": float(weight_match.group(1)) if weight_match else None,
            "hours": float(hours_match.group(1)) if hours_match else None,
        })

    return results
