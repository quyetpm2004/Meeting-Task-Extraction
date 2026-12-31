import pytest

from meeting_tasks.benchmark import server_memory_mb, summarize_timings


def test_summarize_timings_computes_mean_and_percentiles():
    result = summarize_timings([10, 20, 30, 40], [50, 100, 150, 200])
    assert result["tokens_per_second_mean"] == 5.0
    assert result["latency_p50_s"] == 25.0
    assert result["latency_p95_s"] == pytest.approx(38.5)


def test_summarize_timings_weights_by_total_time():
    result = summarize_timings([1, 9], [10, 10])
    assert result["tokens_per_second_mean"] == 2.0


def test_summarize_timings_single_request():
    result = summarize_timings([4], [20])
    assert result["latency_p50_s"] == result["latency_p95_s"] == 4
    assert result["tokens_per_second_mean"] == 5.0


def test_summarize_timings_rejects_empty_input():
    with pytest.raises(ValueError):
        summarize_timings([], [])


def test_summarize_timings_rejects_zero_duration():
    with pytest.raises(ValueError):
        summarize_timings([0, 5], [10, 10])


def test_summarize_timings_rejects_length_mismatch():
    with pytest.raises(ValueError):
        summarize_timings([1, 2], [10])


def test_server_memory_mb_returns_none_when_process_missing():
    assert server_memory_mb("tiến-trình-không-tồn-tại-xyz") is None
