import json

import pytest

from meeting_tasks.metrics import aggregate, match_tasks, score_sample
from meeting_tasks.schema import ExtractionOut, Member, Sample, TaskOut

TRANSCRIPT = (
    "Anh Nam sẽ làm API đăng nhập xong trước thứ Sáu tuần sau. "
    "Chị Lan kiểm thử màn hình thanh toán trong hôm nay, gấp."
)
NAM_EVIDENCE = "Anh Nam sẽ làm API đăng nhập xong trước thứ Sáu tuần sau"
LAN_EVIDENCE = "Chị Lan kiểm thử màn hình thanh toán trong hôm nay, gấp"


def make_task(title="Xây dựng API đăng nhập", assignee="Nguyễn Văn Nam", priority="HIGH", due_date="2026-12-04", evidence=NAM_EVIDENCE) -> TaskOut:
    return TaskOut(
        title=title,
        description=None,
        task_type=None,
        priority=priority,
        assignee=assignee,
        reviewers=[],
        start_date=None,
        due_date=due_date,
        estimated_minutes=None,
        evidence=evidence,
    )


def lan_task(**overrides) -> TaskOut:
    values = {
        "title": "Kiểm thử màn hình thanh toán",
        "assignee": "Trần Thị Lan",
        "priority": "URGENT",
        "due_date": "2026-11-26",
        "evidence": LAN_EVIDENCE,
    }
    values.update(overrides)
    return make_task(**values)


def make_sample(*tasks: TaskOut, domain="it", genre="quick-notes") -> Sample:
    return Sample(
        id="s",
        domain=domain,
        genre=genre,
        length_bucket="short",
        hard_cases=[],
        meeting_date="2026-11-26",
        members=[Member(name="Nguyễn Văn Nam", role="dev"), Member(name="Trần Thị Lan", role="tester")],
        task_types=None,
        transcript=TRANSCRIPT,
        output=ExtractionOut(tasks=list(tasks)),
    )


def as_output(*tasks: TaskOut) -> str:
    return json.dumps({"tasks": [task.model_dump(mode="json") for task in tasks]}, ensure_ascii=False)


def test_match_tasks_pairs_similar_titles_one_to_one():
    gold = [make_task(), lan_task()]
    pred = [lan_task(title="Kiểm thử màn hình thanh toán"), make_task(title="Xây dựng API đăng nhập")]
    assert sorted(match_tasks(pred, gold)) == [(0, 1), (1, 0)]


def test_match_tasks_ignores_pairs_below_threshold():
    pred = [lan_task(title="Viết báo cáo tháng")]
    assert match_tasks(pred, [make_task()]) == []


def test_match_tasks_pairs_paraphrased_title_by_evidence():
    pred = [make_task(title="Lập trình chức năng đăng nhập phía server")]
    assert match_tasks(pred, [make_task()]) == [(0, 0)]


def test_match_tasks_pairs_slightly_different_evidence():
    pred = [make_task(title="Hoàn thiện cổng xác thực", evidence="Anh Nam sẽ làm API đăng nhập xong trước thứ Sáu")]
    assert match_tasks(pred, [make_task()]) == [(0, 0)]


def test_match_tasks_uses_title_when_evidence_is_shared():
    shared = "Anh Nam sẽ làm API đăng nhập và viết tài liệu API"
    gold = [make_task(title="Viết tài liệu API", evidence=shared), make_task(evidence=shared)]
    pred = [make_task(evidence=shared), make_task(title="Viết tài liệu cho API", evidence=shared)]
    assert sorted(match_tasks(pred, gold)) == [(0, 1), (1, 0)]


def test_match_tasks_prefers_same_assignee_on_equal_score():
    gold = [make_task(assignee="Nguyễn Văn Nam"), make_task(assignee="Trần Thị Lan")]
    pred = [make_task(assignee="Trần Thị Lan")]
    assert match_tasks(pred, gold) == [(0, 1)]


def test_score_sample_perfect_prediction():
    sample = make_sample(make_task(), lan_task())
    score = score_sample(as_output(make_task(), lan_task()), sample)
    assert score.json_valid
    assert (score.tp, score.fp, score.fn) == (2, 0, 0)
    assert score.assignee_correct == score.due_correct == score.priority_correct == score.matched == 2
    assert score.fabricated == 0


def test_score_sample_invalid_json_counts_as_all_fn():
    sample = make_sample(make_task(), lan_task())
    score = score_sample("không phải json", sample)
    assert not score.json_valid
    assert (score.tp, score.fp, score.fn) == (0, 0, 2)


def test_score_sample_counts_invalid_date_as_one_wrong_due_date():
    sample = make_sample(make_task(), lan_task())
    raw = as_output(make_task(), lan_task()).replace("2026-12-04", "2026-02-29")
    score = score_sample(raw, sample)
    assert score.json_valid
    assert (score.tp, score.fn, score.due_correct) == (2, 0, 1)


