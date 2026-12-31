import calendar
import re
import unicodedata
from datetime import date, timedelta

PREFIXES = ("trước", "vào", "đến", "hạn", "chậm nhất", "muộn nhất")

WEEKDAYS = {
    "hai": 0,
    "2": 0,
    "ba": 1,
    "3": 1,
    "tư": 2,
    "4": 2,
    "năm": 3,
    "5": 3,
    "sáu": 4,
    "6": 4,
    "bảy": 5,
    "7": 5,
}

WEEKDAY_PATTERN = re.compile(
    r"^(?:thứ (hai|ba|tư|năm|sáu|bảy|[2-7])|chủ nhật)(?: (tuần này|tuần sau))?$"
)
DAY_MONTH_PATTERN = re.compile(r"^(?:ngày )?(\d{1,2})/(\d{1,2})$")
FULL_DATE_PATTERN = re.compile(r"^(?:ngày )?(\d{1,2})/(\d{1,2})/(\d{4})$")
OFFSET_PATTERNS = (
    re.compile(r"^trong (\d+) (ngày|tuần)$"),
    re.compile(r"^(\d+) (ngày|tuần) nữa$"),
)


def clean_phrase(phrase: str) -> str:
    text = unicodedata.normalize("NFC", phrase).lower()
    text = re.sub(r"\s+", " ", text).strip(" .,;:!?")
    changed = True
    while changed:
        changed = False
        for prefix in PREFIXES:
            if text.startswith(prefix + " "):
                text = text[len(prefix) :].strip()
                changed = True
    return text


def make_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def end_of_month(year: int, month: int) -> date:
    return date(year, month, calendar.monthrange(year, month)[1])


def add_months(meeting_date: date, months: int) -> tuple[int, int]:
    index = meeting_date.year * 12 + (meeting_date.month - 1) + months
    return index // 12, index % 12 + 1


def resolve_weekday(match: re.Match, meeting_date: date) -> date:
    name, scope = match.group(1), match.group(2)
    target = 6 if name is None else WEEKDAYS[name]
    monday = meeting_date - timedelta(days=meeting_date.weekday())
    if scope == "tuần này":
        return monday + timedelta(days=target)
    if scope == "tuần sau":
        return monday + timedelta(days=7 + target)
    delta = (target - meeting_date.weekday()) % 7
    return meeting_date + timedelta(days=delta or 7)


def resolve_relative_date(phrase: str, meeting_date: date) -> date | None:
    text = clean_phrase(phrase)
    if not text:
        return None

    fixed_offsets = {"hôm nay": 0, "ngày mai": 1, "ngày kia": 2}
    if text in fixed_offsets:
        return meeting_date + timedelta(days=fixed_offsets[text])

    if text == "cuối tuần này":
        monday = meeting_date - timedelta(days=meeting_date.weekday())
        return monday + timedelta(days=6)
    if text == "cuối tháng":
        return end_of_month(meeting_date.year, meeting_date.month)
    if text == "cuối tháng sau":
        return end_of_month(*add_months(meeting_date, 1))
    if text == "đầu tháng sau":
        year, month = add_months(meeting_date, 1)
        return date(year, month, 1)

    match = WEEKDAY_PATTERN.match(text)
    if match:
        return resolve_weekday(match, meeting_date)

    match = FULL_DATE_PATTERN.match(text)
    if match:
        day, month, year = (int(group) for group in match.groups())
        return make_date(year, month, day)

    match = DAY_MONTH_PATTERN.match(text)
    if match:
        day, month = int(match.group(1)), int(match.group(2))
        candidate = make_date(meeting_date.year, month, day)
        if candidate is None:
            return None
        if candidate < meeting_date:
            return make_date(meeting_date.year + 1, month, day)
        return candidate

    for pattern in OFFSET_PATTERNS:
        match = pattern.match(text)
        if match:
            amount = int(match.group(1))
            days = amount * (7 if match.group(2) == "tuần" else 1)
            return meeting_date + timedelta(days=days)

    return None
