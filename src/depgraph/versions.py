"""Сравнение версий из индекса Debian."""

import re
from itertools import zip_longest

PARTS = re.compile(r"([^0-9]*)([0-9]*)")
OPERATORS = {
    "<<": {-1}, "<": {-1}, "<=": {-1, 0}, "=": {0},
    ">=": {0, 1}, ">>": {1}, ">": {1},
}


def split_version(version):
    """Вернуть эпоху, основную часть и ревизию пакета."""
    epoch, separator, remaining = version.partition(":")
    if not separator:
        epoch, remaining = "0", epoch
    upstream, separator, revision = remaining.rpartition("-")
    if not separator:
        upstream, revision = revision, "0"
    return int(epoch), upstream, revision


def char_order(char):
    """Задать порядок: тильда, конец строки, буквы, прочие знаки."""
    if char == "~":
        return -1
    if not char:
        return 0
    if char.isalpha():
        return ord(char)
    return ord(char) + 256


def compare(left, right):
    """Вернуть -1, 0 или 1 по результату сравнения."""
    return (left > right) - (left < right)


def compare_parts(left, right):
    """Сравнить чередующиеся текстовые и числовые фрагменты."""
    pairs = zip_longest(
        PARTS.findall(left), PARTS.findall(right), fillvalue=("", "")
    )
    for (left_text, left_num), (right_text, right_num) in pairs:
        for a, b in zip_longest(left_text, right_text, fillvalue=""):
            result = compare(char_order(a), char_order(b))
            if result:
                return result
        left_num = left_num.lstrip("0")
        right_num = right_num.lstrip("0")
        result = compare(
            (len(left_num), left_num), (len(right_num), right_num)
        )
        if result:
            return result
    return 0


def compare_versions(left, right):
    """Сравнить эпоху, основную версию и ревизию по порядку."""
    left_epoch, left_upstream, left_revision = split_version(left)
    right_epoch, right_upstream, right_revision = split_version(right)
    return (
        compare(left_epoch, right_epoch)
        or compare_parts(left_upstream, right_upstream)
        or compare_parts(left_revision, right_revision)
    )


def version_matches(version, operator, required):
    """Проверить ограничение версии, указанное в зависимости."""
    return not operator or (
        compare_versions(version, required) in OPERATORS[operator]
    )
