import unicodedata

from meeting_tasks.schema import ExtractionOut, Member, Sample, TaskOut
from meeting_tasks.validate import validate_sample

TRANSCRIPT = (
    "Anh Nam sẽ làm API đăng nhập xong trước thứ Sáu tuần sau, gấp nhé. "
    "Lan kiểm thử màn hình thanh toán khi nào xong thì xong."
)


def make_task(**overrides) -> TaskOut:
    data = {
        "title": "Xây dựng API đăng nhập",
        "description": None,
        "task_type": "feature",
        "priority": "HIGH",
        "assignee": "Nguyễn Văn Nam",
        "reviewers": [],
        "start_date": None,
        "due_date": "2026-12-04",
        "estimated_minutes": None,
        "evidence": "Anh Nam sẽ làm API đăng nhập xong trước thứ Sáu tuần sau, gấp nhé",
    }
    data.update(overrides)
    return TaskOut(**data)


def make_sample(*tasks: TaskOut, **overrides) -> Sample:
    data = {
        "id": "s1",
        "domain": "it",
        "genre": "transcript",
        "length_bucket": "short",
        "hard_cases": [],
        "meeting_date": "2026-11-26",
        "members": [
            Member(name="Nguyễn Văn Nam", role="backend_dev"),
            Member(name="Trần Thị Lan", role="tester"),
        ],
        "task_types": ["feature", "bug"],
        "transcript": TRANSCRIPT,
        "output": ExtractionOut(tasks=list(tasks) or [make_task()]),
    }
    data.update(overrides)
    return Sample(**data)


def codes(sample: Sample) -> list[str]:
    return [error.split(":")[0] for error in validate_sample(sample)]


def test_valid_sample_has_no_errors():
    assert validate_sample(make_sample()) == []


def test_empty_task_list_is_valid():
    sample = make_sample()
    sample.output = ExtractionOut(tasks=[])
    assert validate_sample(sample) == []


def test_evidence_missing():
    sample = make_sample(make_task(evidence="Chị Hoa chốt báo cáo tháng"))
    assert "evidence-missing" in codes(sample)


def test_evidence_with_different_line_breaks_is_accepted():
    sample = make_sample(
        make_task(evidence="Anh Nam sẽ làm API\nđăng nhập xong trước thứ Sáu tuần sau")
    )
    assert "evidence-missing" not in codes(sample)


def test_assignee_unknown():
    assert "assignee-unknown" in codes(make_sample(make_task(assignee="Hoàng Văn Ba")))


def test_assignee_null_is_allowed():
    assert "assignee-unknown" not in codes(make_sample(make_task(assignee=None)))


def test_assignee_nfd_matches_nfc_member():
    nfd = unicodedata.normalize("NFD", "Nguyễn Văn Nam")
    assert "assignee-unknown" not in codes(make_sample(make_task(assignee=nfd)))


def test_reviewer_unknown():
    assert "reviewer-unknown" in codes(make_sample(make_task(reviewers=["Người lạ"])))


def test_task_type_unknown():
    assert "task-type-unknown" in codes(make_sample(make_task(task_type="epic")))


def test_task_type_must_be_null_when_no_task_types():
    sample = make_sample(make_task(task_type="feature"), task_types=None)
    assert "task-type-unknown" in codes(sample)
    sample = make_sample(make_task(task_type=None), task_types=None)
    assert "task-type-unknown" not in codes(sample)


def test_date_order():
    sample = make_sample(make_task(start_date="2026-12-10", due_date="2026-12-04"))
    assert "date-order" in codes(sample)


def test_due_mismatch_when_phrase_resolves_to_other_date():
    sample = make_sample(
        make_task(due_date="2026-12-05"),
        due_phrases={"Xây dựng API đăng nhập": "thứ Sáu tuần sau"},
    )
    assert "due-mismatch" in codes(sample)


def test_due_match_when_phrase_resolves_to_same_date():
    sample = make_sample(
        make_task(),
        due_phrases={"Xây dựng API đăng nhập": "thứ Sáu tuần sau"},
    )
    assert "due-mismatch" not in codes(sample)


def test_unresolvable_due_phrase_is_ignored():
    sample = make_sample(
        make_task(due_date=None),
        due_phrases={"Xây dựng API đăng nhập": "sớm nhất có thể"},
    )
    assert "due-mismatch" not in codes(sample)


def test_duplicate_task():
    sample = make_sample(make_task(), make_task(title="  xây dựng api đăng nhập "))
    assert "duplicate-task" in codes(sample)


def test_same_title_different_assignee_is_not_duplicate():
    sample = make_sample(make_task(), make_task(assignee="Trần Thị Lan"))
    assert "duplicate-task" not in codes(sample)


def test_urgent_without_hint():
    sample = make_sample(
        make_task(
            priority="URGENT",
            evidence="Lan kiểm thử màn hình thanh toán khi nào xong thì xong",
            assignee="Trần Thị Lan",
        )
    )
    assert "urgent-without-hint" in codes(sample)


def test_urgent_with_hint_is_accepted():
    sample = make_sample(make_task(priority="URGENT"))
    assert "urgent-without-hint" not in codes(sample)


def test_empty_title():
    sample = make_sample(make_task(title="   "))
    assert "empty-title" in codes(sample)
