import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from pydantic import ValidationError

from meeting_tasks.prompt import build_prompt, to_chat_messages
from meeting_tasks.schema import Sample
from meeting_tasks.text_norm import normalize_text
from meeting_tasks.validate import validate_sample

SHINGLE_SIZE = 5


def load_raw(paths: list[Path]) -> tuple[list[Sample], list[tuple[str, list[str]]]]:
    samples: list[Sample] = []
    errors: list[tuple[str, list[str]]] = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        for line_number, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                samples.append(Sample.model_validate_json(line))
            except (ValidationError, json.JSONDecodeError) as error:
                errors.append((f"{path.name}:{line_number}", [str(error)]))
    return samples, errors


def shingles(transcript: str) -> set[tuple[str, ...]]:
    words = normalize_text(transcript).split()
    if len(words) < SHINGLE_SIZE:
        return {tuple(words)}
    return {tuple(words[i : i + SHINGLE_SIZE]) for i in range(len(words) - SHINGLE_SIZE + 1)}


def dedupe(samples: list[Sample], threshold: float = 0.85) -> list[Sample]:
    kept: list[Sample] = []
    kept_shingles: list[set[tuple[str, ...]]] = []
    index: dict[tuple[str, ...], list[int]] = defaultdict(list)

    for sample in samples:
        current = shingles(sample.transcript)
        shared: Counter[int] = Counter()
        for shingle in current:
            shared.update(index.get(shingle, []))
        is_duplicate = any(
            count / (len(current) + len(kept_shingles[position]) - count) >= threshold
            for position, count in shared.items()
        )
        if is_duplicate:
            continue
        position = len(kept)
        kept.append(sample)
        kept_shingles.append(current)
        for shingle in current:
            index[shingle].append(position)
    return kept


def allocate_quotas(sizes: dict[tuple[str, str], int], total: int) -> dict[tuple[str, str], int]:
    population = sum(sizes.values())
    exact = {key: total * size / population for key, size in sizes.items()}
    quotas = {key: min(int(value), sizes[key]) for key, value in exact.items()}
    order = sorted(exact, key=lambda key: (-(exact[key] - int(exact[key])), key))
    while sum(quotas.values()) < total:
        progressed = False
        for key in order:
            if sum(quotas.values()) >= total:
                break
            if quotas[key] < sizes[key]:
                quotas[key] += 1
                progressed = True
        if not progressed:
            break
    return quotas


def take_stratified(
    strata: dict[tuple[str, str], list[Sample]], size: int
) -> tuple[list[Sample], dict[tuple[str, str], list[Sample]]]:
    quotas = allocate_quotas({key: len(items) for key, items in strata.items()}, size)
    taken = [sample for key, items in strata.items() for sample in items[: quotas[key]]]
    rest = {key: items[quotas[key] :] for key, items in strata.items()}
    return taken, rest


def split_dataset(
    samples: list[Sample], val_size: int, test_size: int, seed: int
) -> tuple[list[Sample], list[Sample], list[Sample]]:
    unique: list[Sample] = []
    seen: set[str] = set()
    for sample in samples:
        key = normalize_text(sample.transcript)
        if key not in seen:
            seen.add(key)
            unique.append(sample)

    if val_size <= 0 or test_size <= 0 or val_size + test_size >= len(unique):
        raise ValueError("val_size và test_size phải lớn hơn 0 và tổng nhỏ hơn số mẫu")

    rng = random.Random(seed)
    strata: dict[tuple[str, str], list[Sample]] = defaultdict(list)
    for sample in unique:
        strata[(sample.domain, sample.genre)].append(sample)
    for key in sorted(strata):
        rng.shuffle(strata[key])

    test_picked, remaining = take_stratified(strata, test_size)
    val_picked, _ = take_stratified(remaining, val_size)
    test_ids = {sample.id for sample in test_picked}
    val_ids = {sample.id for sample in val_picked}
    train = [s for s in unique if s.id not in test_ids and s.id not in val_ids]
    val = [s for s in unique if s.id in val_ids]
    test = [s for s in unique if s.id in test_ids]
    return train, val, test


def load_samples(path: Path) -> list[Sample]:
    return [
        Sample.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def split_with_kept(
    samples: list[Sample], val: list[Sample], test: list[Sample]
) -> tuple[list[Sample], int]:
    val_ids = {sample.id for sample in val}
    test_ids = {sample.id for sample in test}
    if val_ids & test_ids:
        raise ValueError("Tập val và test giữ lại không được trùng id")
    kept_ids = val_ids | test_ids
    others = [sample for sample in samples if sample.id not in kept_ids]
    unique = dedupe(val + test + others)
    train = [sample for sample in unique if sample.id not in kept_ids]
    return train, len(others) - len(train)


def to_training_record(sample: Sample) -> dict:
    prompt = build_prompt(
        sample.meeting_date, sample.members, sample.task_types, sample.transcript
    )
    return {"messages": to_chat_messages(prompt, sample.output.model_dump_json())}


def write_jsonl(path: Path, lines: list[str]) -> None:
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")


def write_split(
    train: list[Sample],
    val: list[Sample],
    test: list[Sample],
    out_dir: Path,
    rejected: dict[str, int] | None = None,
    extra: dict | None = None,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    write_jsonl(
        out_dir / "train.jsonl",
        [json.dumps(to_training_record(sample), ensure_ascii=False) for sample in train],
    )
    write_jsonl(out_dir / "val.jsonl", [sample.model_dump_json() for sample in val])
    write_jsonl(out_dir / "test.jsonl", [sample.model_dump_json() for sample in test])

    everything = train + val + test
    report = {
        "train_count": len(train),
        "val_count": len(val),
        "test_count": len(test),
        "rejected": dict(rejected or {}),
        "by_domain": dict(Counter(sample.domain for sample in everything)),
        "by_genre": dict(Counter(sample.genre for sample in everything)),
        "by_length": dict(Counter(sample.length_bucket for sample in everything)),
        "by_hard_case": dict(
            Counter(case for sample in everything for case in sample.hard_cases)
        ),
        "empty_meetings": sum(1 for sample in everything if not sample.output.tasks),
    }
    report.update(extra or {})
    (out_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


def build_dataset(
    raw_paths: list[Path],
    val_size: int,
    test_size: int,
    seed: int,
    out_dir: Path,
    keep_val: Path | None = None,
    keep_test: Path | None = None,
) -> dict:
    if (keep_val is None) != (keep_test is None):
        raise ValueError("Phải truyền cả tập val và tập test cần giữ lại")

    samples, parse_errors = load_raw(raw_paths)
    rejected: Counter[str] = Counter()
    rejected["parse-error"] += len(parse_errors)

    valid: list[Sample] = []
    for sample in samples:
        codes = {error.split(":")[0] for error in validate_sample(sample)}
        if codes:
            rejected.update(codes)
        else:
            valid.append(sample)

    if keep_val is not None and keep_test is not None:
        val, test = load_samples(keep_val), load_samples(keep_test)
        train, duplicates = split_with_kept(valid, val, test)
    else:
        unique = dedupe(valid)
        duplicates = len(valid) - len(unique)
        train, val, test = split_dataset(unique, val_size, test_size, seed)
    extra = {"duplicates_removed": duplicates, "loaded": len(samples)}
    return write_split(
        train, val, test, out_dir, rejected={k: v for k, v in rejected.items() if v}, extra=extra
    )
