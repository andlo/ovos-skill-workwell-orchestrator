# Copyright 2026 iBreve Ltd
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Small helpers to read and speak whole numbers (English)."""

_ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_ONES_BY_VALUE = {value: word for word, value in _ONES.items()}
_TENS_BY_VALUE = {value: word for word, value in _TENS.items()}


def words_to_number(text):
    """Parse a simple spoken number ('thirty', 'forty five', '45').

    A written number inside a longer answer ('15 minutes') is accepted too.
    Returns an int, or None if the text holds no number.
    """
    text = (text or "").strip().lower()

    digits_only = text.replace(" ", "")
    if digits_only.isdigit():
        return int(digits_only)

    words = [word.strip(".,!?;:") for word in text.replace("-", " ").split()]
    for word in words:
        if word.isdigit():
            return int(word)

    total = 0
    matched = False
    for word in words:
        if word in _TENS:
            total += _TENS[word]
            matched = True
        elif word in _ONES:
            total += _ONES[word]
            matched = True

    return total if matched else None


def number_to_words(number):
    """Return a number from 0 to 99 as English words, else as digits."""
    if number in _ONES_BY_VALUE:
        return _ONES_BY_VALUE[number]
    if 20 <= number <= 99:
        tens, ones = (number // 10) * 10, number % 10
        if ones == 0:
            return _TENS_BY_VALUE[tens]
        return f"{_TENS_BY_VALUE[tens]} {_ONES_BY_VALUE[ones]}"
    return str(number)
