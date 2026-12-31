from datetime import date

import pytest

from meeting_tasks.dates import resolve_relative_date

THURSDAY = date(2026, 11, 26)


@pytest.mark.parametrize(
    "phrase,expected",
    [
        ("hôm nay", date(2026, 11, 26)),
        ("ngày mai", date(2026, 11, 27)),
        ("ngày kia", date(2026, 11, 28)),
        ("thứ Sáu tuần sau", date(2026, 12, 4)),
        ("thứ Sáu tuần này", date(2026, 11, 27)),
        ("thứ Sáu", date(2026, 11, 27)),
        ("thứ Năm", date(2026, 12, 3)),
        ("chủ nhật", date(2026, 11, 29)),
        ("cuối tuần này", date(2026, 11, 29)),
        ("cuối tháng", date(2026, 11, 30)),
        ("cuối tháng sau", date(2026, 12, 31)),
        ("đầu tháng sau", date(2026, 12, 1)),
        ("trước 15/12", date(2026, 12, 15)),
        ("ngày 15/12", date(2026, 12, 15)),
        ("trước 10/11", date(2027, 11, 10)),
        ("20/12/2026", date(2026, 12, 20)),
        ("trong 3 ngày", date(2026, 11, 29)),
        ("3 ngày nữa", date(2026, 11, 29)),
        ("2 tuần nữa", date(2026, 12, 10)),
        ("  Thứ SÁU   tuần sau ", date(2026, 12, 4)),
        ("hạn thứ Hai tuần sau", date(2026, 11, 30)),
    ],
)
def test_resolve_known_phrases(phrase, expected):
    assert resolve_relative_date(phrase, THURSDAY) == expected


@pytest.mark.parametrize(
    "phrase,meeting,expected",
    [
        ("ngày mai", date(2026, 12, 31), date(2027, 1, 1)),
        ("ngày mai", date(2028, 2, 28), date(2028, 2, 29)),
        ("ngày mai", date(2027, 2, 28), date(2027, 3, 1)),
        ("cuối tháng", date(2027, 2, 28), date(2027, 2, 28)),
        ("cuối tháng", date(2028, 2, 10), date(2028, 2, 29)),
        ("cuối tháng sau", date(2026, 12, 31), date(2027, 1, 31)),
        ("đầu tháng sau", date(2026, 12, 15), date(2027, 1, 1)),
        ("trước 05/01", date(2026, 12, 31), date(2027, 1, 5)),
    ],
)
def test_resolve_boundaries(phrase, meeting, expected):
    assert resolve_relative_date(phrase, meeting) == expected


@pytest.mark.parametrize(
    "phrase",
    ["31/02", "sớm nhất có thể", "khi nào xong thì xong", "", "tuần sau nữa nhé"],
)
def test_resolve_returns_none_for_unknown_or_invalid(phrase):
    assert resolve_relative_date(phrase, THURSDAY) is None
