import random
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from meeting_tasks.schema import Member

DOMAINS = [
    "it",
    "sales",
    "marketing",
    "hr",
    "finance",
    "operations",
    "admin",
    "legal",
    "customer-support",
]

GENRES = [
    "minutes-narrative",
    "minutes-table",
    "minutes-bullets",
    "minutes-english-mom",
    "minutes-speaker-log",
]

HARD_CASES = [
    "no-assignee",
    "vague-deadline",
    "multi-task-one-person",
    "changed-mind",
    "relative-date",
    "nickname",
    "typos-mixed-english",
    "assignee-not-in-list",
]

LENGTH_WEIGHTS = {"short": 0.30, "medium": 0.45, "long": 0.25}
TASK_COUNT_RANGES = {"short": (1, 4), "medium": (3, 8), "long": (6, 12)}
EMPTY_SHARE = 0.12
HARD_SHARE = 0.22
NO_TASK_TYPES_SHARE = 0.15

TASK_TYPE_KEYS = ["feature", "bug", "research", "design", "support", "report", "meeting"]

ROLES = {
    "it": ["backend_dev", "frontend_dev", "tester", "devops", "pm"],
    "sales": ["sales_manager", "sales_rep", "account_manager", "sales_support"],
    "marketing": ["marketing_lead", "content_writer", "designer", "seo_specialist"],
    "hr": ["hr_manager", "recruiter", "hr_specialist", "trainer"],
    "finance": ["accountant", "finance_manager", "auditor", "treasurer"],
    "operations": ["ops_manager", "supervisor", "logistics", "quality_control"],
    "admin": ["office_manager", "secretary", "receptionist", "procurement"],
    "legal": ["legal_counsel", "compliance_officer", "paralegal"],
    "customer-support": ["support_lead", "support_agent", "qa_support", "trainer"],
}

FAMILY_NAMES = [
    "Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ",
    "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý", "Đinh", "Mai",
]
MIDDLE_NAMES = [
    "Văn", "Thị", "Minh", "Hoàng", "Thu", "Quốc", "Ngọc", "Đức", "Anh",
    "Thanh", "Hữu", "Thùy", "Gia", "Bảo", "Kim", "Xuân",
]
GIVEN_NAMES = [
    "Nam", "Lan", "Hoa", "Tuấn", "Hà", "Linh", "Dũng", "Mai", "Sơn", "Trang",
    "Khoa", "Phương", "Hùng", "Yến", "Long", "Thảo", "Bình", "Hạnh", "Cường",
    "Vy", "Quân", "Nhung", "Phúc", "Oanh", "Tâm", "Giang", "Huy", "Ly", "Đạt",
]


class Scenario(BaseModel):
    id: str
    domain: str
    genre: str
    length_bucket: Literal["short", "medium", "long"]
    hard_cases: list[str]
    meeting_date: str
    members: list[Member]
    task_types: list[str] | None
    expected_task_count: int


def allocate(count: int, weights: dict[str, float], rng: random.Random) -> list[str]:
    exact = {key: count * weight for key, weight in weights.items()}
    base = {key: int(value) for key, value in exact.items()}
    remainder = count - sum(base.values())
    by_fraction = sorted(exact, key=lambda key: exact[key] - base[key], reverse=True)
    for key in by_fraction[:remainder]:
        base[key] += 1
    labels = [key for key, amount in base.items() for _ in range(amount)]
    rng.shuffle(labels)
    return labels


def make_members(domain: str, rng: random.Random) -> list[Member]:
    size = rng.randint(3, 8)
    given_names = rng.sample(GIVEN_NAMES, size)
    names = sorted(
        f"{rng.choice(FAMILY_NAMES)} {rng.choice(MIDDLE_NAMES)} {given}"
        for given in given_names
    )
    roles = ROLES[domain]
    return [Member(name=name, role=rng.choice(roles)) for name in names]


def random_meeting_date(rng: random.Random) -> str:
    start = date(2026, 1, 1)
    return (start + timedelta(days=rng.randint(0, 729))).isoformat()


def generate_scenarios(count: int, seed: int) -> list[Scenario]:
    if count <= 0:
        raise ValueError("count phải lớn hơn 0")
    rng = random.Random(seed)

    domains = allocate(count, {key: 1 / len(DOMAINS) for key in DOMAINS}, rng)
    genres = allocate(count, {key: 1 / len(GENRES) for key in GENRES}, rng)
    lengths = allocate(count, LENGTH_WEIGHTS, rng)
    empty_flags = allocate(count, {"empty": EMPTY_SHARE, "full": 1 - EMPTY_SHARE}, rng)
    type_flags = allocate(
        count, {"none": NO_TASK_TYPES_SHARE, "some": 1 - NO_TASK_TYPES_SHARE}, rng
    )

    eligible = [index for index, flag in enumerate(empty_flags) if flag == "full"]
    hard_total = min(round(count * HARD_SHARE), len(eligible))
    hard_indexes = set(rng.sample(eligible, hard_total))

    scenarios: list[Scenario] = []
    for index in range(count):
        length = lengths[index]
        if empty_flags[index] == "empty":
            task_count = 0
        else:
            low, high = TASK_COUNT_RANGES[length]
            task_count = rng.randint(low, high)
        hard_cases = (
            sorted(rng.sample(HARD_CASES, rng.randint(1, 2)))
            if index in hard_indexes
            else []
        )
        if "multi-task-one-person" in hard_cases:
            task_count = max(task_count, 2)
        task_types = (
            None
            if type_flags[index] == "none"
            else sorted(rng.sample(TASK_TYPE_KEYS, rng.randint(3, 5)))
        )
        scenarios.append(
            Scenario(
                id=f"sc-{seed}-{index:05d}",
                domain=domains[index],
                genre=genres[index],
                length_bucket=length,
                hard_cases=hard_cases,
                meeting_date=random_meeting_date(rng),
                members=make_members(domains[index], rng),
                task_types=task_types,
                expected_task_count=task_count,
            )
        )
    return scenarios


def write_scenario_batches(
    scenarios: list[Scenario], out_dir: Path, batch_size: int
) -> list[Path]:
    if batch_size <= 0:
        raise ValueError("batch_size phải lớn hơn 0")
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for batch_index, start in enumerate(range(0, len(scenarios), batch_size), start=1):
        path = out_dir / f"batch_{batch_index:04d}.jsonl"
        lines = [
            scenario.model_dump_json()
            for scenario in scenarios[start : start + batch_size]
        ]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        paths.append(path)
    return paths
