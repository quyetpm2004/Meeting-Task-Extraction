import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from meeting_tasks.console import use_utf8_output
from meeting_tasks.scenarios import generate_scenarios, write_scenario_batches


def main(argv: list[str]) -> None:
    use_utf8_output()
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=20)
    parser.add_argument("--out", type=Path, default=Path("data/scenarios"))
    args = parser.parse_args(argv)

    scenarios = generate_scenarios(args.count, args.seed)
    paths = write_scenario_batches(scenarios, args.out, args.batch_size)
    print(f"Đã ghi {len(scenarios)} kịch bản vào {len(paths)} file trong {args.out}")


if __name__ == "__main__":
    main(sys.argv[1:])
