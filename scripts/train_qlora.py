import json
import os
import sys
from pathlib import Path

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "0")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from meeting_tasks.console import use_utf8_output
from meeting_tasks.training_config import (
    TrainConfig,
    compute_eval_steps,
    compute_warmup_steps,
    parse_args,
    render_prompt_completion,
    to_messages,
)

LORA_TARGET_MODULES = [
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
]


def load_rows(path: str, tokenizer) -> list[dict[str, str]]:
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(render_prompt_completion(tokenizer, to_messages(json.loads(line))))
    return rows


def has_checkpoint(output_dir: str) -> bool:
    return any(Path(output_dir).glob("checkpoint-*"))


def run_dry(config: TrainConfig) -> None:
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(config.model)
    rows = load_rows(config.train_file, tokenizer)
    if config.val_file:
        rows += load_rows(config.val_file, tokenizer)
    lengths = sorted(
        len(tokenizer(row["prompt"] + row["completion"])["input_ids"]) for row in rows
    )
    over_limit = sum(1 for length in lengths if length > config.max_seq_length)
    print(f"Số mẫu: {len(rows)}")
    print(f"Độ dài token lớn nhất: {lengths[-1] if lengths else 0}")
    print(f"Độ dài token p95: {lengths[int(len(lengths) * 0.95) - 1] if lengths else 0}")
    print(f"Số mẫu vượt {config.max_seq_length} token: {over_limit}")
    if rows:
        print("--- Mẫu đầu tiên ---")
        print(rows[0]["prompt"] + rows[0]["completion"])


def run_training(config: TrainConfig) -> None:
    import torch
    from datasets import Dataset
    from peft import LoraConfig
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from trl import SFTConfig, SFTTrainer

    tokenizer = AutoTokenizer.from_pretrained(config.model)
    dataset = Dataset.from_list(load_rows(config.train_file, tokenizer))
    val_dataset = (
        Dataset.from_list(load_rows(config.val_file, tokenizer)) if config.val_file else None
    )
    eval_steps = compute_eval_steps(len(dataset), config)
    eval_args = (
        {
            "eval_strategy": "steps",
            "eval_steps": eval_steps,
            "save_steps": eval_steps,
            "per_device_eval_batch_size": 1,
            "load_best_model_at_end": True,
            "metric_for_best_model": "eval_loss",
            "greater_is_better": False,
        }
        if val_dataset is not None
        else {"save_steps": 100}
    )

    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.float16,
    )
    model = AutoModelForCausalLM.from_pretrained(
        config.model,
        quantization_config=quantization,
        device_map={"": 0},
        torch_dtype=torch.float16,
    )

    lora = LoraConfig(
        r=config.lora_r,
        lora_alpha=config.lora_alpha,
        lora_dropout=config.lora_dropout,
        target_modules=LORA_TARGET_MODULES,
        task_type="CAUSAL_LM",
    )
    sft_config = SFTConfig(
        output_dir=config.output_dir,
        num_train_epochs=config.epochs,
        per_device_train_batch_size=config.per_device_batch_size,
        gradient_accumulation_steps=config.grad_accum,
        learning_rate=config.learning_rate,
        lr_scheduler_type="cosine",
        warmup_steps=compute_warmup_steps(len(dataset), config),
        logging_steps=10,
        save_total_limit=3,
        fp16=True,
        gradient_checkpointing=True,
        max_length=config.max_seq_length,
        completion_only_loss=True,
        seed=config.seed,
        report_to="none",
        **eval_args,
    )
    trainer = SFTTrainer(
        model=model,
        args=sft_config,
        train_dataset=dataset,
        eval_dataset=val_dataset,
        processing_class=tokenizer,
        peft_config=lora,
    )
    trainer.train(resume_from_checkpoint=True if has_checkpoint(config.output_dir) else None)

    adapter_dir = str(Path(config.output_dir) / "adapter")
    trainer.save_model(adapter_dir)
    tokenizer.save_pretrained(adapter_dir)
    print(f"Đã lưu adapter vào {adapter_dir}")


def main(argv: list[str]) -> None:
    use_utf8_output()
    config = parse_args(argv)
    if config.dry_run:
        run_dry(config)
    else:
        run_training(config)


if __name__ == "__main__":
    main(sys.argv[1:])
