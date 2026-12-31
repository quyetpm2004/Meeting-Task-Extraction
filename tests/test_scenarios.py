import json
from collections import Counter

import pytest

from meeting_tasks.scenarios import (
    DOMAINS,
    GENRES,
    HARD_CASES,
    Scenario,
    generate_scenarios,
    write_scenario_batches,
)


def share(counter: Counter, key: str, total: int) -> float:
    return counter[key] / total


def test_constants_match_spec():
    assert len(DOMAINS) == 9
    assert len(GENRES) == 5
    assert all(genre.startswith("minutes-") for genre in GENRES)
    assert {"minutes-table", "minutes-english-mom"} <= set(GENRES)
    assert len(HARD_CASES) == 8
    assert "vague-deadline" in HARD_CASES


def test_generate_scenarios_is_deterministic():
    first = generate_scenarios(50, seed=7)
    again = generate_scenarios(50, seed=7)
    other = generate_scenarios(50, seed=8)
    assert first == again
    assert first != other


def test_generate_scenarios_distribution():
    total = 1000
    scenarios = generate_scenarios(total, seed=1)

    domains = Counter(item.domain for item in scenarios)
    for domain in DOMAINS:
        assert 0.08 <= share(domains, domain, total) <= 0.14

    genres = Counter(item.genre for item in scenarios)
    for genre in GENRES:
        assert 0.15 <= share(genres, genre, total) <= 0.25

    lengths = Counter(item.length_bucket for item in scenarios)
    assert abs(share(lengths, "short", total) - 0.30) <= 0.05
    assert abs(share(lengths, "medium", total) - 0.45) <= 0.05
    assert abs(share(lengths, "long", total) - 0.25) <= 0.05

    empty = sum(1 for item in scenarios if item.expected_task_count == 0)
    assert 0.10 <= empty / total <= 0.15

    hard = sum(1 for item in scenarios if item.hard_cases)
    assert 0.20 <= hard / total <= 0.25

    no_types = sum(1 for item in scenarios if item.task_types is None)
    assert 0.12 <= no_types / total <= 0.18


def test_empty_meetings_carry_no_hard_cases():
    scenarios = generate_scenarios(500, seed=3)
    for item in scenarios:
        if item.expected_task_count == 0:
            assert item.hard_cases == []


def test_scenario_ids_unique_and_members_unique():
    scenarios = generate_scenarios(300, seed=2)
    assert len({item.id for item in scenarios}) == 300
    for item in scenarios:
        names = [member.name for member in item.members]
        assert 3 <= len(names) <= 8
        assert len(set(names)) == len(names)


def test_task_counts_follow_length_bucket_ranges():
    ranges = {"short": (1, 4), "medium": (3, 8), "long": (6, 12)}
    scenarios = generate_scenarios(1500, seed=11)
    for bucket, (low, high) in ranges.items():
        counts = [
            item.expected_task_count
            for item in scenarios
            if item.length_bucket == bucket and item.expected_task_count > 0
        ]
        assert min(counts) == low
        assert max(counts) == high


def test_multi_task_one_person_needs_at_least_two_tasks():
    scenarios = generate_scenarios(1000, seed=9)
    flagged = [item for item in scenarios if "multi-task-one-person" in item.hard_cases]
    assert flagged
    assert all(item.expected_task_count >= 2 for item in flagged)


def test_members_have_distinct_given_names():
    for item in generate_scenarios(400, seed=6):
        given = [member.name.split()[-1] for member in item.members]
        assert len(set(given)) == len(given)


def test_scenario_values_are_valid():
    for item in generate_scenarios(200, seed=4):
        assert item.domain in DOMAINS
        assert item.genre in GENRES
        assert set(item.hard_cases) <= set(HARD_CASES)
        assert item.expected_task_count >= 0
        assert len(item.meeting_date) == 10


def test_write_scenario_batches_splits_by_batch_size(tmp_path):
    scenarios = generate_scenarios(25, seed=5)
    paths = write_scenario_batches(scenarios, tmp_path, batch_size=10)
    assert [path.name for path in paths] == [
        "batch_0001.jsonl",
        "batch_0002.jsonl",
        "batch_0003.jsonl",
    ]
    line_counts = [len(path.read_text(encoding="utf-8").splitlines()) for path in paths]
    assert line_counts == [10, 10, 5]
    first_line = paths[0].read_text(encoding="utf-8").splitlines()[0]
    assert Scenario(**json.loads(first_line)) == scenarios[0]


@pytest.mark.parametrize("count", [0, -3])
def test_generate_scenarios_rejects_nonpositive_count(count):
    with pytest.raises(ValueError):
        generate_scenarios(count, seed=1)


def test_write_scenario_batches_rejects_nonpositive_batch_size(tmp_path):
    with pytest.raises(ValueError):
        write_scenario_batches(generate_scenarios(5, seed=1), tmp_path, batch_size=0)
