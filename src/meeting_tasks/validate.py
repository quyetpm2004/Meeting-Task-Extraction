import re
from datetime import date

from meeting_tasks.dates import resolve_relative_date
from meeting_tasks.schema import Priority, Sample
from meeting_tasks.text_norm import contains_normalized, normalize_text

URGENT_HINTS = ("gấp", "khẩn", "ngay", "hôm nay", "trong ngày", "24h", "24 giờ")


def has_urgent_hint(evidence: str) -> bool:
    text = normalize_text(evidence)
    return any(re.search(rf"(?<!\w){re.escape(hint)}(?!\w)", text) for hint in URGENT_HINTS)


def validate_sample(sample: Sample) -> list[str]:
    errors: list[str] = []
    member_names = {normalize_text(member.name) for member in sample.members}
    meeting_date = date.fromisoformat(sample.meeting_date)
    phrases = {normalize_text(title): phrase for title, phrase in sample.due_phrases.items()}
    seen: set[tuple[str, str]] = set()

    for task in sample.output.tasks:
        label = task.title.strip() or "(không tên)"

        if not task.title.strip():
            errors.append("empty-title: task có tiêu đề rỗng")

        if not contains_normalized(sample.transcript, task.evidence):
            errors.append(f"evidence-missing: {label}")

        if task.assignee is not None and normalize_text(task.assignee) not in member_names:
            errors.append(f"assignee-unknown: {label} -> {task.assignee}")

        for reviewer in task.reviewers:
            if normalize_text(reviewer) not in member_names:
                errors.append(f"reviewer-unknown: {label} -> {reviewer}")

        if task.task_type is not None:
            allowed = sample.task_types or []
            if task.task_type not in allowed:
                errors.append(f"task-type-unknown: {label} -> {task.task_type}")

        if task.start_date and task.due_date and task.due_date < task.start_date:
            errors.append(f"date-order: {label}")

        phrase = phrases.get(normalize_text(task.title))
        if phrase is not None:
            resolved = resolve_relative_date(phrase, meeting_date)
            if resolved is not None and resolved.isoformat() != task.due_date:
                errors.append(
                    f"due-mismatch: {label} -> '{phrase}' = {resolved.isoformat()}, nhãn {task.due_date}"
                )

        key = (normalize_text(task.title), normalize_text(task.assignee or ""))
        if key in seen:
            errors.append(f"duplicate-task: {label}")
        seen.add(key)

        if task.priority == Priority.URGENT and not has_urgent_hint(task.evidence):
            errors.append(f"urgent-without-hint: {label}")

    return errors
