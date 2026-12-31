import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from meeting_tasks.console import use_utf8_output
from meeting_tasks.export import build_export_commands


def merge_adapter(base_model: str, adapter_path: str, merged_dir: str) -> None:
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    model = AutoModelForCausalLM.from_pretrained(base_model, torch_dtype=torch.float16)
    merged = PeftModel.from_pretrained(model, adapter_path).merge_and_unload()
    merged.save_pretrained(merged_dir)
    AutoTokenizer.from_pretrained(base_model).save_pretrained(merged_dir)


def main(argv: list[str]) -> None:
    use_utf8_output()
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-model", default="Qwen/Qwen3-4B")
    parser.add_argument("--adapter", required=True)
    parser.add_argument("--merged-dir", default="outputs/merged")
    parser.add_argument("--llama-cpp-dir", required=True)
    parser.add_argument("--f16", default="outputs/model-f16.gguf")
    parser.add_argument("--q4", default="outputs/model-q4_k_m.gguf")
    args = parser.parse_args(argv)

    merge_adapter(args.base_model, args.adapter, args.merged_dir)
    print(f"Đã gộp adapter vào {args.merged_dir}")
    print("Chạy lần lượt hai lệnh sau để chuyển sang GGUF và nén Q4_K_M:")
    for command in build_export_commands(args.merged_dir, args.f16, args.q4, args.llama_cpp_dir):
        print(subprocess.list2cmdline(command))


if __name__ == "__main__":
    main(sys.argv[1:])
