import json
import random
from pathlib import Path

import pytest

from meeting_tasks.dataset import (
    build_dataset,
    dedupe,
    load_raw,
    split_dataset,
    to_training_record,
    write_split,
)
from meeting_tasks.prompt import build_prompt
from meeting_tasks.schema import ExtractionOut, Member, Sample, TaskOut, parse_output
from meeting_tasks.text_norm import normalize_text

EVIDENCE = "Anh Nam sẽ làm API đăng nhập"
VOCABULARY = [f"từ{n}" for n in range(600)]
DOMAINS = ["it", "sales", "marketing", "hr", "finance", "operations", "admin", "legal", "customer-support"]
GENRES = ["formal-minutes", "quick-notes", "spoken-transcript", "summary-message", "conclusion-email"]


def random_words(seed: int, count: int = 100) -> str:
    rng = random.Random(seed)
    return " ".join(rng.choice(VOCABULARY) for _ in range(count))


def make_sample(index: int, domain: str = "it", genre: str = "quick-notes", transcript: str | None = None, evidence: str = EVIDENCE) -> Sample:
    body = transcript if transcript is not None else f"{random_words(index)} {EVIDENCE} {random_words(index + 100000, 20)}"
    task = TaskOut(
        title=f"Việc số {index}",
        description=None,
        task_type="feature",
        priority="MEDIUM",
        assignee="Nguyễn Văn Nam",
        reviewers=[],
        start_date=None,
        due_date=None,
        estimated_minutes=None,
        evidence=evidence,
    )
    return Sample(
        id=f"s{index}",
        domain=domain,
        genre=genre,
        length_bucket="short",
        hard_cases=[],
        meeting_date="2026-11-26",
        members=[Member(name="Nguyễn Văn Nam", role="backend_dev")],
        task_types=["feature"],
        transcript=body,
        output=ExtractionOut(tasks=[task]),
    )


