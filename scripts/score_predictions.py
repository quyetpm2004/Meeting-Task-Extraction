import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from meeting_tasks.console import use_utf8_output
from meeting_tasks.metrics import aggregate, score_sample
from meeting_tasks.schema import Sample


def load_predictions(paths: list[Path]) -> dict[str, str]:
    predictions: dict[str, str] = {}
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                predictions[row["id"]] = row["output"]
    return predictions


def main(argv: list[str]) -> None:
    use_utf8_output()
    parser = argparse.ArgumentParser()
    parser.add_argument("--eval-file", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, nargs="+", required=True)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--recompute-due", action="store_true")
    args = parser.parse_args(argv)

    samples = [
        Sample.model_validate_json(line)
        for line in args.eval_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    predictions = load_predictions(args.predictions)
    missing = [sample.id for sample in samples if sample.id not in predictions]
    if missing:
        raise SystemExit(f"Thiếu câu trả lời cho {len(missing)} mẫu: {', '.join(missing[:5])}")

    print(f"Số mẫu đã chấm: {len(samples)}/{len(samples)} ({args.eval_file})")
    scores = [score_sample(predictions[s.id], s, args.recompute_due) for s in samples]
    metrics = aggregate(scores, samples)
    text = json.dumps(metrics, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main(sys.argv[1:])
