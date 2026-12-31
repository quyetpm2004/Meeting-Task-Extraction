from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher

from meeting_tasks.postprocess import recompute_offset_due_dates
from meeting_tasks.schema import Sample, TaskOut, parse_output
from meeting_tasks.text_norm import contains_normalized, normalize_text


@dataclass
class SampleScore:
    json_valid: bool
    pred_count: int
    gold_count: int
    tp: int
    fp: int
    fn: int
    matched: int
    assignee_correct: int
    due_correct: int
    priority_correct: int
    fabricated: int
    task_type_correct: int = 0
    start_date_correct: int = 0
    estimated_minutes_correct: int = 0
    reviewers_correct: int = 0
    description_expected: int = 0
    description_written: int = 0
    description_similarity_sum: float = 0.0


def same_assignee(first: TaskOut, second: TaskOut) -> bool:
    return normalize_text(first.assignee or "") == normalize_text(second.assignee or "")


def reviewer_names(task: TaskOut) -> set[str]:
    return {normalize_text(name) for name in task.reviewers}


def similarity(first: str, second: str) -> float:
    return SequenceMatcher(None, normalize_text(first), normalize_text(second)).ratio()


def match_tasks(
    pred: list[TaskOut],
    gold: list[TaskOut],
    threshold: float = 0.6,
    evidence_threshold: float = 0.7,
) -> list[tuple[int, int]]:
    candidates = []
    for pred_index, predicted in enumerate(pred):
        for gold_index, expected in enumerate(gold):
            title_score = similarity(predicted.title, expected.title)
            evidence_score = similarity(predicted.evidence, expected.evidence)
            if title_score >= threshold or evidence_score >= evidence_threshold:
                candidates.append(
                    (
                        -(title_score + evidence_score),
                        not same_assignee(predicted, expected),
                        pred_index,
                        gold_index,
                    )
                )
    candidates.sort()

    used_pred: set[int] = set()
    used_gold: set[int] = set()
    pairs: list[tuple[int, int]] = []
    for _, _, pred_index, gold_index in candidates:
        if pred_index in used_pred or gold_index in used_gold:
            continue
        used_pred.add(pred_index)
        used_gold.add(gold_index)
        pairs.append((pred_index, gold_index))
    return pairs


def score_sample(raw_output: str, sample: Sample, recompute_due: bool = False) -> SampleScore:
    gold = sample.output.tasks
    try:
        output = parse_output(raw_output)
    except ValueError:
        return SampleScore(False, 0, len(gold), 0, 0, len(gold), 0, 0, 0, 0, 0)
    if recompute_due:
        output = recompute_offset_due_dates(output, sample.meeting_date)
    pred = output.tasks

    pairs = match_tasks(pred, gold)
    assignee_correct = sum(1 for p, g in pairs if same_assignee(pred[p], gold[g]))
    due_correct = sum(1 for p, g in pairs if pred[p].due_date == gold[g].due_date)
    priority_correct = sum(1 for p, g in pairs if pred[p].priority == gold[g].priority)
    described = [(pred[p], gold[g]) for p, g in pairs if gold[g].description]
    description_scores = [
        similarity(predicted.description, expected.description)
        for predicted, expected in described
        if predicted.description
    ]
    fabricated = sum(
        1 for task in pred if not contains_normalized(sample.transcript, task.evidence)
    )
    return SampleScore(
        json_valid=True,
        pred_count=len(pred),
        gold_count=len(gold),
        tp=len(pairs),
        fp=len(pred) - len(pairs),
        fn=len(gold) - len(pairs),
        matched=len(pairs),
        assignee_correct=assignee_correct,
        due_correct=due_correct,
        priority_correct=priority_correct,
        fabricated=fabricated,
        task_type_correct=sum(1 for p, g in pairs if pred[p].task_type == gold[g].task_type),
        start_date_correct=sum(1 for p, g in pairs if pred[p].start_date == gold[g].start_date),
        estimated_minutes_correct=sum(
            1 for p, g in pairs if pred[p].estimated_minutes == gold[g].estimated_minutes
        ),
        reviewers_correct=sum(
            1 for p, g in pairs if reviewer_names(pred[p]) == reviewer_names(gold[g])
        ),
        description_expected=len(described),
        description_written=len(description_scores),
        description_similarity_sum=sum(description_scores),
    )


def precision_of(tp: int, fp: int, fn: int) -> float:
    if tp + fp == 0:
        return 1.0 if fn == 0 else 0.0
    return tp / (tp + fp)


def recall_of(tp: int, fn: int) -> float:
    if tp + fn == 0:
        return 1.0
    return tp / (tp + fn)


def f1_of(tp: int, fp: int, fn: int) -> float:
    precision = precision_of(tp, fp, fn)
    recall = recall_of(tp, fn)
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def ratio_or_none(numerator: float, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def grouped_f1(scores: list[SampleScore], keys: list[str]) -> dict[str, float]:
    totals: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for score, key in zip(scores, keys):
        totals[key][0] += score.tp
        totals[key][1] += score.fp
        totals[key][2] += score.fn
    return {key: f1_of(*values) for key, values in totals.items()}


def aggregate(scores: list[SampleScore], samples: list[Sample]) -> dict:
    if len(scores) != len(samples):
        raise ValueError("Số điểm và số mẫu phải bằng nhau")

    tp = sum(score.tp for score in scores)
    fp = sum(score.fp for score in scores)
    fn = sum(score.fn for score in scores)
    matched = sum(score.matched for score in scores)
    predicted = sum(score.pred_count for score in scores)

    description_expected = sum(score.description_expected for score in scores)
    description_written = sum(score.description_written for score in scores)

    empty_pairs = [score for score in scores if score.gold_count == 0]
    false_positive = sum(1 for score in empty_pairs if score.pred_count > 0)

    return {
        "json_valid_rate": ratio_or_none(sum(1 for s in scores if s.json_valid), len(scores)),
        "precision": precision_of(tp, fp, fn),
        "recall": recall_of(tp, fn),
        "f1": f1_of(tp, fp, fn),
        "assignee_accuracy": ratio_or_none(sum(s.assignee_correct for s in scores), matched),
        "due_accuracy": ratio_or_none(sum(s.due_correct for s in scores), matched),
        "priority_accuracy": ratio_or_none(sum(s.priority_correct for s in scores), matched),
        "task_type_accuracy": ratio_or_none(
            sum(s.task_type_correct for s in scores), matched
        ),
        "start_date_accuracy": ratio_or_none(
            sum(s.start_date_correct for s in scores), matched
        ),
        "estimated_minutes_accuracy": ratio_or_none(
            sum(s.estimated_minutes_correct for s in scores), matched
        ),
        "reviewers_accuracy": ratio_or_none(
            sum(s.reviewers_correct for s in scores), matched
        ),
        "description_recall": ratio_or_none(description_written, description_expected),
        "description_similarity": ratio_or_none(
            sum(s.description_similarity_sum for s in scores), description_written
        ),
        "empty_meeting_false_positive_rate": ratio_or_none(false_positive, len(empty_pairs)),
        "fabricated_evidence_rate": (
            sum(s.fabricated for s in scores) / predicted if predicted else 0.0
        ),
        "f1_by_domain": grouped_f1(scores, [sample.domain for sample in samples]),
        "f1_by_genre": grouped_f1(scores, [sample.genre for sample in samples]),
    }
