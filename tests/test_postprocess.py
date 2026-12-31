import json

import pytest

from meeting_tasks.metrics import score_sample
from meeting_tasks.postprocess import offset_due_date, recompute_offset_due_dates
from meeting_tasks.schema import ExtractionOut, Sample

MEETING_DATE = "2026-11-20"


def make_task(**overrides):
    task = {
        "title": "Họp phân công nhân sự kiểm kê",
        "description": None,
        "task_type": None,
        "priority": "MEDIUM",
        "assignee": "Trần Thị Mai",
        "reviewers": [],
        "start_date": None,
        "due_date": "2026-12-14",
        "estimated_minutes": None,
        "evidence": "Bà Mai sẽ họp phân công nhân sự kiểm kê, dự kiến 3 tuần nữa",
    }
    task.update(overrides)
    return task


def make_output(*tasks):
    return ExtractionOut.model_validate({"tasks": list(tasks)})


@pytest.mark.parametrize(
    "evidence,expected",
    [
        ("Bà Mai họp phân công nhân sự, dự kiến 3 tuần nữa", "2026-12-11"),
        ("Ông Sơn báo lại trong 14 ngày", "2026-12-04"),
        ("Ông Sơn báo lại trong vòng 5 ngày", "2026-11-25"),
        ("Bà Lan báo lại sau hai tuần nữa", "2026-12-04"),
        ("Phân tích liên kết | Khoa | 4 TUẦN NỮA | Chưa bắt đầu", "2026-12-18"),
        ("Hạn: trong 10 ngày — Thiết kế phiếu khám · Châu Thu Long", "2026-11-30"),
        ("Bà Lan khảo sát, bắt đầu từ thứ Hai, có kết quả trong 2 tuần", "2026-12-04"),
        ("Tìm hiểu cách gọi khách sau 30 ngày của hãng khác | Linh | 3 tuần nữa", "2026-12-11"),
    ],
)
def test_offset_due_date_counts_from_meeting_day(evidence, expected):
    assert offset_due_date(evidence, MEETING_DATE) == expected


@pytest.mark.parametrize(
    "evidence",
    [
        "Bà Mai nộp báo cáo vào thứ Sáu",
        "Cần thêm người chụp ảnh trong hai ngày đón khách",
        "Ông Tuấn ghi lượt khách trong 2 tuần và gửi chậm nhất thứ Sáu tuần sau",
        "Bà Hà gộp số liệu trong 10 ngày, nộp trước 15/12",
        "Bà Mai tổng hợp lỗi phát sinh trong 7 ngày qua, nộp thứ Sáu",
        "Ông Nam xem lại đơn hàng trong 30 ngày gần đây",
        "Ông Nam làm báo cáo, bắt đầu 2 tuần nữa",
        "Ông Nam gửi bản nháp trong 3 ngày, 2 tuần nữa gửi bản cuối",
        "Ông Nam trả lời trong 999999999 ngày",
    ],
)
def test_offset_due_date_ignores_unclear_evidence(evidence):
    assert offset_due_date(evidence, MEETING_DATE) is None


def test_recompute_replaces_only_the_wrong_due_date():
    output = make_output(
        make_task(),
        make_task(due_date="2026-11-27", evidence="Bà Mai nộp báo cáo vào thứ Sáu"),
    )
    result = recompute_offset_due_dates(output, MEETING_DATE)
    assert [task.due_date for task in result.tasks] == ["2026-12-11", "2026-11-27"]
    assert result.tasks[0].title == output.tasks[0].title
    assert output.tasks[0].due_date == "2026-12-14"


def test_recompute_keeps_missing_due_date():
    output = make_output(make_task(due_date=None))
    assert recompute_offset_due_dates(output, MEETING_DATE).tasks[0].due_date is None


def test_score_sample_recomputes_only_when_asked():
    gold = make_task(due_date="2026-12-11")
    sample = Sample.model_validate(
        {
            "id": "s1",
            "domain": "admin",
            "genre": "minutes-bullets",
            "length_bucket": "short",
            "meeting_date": MEETING_DATE,
            "members": [{"name": "Trần Thị Mai", "role": "office_manager"}],
            "task_types": None,
            "transcript": gold["evidence"],
            "output": {"tasks": [gold]},
        }
    )
    raw = json.dumps({"tasks": [make_task()]}, ensure_ascii=False)
    assert score_sample(raw, sample).due_correct == 0
    assert score_sample(raw, sample, recompute_due=True).due_correct == 1
