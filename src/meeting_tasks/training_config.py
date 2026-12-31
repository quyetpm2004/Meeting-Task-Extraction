import argparse
import math

from pydantic import BaseModel

from meeting_tasks.dataset import to_training_record
from meeting_tasks.schema import Sample


class TrainConfig(BaseModel):
    model: str = "Qwen/Qwen3-4B"
    train_file: str
    val_file: str | None = None
    output_dir: str
    max_seq_length: int = 4096
    epochs: float = 2.0
    learning_rate: float = 2e-4
    per_device_batch_size: int = 1
    grad_accum: int = 16
    lora_r: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    seed: int = 42
    dry_run: bool = False


def parse_args(argv: list[str]) -> TrainConfig:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="Qwen/Qwen3-4B")
    parser.add_argument("--train-file", required=True)
    parser.add_argument("--val-file", default=None)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--max-seq-length", type=int, default=4096)
    parser.add_argument("--epochs", type=float, default=2.0)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--per-device-batch-size", type=int, default=1)
    parser.add_argument("--grad-accum", type=int, default=16)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--lora-alpha", type=int, default=32)
    parser.add_argument("--lora-dropout", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    if args.epochs <= 0:
        parser.error("--epochs phải lớn hơn 0")
    for name in ("max_seq_length", "per_device_batch_size", "grad_accum", "lora_r", "lora_alpha"):
        if getattr(args, name) <= 0:
            parser.error(f"--{name.replace('_', '-')} phải lớn hơn 0")

    return TrainConfig(**vars(args))


def compute_total_steps(num_rows: int, config: TrainConfig) -> int:
    steps_per_epoch = math.ceil(num_rows / (config.per_device_batch_size * config.grad_accum))
    return math.ceil(steps_per_epoch * config.epochs)


def compute_warmup_steps(num_rows: int, config: TrainConfig, ratio: float = 0.03) -> int:
    return max(1, round(compute_total_steps(num_rows, config) * ratio))


def compute_eval_steps(num_rows: int, config: TrainConfig, evaluations: int = 5) -> int:
    return max(1, compute_total_steps(num_rows, config) // evaluations)


def to_messages(record: dict) -> list[dict[str, str]]:
    if "messages" in record:
        return record["messages"]
    return to_training_record(Sample.model_validate(record))["messages"]


def render_prompt_completion(tokenizer, messages: list[dict[str, str]]) -> dict[str, str]:
    if len(messages) != 2 or messages[0]["role"] != "user" or messages[1]["role"] != "assistant":
        raise ValueError("messages phải gồm đúng một lượt user rồi assistant")
    prompt = tokenizer.apply_chat_template(
        [messages[0]],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    return {"prompt": prompt, "completion": messages[1]["content"] + tokenizer.eos_token}
