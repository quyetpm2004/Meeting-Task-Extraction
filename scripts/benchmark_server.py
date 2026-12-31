import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from meeting_tasks.benchmark import server_memory_mb, summarize_timings
from meeting_tasks.console import use_utf8_output
from meeting_tasks.inference import chat_via_server
from meeting_tasks.prompt import build_prompt
from meeting_tasks.schema import Sample


def main(argv: list[str]) -> None:
    use_utf8_output()
    parser = argparse.ArgumentParser()
    parser.add_argument("--server-url", default="http://127.0.0.1:8080")
    parser.add_argument("--eval-file", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--max-new-tokens", type=int, default=2048)
    parser.add_argument("--process-name", default="llama-server")
    args = parser.parse_args(argv)

    lines = [line for line in args.eval_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    samples = [Sample.model_validate_json(line) for line in lines[: args.limit]]

    durations: list[float] = []
    tokens: list[int] = []
    for index, sample in enumerate(samples, start=1):
        prompt = build_prompt(sample.meeting_date, sample.members, sample.task_types, sample.transcript)
        result = chat_via_server(args.server_url, prompt, max_tokens=args.max_new_tokens)
        durations.append(result.seconds)
        tokens.append(result.completion_tokens)
        print(f"[{index}/{len(samples)}] {result.seconds:.1f}s, {result.completion_tokens} token", flush=True)

    summary = summarize_timings(durations, tokens)
    memory = server_memory_mb(args.process_name)
    summary["server_rss_mb"] = memory
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if memory is None:
        print(f"Không thấy tiến trình {args.process_name}, hãy xem RAM trong Task Manager.")


if __name__ == "__main__":
    main(sys.argv[1:])
