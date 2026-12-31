import argparse
import json
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from meeting_tasks.console import use_utf8_output
from meeting_tasks.inference import chat_via_server
from meeting_tasks.metrics import aggregate, score_sample
from meeting_tasks.prompt import build_prompt
from meeting_tasks.schema import Sample


def load_eval(path: Path, limit: int | None) -> list[Sample]:
    samples = [
        Sample.model_validate_json(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return samples[:limit] if limit else samples


def server_generator(server_url: str, max_new_tokens: int) -> Callable[[str], str]:
    def generate(prompt: str) -> str:
        return chat_via_server(server_url, prompt, max_tokens=max_new_tokens).text

    return generate


def local_generator(base_model: str, adapter_path: str | None, max_new_tokens: int) -> Callable[[str], str]:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    tokenizer = AutoTokenizer.from_pretrained(base_model)
    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.float16,
    )
    model = AutoModelForCausalLM.from_pretrained(
        base_model, quantization_config=quantization, device_map={"": 0}
    )
    if adapter_path:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, adapter_path)
    model.eval()

    def generate(prompt: str) -> str:
        text = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        inputs = tokenizer(text, return_tensors="pt").to(model.device)
        with torch.no_grad():
            output = model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=False)
        return tokenizer.decode(output[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True)

    return generate


def main(argv: list[str]) -> None:
    use_utf8_output()
    parser = argparse.ArgumentParser()
    parser.add_argument("--eval-file", type=Path, required=True)
    parser.add_argument("--server-url")
    parser.add_argument("--model-path")
    parser.add_argument("--base-model", default="Qwen/Qwen3-4B")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs/eval"))
    parser.add_argument("--max-new-tokens", type=int, default=2048)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--recompute-due", action="store_true")
    args = parser.parse_args(argv)

    if bool(args.server_url) == bool(args.model_path):
        parser.error("Chọn đúng một trong --server-url hoặc --model-path")

    samples = load_eval(args.eval_file, args.limit)
    if args.server_url:
        generate = server_generator(args.server_url, args.max_new_tokens)
    else:
        generate = local_generator(args.base_model, args.model_path, args.max_new_tokens)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    scores = []
    with (args.out_dir / "predictions.jsonl").open("w", encoding="utf-8") as handle:
        for index, sample in enumerate(samples, start=1):
            prompt = build_prompt(sample.meeting_date, sample.members, sample.task_types, sample.transcript)
            raw = generate(prompt)
            scores.append(score_sample(raw, sample, args.recompute_due))
            handle.write(json.dumps({"id": sample.id, "output": raw}, ensure_ascii=False) + "\n")
            print(f"[{index}/{len(samples)}] {sample.id}", flush=True)

    metrics = aggregate(scores, samples)
    (args.out_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
