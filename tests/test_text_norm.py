import unicodedata

from meeting_tasks.text_norm import contains_normalized, normalize_text


def test_normalize_text_lowercases_and_collapses_whitespace():
    assert normalize_text("  Nguyễn  Văn\nNam ") == "nguyễn văn nam"


def test_normalize_text_treats_nfd_and_nfc_equally():
    nfc = "Nguyễn Văn Nam"
    nfd = unicodedata.normalize("NFD", nfc)
    assert nfc != nfd
    assert normalize_text(nfd) == normalize_text(nfc)


def test_contains_normalized_ignores_line_breaks_and_case():
    haystack = "Anh Nam sẽ làm API\nđăng nhập xong trước thứ Sáu"
    assert contains_normalized(haystack, "anh nam sẽ làm api đăng nhập xong")


def test_contains_normalized_false_when_absent():
    assert not contains_normalized("Anh Nam làm API", "Chị Lan làm báo cáo")


def test_contains_normalized_false_for_blank_needle():
    assert not contains_normalized("Anh Nam làm API", "   ")