def balanced_samples(total: int) -> list[Sample]:
    return [
        make_sample(i, DOMAINS[i % len(DOMAINS)], GENRES[(i // len(DOMAINS)) % len(GENRES)])
        for i in range(total)
    ]


def write_jsonl(path: Path, lines: list[str]) -> None:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_load_raw_separates_bad_lines(tmp_path):
    good = make_sample(1).model_dump_json()
    wrong_schema = json.dumps({"id": "x"})
    path = tmp_path / "raw.jsonl"
    write_jsonl(path, [good, "{không phải json", wrong_schema])
    samples, errors = load_raw([path])
    assert [sample.id for sample in samples] == ["s1"]
    assert len(errors) == 2
    assert errors[0][0].endswith(":2")
    assert errors[1][0].endswith(":3")


def test_dedupe_drops_near_duplicate_keeps_first():
    original = make_sample(1, transcript=f"{random_words(5)} {EVIDENCE}")
    words = original.transcript.split(" ")
    words[10] = "khácbiệt"
    near = make_sample(2, transcript=" ".join(words))
    different = make_sample(3, transcript=f"{random_words(9)} {EVIDENCE}")
    kept = dedupe([original, near, different])
    assert [sample.id for sample in kept] == ["s1", "s3"]


def test_dedupe_keeps_distinct_samples():
    samples = [make_sample(i) for i in range(20)]
    assert len(dedupe(samples)) == 20


def ids(samples: list[Sample]) -> set[str]:
    return {sample.id for sample in samples}


def test_split_dataset_has_no_overlap():
    samples = balanced_samples(200)
    train, val, test = split_dataset(samples, val_size=20, test_size=30, seed=1)
    assert (len(train), len(val), len(test)) == (150, 20, 30)
    assert not ids(train) & ids(val)
    assert not ids(train) & ids(test)
    assert not ids(val) & ids(test)
    texts = [{normalize_text(s.transcript) for s in part} for part in (train, val, test)]
    assert not texts[0] & texts[1] and not texts[0] & texts[2] and not texts[1] & texts[2]


def test_split_dataset_stratifies_val_and_test():
    samples = balanced_samples(600)
    _, val, test = split_dataset(samples, val_size=60, test_size=60, seed=2)
    assert {sample.domain for sample in val} == set(DOMAINS)
    assert {sample.domain for sample in test} == set(DOMAINS)


def test_split_dataset_is_deterministic():
    samples = balanced_samples(100)
    first = split_dataset(samples, val_size=10, test_size=10, seed=3)
    again = split_dataset(samples, val_size=10, test_size=10, seed=3)
    assert [[s.id for s in part] for part in first] == [[s.id for s in part] for part in again]


@pytest.mark.parametrize(("val_size", "test_size"), [(0, 2), (2, 0), (5, 5), (6, 5)])
def test_split_dataset_rejects_invalid_sizes(val_size, test_size):
    with pytest.raises(ValueError):
        split_dataset(balanced_samples(10), val_size=val_size, test_size=test_size, seed=1)


def test_to_training_record_uses_exact_prompt():
    sample = make_sample(1)
    record = to_training_record(sample)
    user, assistant = record["messages"]
    expected_prompt = build_prompt(sample.meeting_date, sample.members, sample.task_types, sample.transcript)
    assert user == {"role": "user", "content": expected_prompt}
    assert assistant["role"] == "assistant"
    assert parse_output(assistant["content"]) == sample.output


def test_write_split_writes_files_and_report(tmp_path):
    samples = balanced_samples(60)
    train, val, test = split_dataset(samples, val_size=5, test_size=10, seed=1)
    write_split(train, val, test, tmp_path, rejected={"evidence-missing": 2})
    train_lines = (tmp_path / "train.jsonl").read_text(encoding="utf-8").splitlines()
    val_lines = (tmp_path / "val.jsonl").read_text(encoding="utf-8").splitlines()
    test_lines = (tmp_path / "test.jsonl").read_text(encoding="utf-8").splitlines()
    assert (len(train_lines), len(val_lines), len(test_lines)) == (45, 5, 10)
    assert "messages" in json.loads(train_lines[0])
    assert Sample(**json.loads(val_lines[0])).id == val[0].id
    assert Sample(**json.loads(test_lines[0])).id == test[0].id
    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert (report["train_count"], report["val_count"], report["test_count"]) == (45, 5, 10)
    assert report["rejected"] == {"evidence-missing": 2}
    assert sum(report["by_domain"].values()) == 60


def test_build_dataset_drops_invalid_samples_and_reports_codes(tmp_path):
    valid = [make_sample(i, DOMAINS[i % 9], GENRES[i % 5]) for i in range(40)]
    invalid = make_sample(100, evidence="Chị Hoa chốt báo cáo tháng")
    raw = tmp_path / "raw.jsonl"
    write_jsonl(raw, [s.model_dump_json() for s in valid + [invalid]] + ["{hỏng"])
    out = tmp_path / "out"
    report = build_dataset([raw], val_size=4, test_size=8, seed=1, out_dir=out)
    assert report["rejected"]["evidence-missing"] == 1
    assert report["rejected"]["parse-error"] == 1
    assert report["train_count"] + report["val_count"] + report["test_count"] == 40
    assert (report["val_count"], report["test_count"]) == (4, 8)
    saved = json.loads((out / "report.json").read_text(encoding="utf-8"))
    assert saved["rejected"]["evidence-missing"] == 1


def read_ids(path: Path) -> list[str]:
    return [json.loads(line)["id"] for line in path.read_text(encoding="utf-8").splitlines()]


def build_twice(tmp_path: Path, new_samples: list[Sample]) -> tuple[Path, Path, dict]:
    raw = tmp_path / "raw_1.jsonl"
    write_jsonl(raw, [sample.model_dump_json() for sample in balanced_samples(40)])
    first = tmp_path / "first"
    build_dataset([raw], val_size=4, test_size=8, seed=1, out_dir=first)
    more = tmp_path / "raw_2.jsonl"
    write_jsonl(more, [sample.model_dump_json() for sample in new_samples])
    second = tmp_path / "second"
    report = build_dataset(
        [raw, more],
        val_size=4,
        test_size=8,
        seed=1,
        out_dir=second,
        keep_val=first / "val.jsonl",
        keep_test=first / "test.jsonl",
    )
    return first, second, report


def test_build_dataset_keeps_val_and_test_when_samples_are_added(tmp_path):
    first, second, report = build_twice(tmp_path, [make_sample(i) for i in range(200, 230)])
    for name in ("val.jsonl", "test.jsonl"):
        assert (second / name).read_bytes() == (first / name).read_bytes()
    assert (report["train_count"], report["val_count"], report["test_count"]) == (58, 4, 8)


def test_build_dataset_drops_new_samples_similar_to_kept_val_and_test(tmp_path):
    held = balanced_samples(40)
    copies = [
        make_sample(300 + i, transcript=f"{sample.transcript} thêm") for i, sample in enumerate(held)
    ]
    _, _, report = build_twice(tmp_path, copies)
    assert report["duplicates_removed"] == 40
    assert (report["train_count"], report["val_count"], report["test_count"]) == (28, 4, 8)


def test_build_dataset_keeps_val_and_test_missing_from_raw(tmp_path):
    first, _, _ = build_twice(tmp_path, [])
    raw = tmp_path / "raw_3.jsonl"
    write_jsonl(raw, [make_sample(i).model_dump_json() for i in range(200, 205)])
    out = tmp_path / "third"
    build_dataset(
        [raw], 4, 8, 1, out, keep_val=first / "val.jsonl", keep_test=first / "test.jsonl"
    )
    assert read_ids(out / "val.jsonl") == read_ids(first / "val.jsonl")
    assert read_ids(out / "test.jsonl") == read_ids(first / "test.jsonl")


def test_build_dataset_rejects_only_one_kept_file(tmp_path):
    first, _, _ = build_twice(tmp_path, [])
    with pytest.raises(ValueError):
        build_dataset(
            [tmp_path / "raw_1.jsonl"], 4, 8, 1, tmp_path / "x", keep_val=first / "val.jsonl"
        )


def test_build_dataset_rejects_overlapping_kept_files(tmp_path):
    first, _, _ = build_twice(tmp_path, [])
    same = first / "val.jsonl"
    with pytest.raises(ValueError):
        build_dataset(
            [tmp_path / "raw_1.jsonl"], 4, 8, 1, tmp_path / "x", keep_val=same, keep_test=same
        )
