import re
import unicodedata


def normalize_text(value: str) -> str:
    text = unicodedata.normalize("NFC", value).lower()
    return re.sub(r"\s+", " ", text).strip()


def contains_normalized(haystack: str, needle: str) -> bool:
    normalized_needle = normalize_text(needle)
    if not normalized_needle:
        return False
    return normalized_needle in normalize_text(haystack)
