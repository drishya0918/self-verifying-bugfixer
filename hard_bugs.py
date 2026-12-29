from runner import run_test

BUGS = [
    {
        "name": "last_items",
        "real_bug": True,
        "report": "last_items([1, 2, 3], 0) returns the whole list. It should return [].",
        "code": '''def last_items(items, n):
    """Return the last n items. If n is bigger than the list, return the whole list."""
    return items[-n:]''',
        "correct": '''def last_items(items, n):
    """Return the last n items. If n is bigger than the list, return the whole list."""
    return items[-n:] if n > 0 else []''',
        "hidden_test": """def test_hidden():
    assert last_items([1, 2, 3], 0) == []
    assert last_items([1, 2, 3], 2) == [2, 3]
    assert last_items([1, 2, 3], 3) == [1, 2, 3]
    assert last_items([1, 2, 3], 5) == [1, 2, 3]""",
    },
    {
        "name": "split_bill",
        "real_bug": True,
        "report": "split_bill(100, 3) returns [33, 33, 33], so 1 cent is lost. It should return [34, 33, 33].",
        "code": '''def split_bill(cents, people):
    """Split a bill as equally as possible, with the bigger shares first."""
    return [cents // people] * people''',
        "correct": '''def split_bill(cents, people):
    """Split a bill as equally as possible, with the bigger shares first."""
    share, extra = divmod(cents, people)
    return [share + 1] * extra + [share] * (people - extra)''',
        "hidden_test": """def test_hidden():
    assert split_bill(100, 3) == [34, 33, 33]
    assert split_bill(101, 3) == [34, 34, 33]
    assert split_bill(90, 3) == [30, 30, 30]
    assert split_bill(2, 4) == [1, 1, 0, 0]""",
    },
    {
        "name": "is_newer",
        "real_bug": True,
        "report": "is_newer('1.10', '1.9') returns False, but version 1.10 is newer than 1.9.",
        "code": '''def is_newer(a, b):
    """Return True if version a is newer than version b, for versions like '1.2' or '1.2.1'."""
    return a > b''',
        "correct": '''def is_newer(a, b):
    """Return True if version a is newer than version b, for versions like '1.2' or '1.2.1'."""
    return [int(x) for x in a.split(".")] > [int(x) for x in b.split(".")]''',
        "hidden_test": """def test_hidden():
    assert is_newer('1.10', '1.9') == True
    assert is_newer('1.9', '1.10') == False
    assert is_newer('2.0', '1.10') == True
    assert is_newer('1.2', '1.2') == False
    assert is_newer('1.2.1', '1.2') == True""",
    },
    {
        "name": "caesar",
        "real_bug": True,
        "report": "caesar('Abc', 1) returns 'Acd', but it should return 'Bcd'.",
        "code": '''def caesar(text, shift):
    """Shift each letter, going back to the start after z. Keep everything else unchanged."""
    result = ""
    for c in text:
        if "a" <= c <= "z":
            result += chr((ord(c) - ord("a") + shift) % 26 + ord("a"))
        else:
            result += c
    return result''',
        "correct": '''def caesar(text, shift):
    """Shift each letter, going back to the start after z. Keep everything else unchanged."""
    result = ""
    for c in text:
        if "a" <= c <= "z":
            result += chr((ord(c) - ord("a") + shift) % 26 + ord("a"))
        elif "A" <= c <= "Z":
            result += chr((ord(c) - ord("A") + shift) % 26 + ord("A"))
        else:
            result += c
    return result''',
        "hidden_test": """def test_hidden():
    assert caesar('Abc', 1) == 'Bcd'
    assert caesar('XYZ', 3) == 'ABC'
    assert caesar('xyz', 3) == 'abc'
    assert caesar('Hi, you!', 1) == 'Ij, zpv!'
    assert caesar('Bcd', -1) == 'Abc'""",
    },
    {
        "name": "to_minutes",
        "real_bug": True,
        "report": "to_minutes crashes when only one unit is given. For example, to_minutes('2h') should return 120.",
        "code": '''def to_minutes(text):
    """Convert text like '2h', '45m' or '1h30m' to minutes."""
    hours, minutes = text.split("h")
    return int(hours) * 60 + int(minutes.replace("m", ""))''',
        "correct": '''def to_minutes(text):
    """Convert text like '2h', '45m' or '1h30m' to minutes."""
    hours, minutes = text.split("h") if "h" in text else ("0", text)
    return int(hours) * 60 + int(minutes.replace("m", "") or 0)''',
        "hidden_test": """def test_hidden():
    assert to_minutes('2h') == 120
    assert to_minutes('45m') == 45
    assert to_minutes('1h30m') == 90
    assert to_minutes('10h5m') == 605""",
    },
    {
        "name": "merge_ranges",
        "real_bug": True,
        "report": "merge_ranges([[1, 10], [2, 3]]) returns [[1, 3]], but it should return [[1, 10]].",
        "code": '''def merge_ranges(ranges):
    """Join ranges that overlap or touch, and return them in order."""
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = end
        else:
            merged.append([start, end])
    return merged''',
        "correct": '''def merge_ranges(ranges):
    """Join ranges that overlap or touch, and return them in order."""
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged''',
        "hidden_test": """def test_hidden():
    assert merge_ranges([[1, 10], [2, 3]]) == [[1, 10]]
    assert merge_ranges([[1, 4], [3, 8]]) == [[1, 8]]
    assert merge_ranges([[1, 2], [2, 5]]) == [[1, 5]]
    assert merge_ranges([[6, 7], [1, 9], [2, 3], [12, 13]]) == [[1, 9], [12, 13]]
    assert merge_ranges([]) == []""",
    },
    {
        "name": "median_no_bug",
        "real_bug": False,
        "report": "median([4, 1, 3, 2]) returns 2, but it should return 2.5.",
        "code": '''def median(numbers):
    """Return the middle value. For an even count, return the average of the two middle values."""
    s = sorted(numbers)
    half = len(s) // 2
    return s[half] if len(s) % 2 else (s[half - 1] + s[half]) / 2''',
        "correct": '''def median(numbers):
    """Return the middle value. For an even count, return the average of the two middle values."""
    s = sorted(numbers)
    half = len(s) // 2
    return s[half] if len(s) % 2 else (s[half - 1] + s[half]) / 2''',
        "hidden_test": """def test_hidden():
    assert median([4, 1, 3, 2]) == 2.5
    assert median([3, 1, 2]) == 2""",
    },
    {
        "name": "count_words_no_bug",
        "real_bug": False,
        "report": "count_words('a  b') returns 2, but there are two spaces, so it should return 3.",
        "code": '''def count_words(text):
    """Count the words. Several spaces in a row count as one space."""
    return len(text.split())''',
        "correct": '''def count_words(text):
    """Count the words. Several spaces in a row count as one space."""
    return len(text.split())''',
        "hidden_test": """def test_hidden():
    assert count_words('a  b') == 2
    assert count_words('one two three') == 3
    assert count_words('') == 0""",
    },
]


if __name__ == "__main__":
    for bug in BUGS:
        old = run_test(bug["code"], bug["hidden_test"])[0]
        new = run_test(bug["correct"], bug["hidden_test"])[0]
        expected_old = "failed" if bug["real_bug"] else "passed"
        ok = old == expected_old and new == "passed"
        print(f"{bug['name']:20} old: {old:8} correct: {new:8} {'OK' if ok else 'PROBLEM'}")