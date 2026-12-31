import psutil


def percentile(sorted_values: list[float], fraction: float) -> float:
    position = fraction * (len(sorted_values) - 1)
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (position - lower)


def summarize_timings(durations_s: list[float], completion_tokens: list[int]) -> dict:
    if not durations_s:
        raise ValueError("Cần ít nhất một lần đo")
    if len(durations_s) != len(completion_tokens):
        raise ValueError("Số thời gian và số token phải bằng nhau")
    if any(duration <= 0 for duration in durations_s):
        raise ValueError("Thời gian đo phải lớn hơn 0")

    ordered = sorted(durations_s)
    return {
        "tokens_per_second_mean": sum(completion_tokens) / sum(durations_s),
        "latency_p50_s": percentile(ordered, 0.5),
        "latency_p95_s": percentile(ordered, 0.95),
    }


def server_memory_mb(process_name: str = "llama-server") -> float | None:
    total = 0
    found = False
    for process in psutil.process_iter(["name", "memory_info"]):
        name = (process.info["name"] or "").lower()
        if process_name.lower() in name and process.info["memory_info"] is not None:
            total += process.info["memory_info"].rss
            found = True
    return total / (1024 * 1024) if found else None
