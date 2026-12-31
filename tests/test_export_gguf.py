from meeting_tasks.export import build_export_commands


def test_build_export_commands_returns_convert_then_quantize():
    commands = build_export_commands(
        merged_dir="outputs/merged",
        outfile_f16="outputs/model-f16.gguf",
        outfile_q4="outputs/model-q4.gguf",
        llama_cpp_dir="tools/llama.cpp",
    )
    assert len(commands) == 2

    convert, quantize = commands
    assert convert[0] == "python"
    assert convert[1].replace("\\", "/") == "tools/llama.cpp/convert_hf_to_gguf.py"
    assert convert[2] == "outputs/merged"
    assert convert[convert.index("--outfile") + 1] == "outputs/model-f16.gguf"
    assert convert[convert.index("--outtype") + 1] == "f16"

    assert quantize[0].replace("\\", "/") == "tools/llama.cpp/llama-quantize"
    assert quantize[1:] == ["outputs/model-f16.gguf", "outputs/model-q4.gguf", "Q4_K_M"]