def test_score_sample_counts_wrong_fields_on_matched_tasks():
    sample = make_sample(make_task())
    wrong = make_task(assignee="Trần Thị Lan", priority="LOW", due_date="2026-12-05")
    score = score_sample(as_output(wrong), sample)
    assert score.matched == 1
    assert (score.assignee_correct, score.due_correct, score.priority_correct) == (0, 0, 0)


def test_score_sample_counts_fabricated_evidence():
    sample = make_sample(make_task())
    invented = make_task(evidence="Giám đốc yêu cầu mua thêm máy chủ")
    score = score_sample(as_output(make_task(), invented), sample)
    assert score.fabricated == 1
    assert score.fp == 1


def test_aggregate_both_empty_gives_perfect_scores():
    samples = [make_sample(), make_sample()]
    scores = [score_sample('{"tasks": []}', sample) for sample in samples]
    result = aggregate(scores, samples)
    assert result["precision"] == result["recall"] == result["f1"] == 1.0
    assert result["json_valid_rate"] == 1.0


def test_aggregate_empty_meeting_false_positive_rate():
    samples = [make_sample(), make_sample()]
    scores = [
        score_sample('{"tasks": []}', samples[0]),
        score_sample(as_output(make_task()), samples[1]),
    ]
    assert aggregate(scores, samples)["empty_meeting_false_positive_rate"] == 0.5


def test_aggregate_invalid_json_is_not_a_false_positive():
    samples = [make_sample()]
    scores = [score_sample("hỏng", samples[0])]
    result = aggregate(scores, samples)
    assert result["empty_meeting_false_positive_rate"] == 0.0
    assert result["json_valid_rate"] == 0.0


def test_aggregate_computes_precision_recall_and_accuracies():
    samples = [make_sample(make_task(), lan_task())]
    scores = [score_sample(as_output(make_task(), make_task(title="Việc bịa hoàn toàn khác", evidence=NAM_EVIDENCE)), samples[0])]
    result = aggregate(scores, samples)
    assert result["precision"] == 0.5
    assert result["recall"] == 0.5
    assert result["f1"] == 0.5
    assert result["assignee_accuracy"] == 1.0
    assert result["fabricated_evidence_rate"] == 0.0


def test_aggregate_breaks_down_f1_by_domain_and_genre():
    samples = [
        make_sample(make_task(), domain="it", genre="quick-notes"),
        make_sample(make_task(), domain="hr", genre="formal-minutes"),
    ]
    scores = [
        score_sample(as_output(make_task()), samples[0]),
        score_sample('{"tasks": []}', samples[1]),
    ]
    result = aggregate(scores, samples)
    assert result["f1_by_domain"] == {"it": 1.0, "hr": 0.0}
    assert result["f1_by_genre"] == {"quick-notes": 1.0, "formal-minutes": 0.0}


def test_aggregate_rejects_length_mismatch():
    with pytest.raises(ValueError):
        aggregate([], [make_sample()])


def aggregate_pair(predicted: TaskOut, expected: TaskOut) -> dict:
    sample = make_sample(expected)
    return aggregate([score_sample(as_output(predicted), sample)], [sample])


@pytest.mark.parametrize(
    ("field", "value", "metric"),
    [
        ("task_type", "bug", "task_type_accuracy"),
        ("start_date", "2026-11-27", "start_date_accuracy"),
        ("estimated_minutes", 60, "estimated_minutes_accuracy"),
        ("reviewers", ["Trần Thị Lan"], "reviewers_accuracy"),
    ],
)
def test_aggregate_scores_secondary_fields(field, value, metric):
    expected = TaskOut(**{**make_task().model_dump(), field: value})
    assert aggregate_pair(expected, expected)[metric] == 1.0
    assert aggregate_pair(make_task(), expected)[metric] == 0.0


def test_reviewers_accuracy_ignores_order_and_case():
    expected = make_task().model_copy(update={"reviewers": ["Trần Thị Lan", "Nguyễn Văn Nam"]})
    predicted = make_task().model_copy(update={"reviewers": ["nguyễn văn nam", "Trần Thị Lan"]})
    assert aggregate_pair(predicted, expected)["reviewers_accuracy"] == 1.0


def test_description_metrics_cover_only_tasks_with_gold_description():
    gold = [make_task().model_copy(update={"description": "Dùng OAuth"}), lan_task()]
    sample = make_sample(*gold)
    missing = aggregate([score_sample(as_output(make_task(), lan_task()), sample)], [sample])
    assert missing["description_recall"] == 0.0
    assert missing["description_similarity"] is None
    written = aggregate([score_sample(as_output(*gold), sample)], [sample])
    assert written["description_recall"] == 1.0
    assert written["description_similarity"] == 1.0


def test_description_similarity_averages_partial_matches():
    expected = make_task().model_copy(update={"description": "abcd"})
    predicted = make_task().model_copy(update={"description": "abxy"})
    assert aggregate_pair(predicted, expected)["description_similarity"] == 0.5
