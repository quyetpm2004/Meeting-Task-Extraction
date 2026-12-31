import re
import unicodedata
from datetime import date, timedelta

from meeting_tasks.schema import ExtractionOut

NUMBER_WORDS = {
    "một": 1,
    "hai": 2,
    "ba": 3,
    "bốn": 4,
    "năm": 5,
    "sáu": 6,
    "bảy": 7,
    "tám": 8,
    "chín": 9,
    "mười": 10,
}

OFFSET_PATTERN = re.compile(
    r"(?<!\w)(?:(\d{1,3}|" + "|".join(NUMBER_WORDS) + r") (ngày|tuần) nữa"
    r"|trong (?:vòng )?(\d{1,3}) (ngày|tuần)(?! (?:qua|vừa qua|gần đây|trước|đầu)(?!\w)))(?!\w)"
)
OTHER_DEADLINE_PATTERN = re.compile(r"(?<!\w)(?:chậm nhất|muộn nhất|trước)(?!\w)")
START_PATTERN = re.compile(r"(?<!\w)bắt đầu(?: từ| sau)? $")


def offset_due_date(evidence: str, meeting_date: str) -> str | None:
    text = re.sub(r"\s+", " ", unicodedata.normalize("NFC", evidence).lower())
    matches = list(OFFSET_PATTERN.finditer(text))
    if len(matches) != 1 or OTHER_DEADLINE_PATTERN.search(text):
        return None
    match = matches[0]
    if START_PATTERN.search(text[: match.start()]):
        return None
    number = match.group(1) or match.group(3)
    unit = match.group(2) or match.group(4)
    amount = NUMBER_WORDS.get(number) or int(number)
    days = amount * (7 if unit == "tuần" else 1)
    return (date.fromisoformat(meeting_date) + timedelta(days=days)).isoformat()


def recompute_offset_due_dates(output: ExtractionOut, meeting_date: str) -> ExtractionOut:
    tasks = []
    for task in output.tasks:
        due_date = offset_due_date(task.evidence, meeting_date) if task.due_date else None
        tasks.append(task.model_copy(update={"due_date": due_date}) if due_date else task)
    return ExtractionOut(tasks=tasks)
