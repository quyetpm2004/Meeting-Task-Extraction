import pytest

from meeting_tasks.training_config import (
    TrainConfig,
    compute_eval_steps,
    compute_warmup_steps,
    parse_args,
    render_prompt_completion,
    to_messages,
)
from meeting_tasks.dataset import to_training_record
from meeting_tasks.schema import ExtractionOut, Member, Sample

REQUIRED = ["--train-file", "data/processed/train.jsonl", "--output-dir", "outputs/run1"]


class FakeTokenizer:
    eos_token = "<|im_end|>"

    def __init__(self):
        self.calls = []

    def apply_chat_template(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        return "PROMPT_WITH_EMPTY_THINK"


def test_parse_args_defaults():
    config = parse_args(REQUIRED)
    assert isinstance(config, TrainConfig)
    assert config.model == "Qwen/Qwen3-4B"
    assert config.max_seq_length == 4096
    assert config.epochs == 2.0
    assert config.learning_rate == 2e-4
    assert config.per_device_batch_size == 1
    assert config.grad_accum == 16
    assert config.lora_r == 16
    assert config.lora_alpha == 32
    assert config.lora_dropout == 0.05
    assert config.seed == 42
    assert config.dry_run is False
    assert config.val_file is None


def test_parse_args_overrides():
    config = parse_args(REQUIRED + ["--model", "Qwen/Qwen3-1.7B", "--epochs", "3", "--dry-run"])
    assert config.model == "Qwen/Qwen3-1.7B"
    assert config.epochs == 3.0
    assert config.dry_run is True
    assert config.train_file == "data/processed/train.jsonl"
    assert config.output_dir == "outputs/run1"


def test_parse_args_accepts_val_file():
    config = parse_args(REQUIRED + ["--val-file", "data/processed/val.jsonl"])
    assert config.val_file == "data/processed/val.jsonl"


@pytest.mark.parametrize("missing", [["--train-file", "a.jsonl"], ["--output-dir", "out"], []])
def test_parse_args_requires_train_file_and_output_dir(missing):
    with pytest.raises(SystemExit):
        parse_args(missing)


@pytest.mark.parametrize("epochs", ["0", "-1"])
def test_parse_args_rejects_nonpositive_epochs(epochs):
    with pytest.raises(SystemExit):
        parse_args(REQUIRED + ["--epochs", epochs])


def test_render_prompt_completion_disables_thinking_and_masks_prompt():
    tokenizer = FakeTokenizer()
    messages = [
        {"role": "user", "content": "câu hỏi"},
        {"role": "assistant", "content": '{"tasks": []}'},
    ]
    result = render_prompt_completion(tokenizer, messages)
    assert result == {
        "prompt": "PROMPT_WITH_EMPTY_THINK",
        "completion": '{"tasks": []}<|im_end|>',
    }
    sent_messages, kwargs = tokenizer.calls[0]
    assert sent_messages == [{"role": "user", "content": "câu hỏi"}]
    assert kwargs == {
        "tokenize": False,
        "add_generation_prompt": True,
        "enable_thinking": False,
    }


def test_render_prompt_completion_requires_user_then_assistant():
    with pytest.raises(ValueError):
        render_prompt_completion(FakeTokenizer(), [{"role": "user", "content": "x"}])


def test_compute_warmup_steps_uses_three_percent_of_total_steps():
    config = parse_args(REQUIRED)
    assert compute_warmup_steps(480, config) == 2
    assert compute_warmup_steps(5000, config) == 19


def test_compute_warmup_steps_is_at_least_one():
    config = parse_args(REQUIRED + ["--epochs", "1"])
    assert compute_warmup_steps(1, config) == 1


def make_sample() -> Sample:
    return Sample(
        id="s1",
        domain="it",
        genre="minutes-bullets",
        length_bucket="short",
        hard_cases=[],
        meeting_date="2026-11-26",
        members=[Member(name="Nguyễn Văn Nam", role="backend_dev")],
        task_types=None,
        transcript="Không có việc gì mới.",
        output=ExtractionOut(tasks=[]),
    )


def test_to_messages_keeps_training_record():
    record = to_training_record(make_sample())
    assert to_messages(record) == record["messages"]


def test_to_messages_converts_full_sample():
    sample = make_sample()
    assert to_messages(sample.model_dump(mode="json")) == to_training_record(sample)["messages"]


def test_compute_eval_steps_spreads_five_evaluations():
    config = parse_args(REQUIRED)
    assert compute_eval_steps(400, config) == 10
    assert compute_eval_steps(5000, config) == 125


def test_compute_eval_steps_is_at_least_one():
    config = parse_args(REQUIRED + ["--epochs", "1"])
    assert compute_eval_steps(16, config) == 1
