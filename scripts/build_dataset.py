import argparse
import glob
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from meeting_tasks.console import use_utf8_output
from meeting_tasks.dataset import build_dataset


def main(argv: list[str]) -> None:
    use_utf8_output()
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True)
    parser.add_argument("--val-size", type=int, default=50)
    parser.add_argument("--test-size", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=Path("data/processed"))
    parser.add_argument("--keep-val", type=Path)
    parser.add_argument("--keep-test", type=Path)
    args = parser.parse_args(argv)
    if (args.keep_val is None) != (args.keep_test is None):
        parser.error("Phải truyền cả --keep-val và --keep-test")

    paths = [Path(item) for item in sorted(glob.glob(args.raw))]
    if not paths:
        raise SystemExit(f"Không tìm thấy file nào khớp {args.raw}")

    report = build_dataset(
        paths,
        args.val_size,
        args.test_size,
        args.seed,
        args.out,
        keep_val=args.keep_val,
        keep_test=args.keep_test,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
