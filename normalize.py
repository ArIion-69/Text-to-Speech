from __future__ import annotations

import re

from num2words import num2words

from settings import Settings

DIGIT_WORDS = (
    "ноль", "один", "два", "три", "четыре",
    "пять", "шесть", "семь", "восемь", "девять",
)

PHONE_RE = re.compile(r"\+?\d[\d\s\-()]{6,}\d")
DECIMAL_RE = re.compile(r"\d+[.,]\d+")
INTEGER_RE = re.compile(r"\d+")
NUMBER_SIGN_RE = re.compile(r"№\s*(\d+)")
PERCENT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")


def _digits_spelled(value: str) -> str:
    return " ".join(DIGIT_WORDS[int(ch)] for ch in value if ch.isdigit())


def _integer_to_words(value: str) -> str:
    return num2words(int(value), lang="ru")


def _decimal_to_words(value: str) -> str:
    whole, frac = value.replace(",", ".").split(".", 1)
    frac_text = " ".join(DIGIT_WORDS[int(d)] for d in frac)
    return f"{_integer_to_words(whole)} целая {frac_text}"


def _percent_to_words(match: re.Match[str]) -> str:
    raw = match.group(1).replace(",", ".")
    if "." in raw:
        return f"{_decimal_to_words(raw)} процента"
    number = int(raw)
    word = _integer_to_words(str(number))
    if number % 10 == 1 and number % 100 != 11:
        suffix = "процент"
    elif number % 10 in {2, 3, 4} and number % 100 not in {12, 13, 14}:
        suffix = "процента"
    else:
        suffix = "процентов"
    return f"{word} {suffix}"


def normalize_numbers(text: str) -> str:
    text = NUMBER_SIGN_RE.sub(lambda m: f"номер {_integer_to_words(m.group(1))}", text)
    text = PERCENT_RE.sub(_percent_to_words, text)
    text = PHONE_RE.sub(lambda m: _digits_spelled(m.group(0)), text)
    text = DECIMAL_RE.sub(lambda m: _decimal_to_words(m.group(0)), text)
    text = INTEGER_RE.sub(lambda m: _integer_to_words(m.group(0)), text)
    return text


def prepare_text(text: str, settings: Settings) -> str:
    if settings.normalize_numbers:
        return normalize_numbers(text)
    return text
