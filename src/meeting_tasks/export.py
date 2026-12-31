from pathlib import Path


def build_export_commands(
    merged_dir: str, outfile_f16: str, outfile_q4: str, llama_cpp_dir: str
) -> list[list[str]]:
    root = Path(llama_cpp_dir)
    convert = [
        "python",
        str(root / "convert_hf_to_gguf.py"),
        merged_dir,
        "--outfile",
        outfile_f16,
        "--outtype",
        "f16",
    ]
    quantize = [str(root / "llama-quantize"), outfile_f16, outfile_q4, "Q4_K_M"]
    return [convert, quantize]
