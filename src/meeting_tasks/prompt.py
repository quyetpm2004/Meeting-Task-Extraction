from datetime import date, timedelta

from meeting_tasks.schema import Member, check_iso_date

OUTPUT_INSTRUCTION = "Trích xuất công việc dưới dạng JSON."
WEEKDAY_NAMES = [
    "Thứ Hai/Monday",
    "Thứ Ba/Tuesday",
    "Thứ Tư/Wednesday",
    "Thứ Năm/Thursday",
    "Thứ Sáu/Friday",
    "Thứ Bảy/Saturday",
    "Chủ Nhật/Sunday",
]


def week_line(label: str, monday: date) -> str:
    days = [monday + timedelta(days=offset) for offset in range(7)]
    return f"{label}: " + ", ".join(
        f"{WEEKDAY_NAMES[day.weekday()]} {day.isoformat()}" for day in days
    )


def calendar_lines(meeting_date: str) -> list[str]:
    day = date.fromisoformat(meeting_date)
    monday = day - timedelta(days=day.weekday())
    return [
        f"Ngày họp: {meeting_date} ({WEEKDAY_NAMES[day.weekday()]})",
        week_line("Tuần này", monday),
        week_line("Tuần sau", monday + timedelta(days=7)),
    ]


def build_prompt(
    meeting_date: str,
    members: list[Member],
    task_types: list[str] | None,
    transcript: str,
) -> str:
    check_iso_date(meeting_date)
    if not transcript.strip():
        raise ValueError("Biên bản không được để trống")

    lines = [*calendar_lines(meeting_date), "Thành viên:"]
    lines.extend(f"- {member.name} ({member.role})" for member in members)
    if task_types:
        lines.append(f"Loại task: {', '.join(task_types)}")
    lines.extend(["", "Biên bản:", transcript, "", OUTPUT_INSTRUCTION])
    return "\n".join(lines)


def to_chat_messages(
    prompt: str, output_json: str | None = None
) -> list[dict[str, str]]:
    messages = [{"role": "user", "content": prompt}]
    if output_json is not None:
        messages.append({"role": "assistant", "content": output_json})
    return messages
