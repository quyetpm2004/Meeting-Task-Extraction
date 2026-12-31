import json

import pytest

from meeting_tasks.schema import ExtractionOut, Priority, parse_output


def make_task(**overrides):
    task = {
        "title": "Xây dựng API đăng nhập",
        "description": "Làm API đăng nhập theo thống nhất trong cuộc họp.",
        "task_type": "feature",
        "priority": "HIGH",
        "assignee": "Nguyễn Văn Nam",
        "reviewers": [],
        "start_date": None,
        "due_date": "2026-12-04",
        "estimated_minutes": None,
        "evidence": "Anh Nam sẽ làm API đăng nhập xong trước thứ Sáu tuần sau",
    }
    task.update(overrides)
    return task


def dump(*tasks):
    return json.dumps({"tasks": list(tasks)}, ensure_ascii=False)


def test_parse_output_accepts_empty_tasks():
    assert parse_output('{"tasks": []}').tasks == []


def test_parse_output_accepts_full_task():
    result = parse_output(dump(make_task()))
    assert isinstance(result, ExtractionOut)
    assert result.tasks[0].priority == Priority.HIGH
    assert result.tasks[0].due_date == "2026-12-04"


def test_parse_output_rejects_bad_priority():
    with pytest.raises(ValueError):
        parse_output(dump(make_task(priority="CRITICAL")))


@pytest.mark.parametrize("field", ["start_date", "due_date"])
@pytest.mark.parametrize("value", ["2026-02-29", "2026-2-9", "thứ Sáu", ""])
def test_parse_output_clears_only_the_invalid_date(field, value):
    broken = make_task(**{field: value})
    valid = make_task(title="Viết tài liệu API", start_date="2026-12-01")
    result = parse_output(dump(broken, valid))
    assert [task.model_dump(mode="json") for task in result.tasks] == [{**broken, field: None}, valid]


def test_parse_output_keeps_real_leap_day():
    assert parse_output(dump(make_task(due_date="2028-02-29"))).tasks[0].due_date == "2028-02-29"


@pytest.mark.parametrize("text", ["[]", '{"tasks": null}', '{"tasks": ["a"]}'])
def test_parse_output_rejects_wrong_shape(text):
    with pytest.raises(ValueError):
        parse_output(text)


def test_label_model_still_rejects_invalid_date():
    with pytest.raises(ValueError):
        ExtractionOut.model_validate({"tasks": [make_task(due_date="2026-02-29")]})


def test_parse_output_rejects_title_over_200_chars():
    with pytest.raises(ValueError):
        parse_output(dump(make_task(title="a" * 201)))


def test_parse_output_rejects_negative_estimated_minutes():
    with pytest.raises(ValueError):
        parse_output(dump(make_task(estimated_minutes=-1)))


def test_parse_output_rejects_non_json():
    with pytest.raises(ValueError):
        parse_output("xin chào")


def test_parse_output_rejects_missing_key():
    task = make_task()
    del task["evidence"]
    with pytest.raises(ValueError):
        parse_output(dump(task))
