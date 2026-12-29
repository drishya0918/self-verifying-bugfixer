from runner import run_test

BUGS = [
    {
        "name": "average",
        "real_bug": True,
        "report": "average([]) crashes with ZeroDivisionError. It should return 0.",
        "code": "def average(numbers):\n    return sum(numbers) / len(numbers)",
        "correct": "def average(numbers):\n    return sum(numbers) / len(numbers) if numbers else 0",
        "hidden_test": """def test_hidden():
    assert average([]) == 0
    assert average([2, 4]) == 3
    assert average([1, 2]) == 1.5
    assert average([-1, 1]) == 0""",
    },
    {
        "name": "leap_year",
        "real_bug": True,
        "report": "is_leap_year(1900) returns True, but 1900 was not a leap year.",
        "code": "def is_leap_year(year):\n    return year % 4 == 0",
        "correct": "def is_leap_year(year):\n    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)",
        "hidden_test": """def test_hidden():
    assert is_leap_year(1900) == False
    assert is_leap_year(2000) == True
    assert is_leap_year(2024) == True
    assert is_leap_year(2023) == False
    assert is_leap_year(2100) == False""",
    },
    {
        "name": "second_largest",
        "real_bug": True,
        "report": "second_largest([5, 5, 3]) returns 5, but it should return 3.",
        "code": "def second_largest(numbers):\n    return sorted(numbers)[-2]",
        "correct": "def second_largest(numbers):\n    return sorted(set(numbers))[-2]",
        "hidden_test": """def test_hidden():
    assert second_largest([5, 5, 3]) == 3
    assert second_largest([1, 2, 3]) == 2
    assert second_largest([9, 9, 8, 8, 1]) == 8
    assert second_largest([-1, -5, -1]) == -5""",
    },
    {
        "name": "palindrome",
        "real_bug": True,
        "report": "is_palindrome('Race car') returns False. It should ignore spaces and capital letters.",
        "code": "def is_palindrome(text):\n    return text == text[::-1]",
        "correct": "def is_palindrome(text):\n    text = text.replace(' ', '').lower()\n    return text == text[::-1]",
        "hidden_test": """def test_hidden():
    assert is_palindrome('Race car') == True
    assert is_palindrome('A Santa at NASA') == True
    assert is_palindrome('Hello') == False
    assert is_palindrome('') == True""",
    },
    {
        "name": "remove_duplicates",
        "real_bug": True,
        "report": "remove_duplicates([3, 1, 3, 2]) mixes up the order. It should return [3, 1, 2].",
        "code": "def remove_duplicates(items):\n    return list(set(items))",
        "correct": "def remove_duplicates(items):\n    return list(dict.fromkeys(items))",
        "hidden_test": """def test_hidden():
    assert remove_duplicates([3, 1, 3, 2]) == [3, 1, 2]
    assert remove_duplicates([]) == []
    assert remove_duplicates([9, 9, 9]) == [9]
    assert remove_duplicates([5, 4, 3, 4, 5]) == [5, 4, 3]""",
    },
    {
        "name": "chunk",
        "real_bug": True,
        "report": "chunk([1, 2, 3, 4, 5], 2) loses the 5. It should return [[1, 2], [3, 4], [5]].",
        "code": "def chunk(items, size):\n    return [items[i:i + size] for i in range(0, len(items) - size + 1, size)]",
        "correct": "def chunk(items, size):\n    return [items[i:i + size] for i in range(0, len(items), size)]",
        "hidden_test": """def test_hidden():
    assert chunk([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]
    assert chunk([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]
    assert chunk([1], 3) == [[1]]
    assert chunk([], 2) == []""",
    },
    {
        "name": "celsius_no_bug",
        "real_bug": False,
        "report": "to_celsius(212) returns 0, but it should return 100.",
        "code": "def to_celsius(fahrenheit):\n    return (fahrenheit - 32) * 5 / 9",
        "correct": "def to_celsius(fahrenheit):\n    return (fahrenheit - 32) * 5 / 9",
        "hidden_test": """def test_hidden():
    assert to_celsius(212) == 100
    assert to_celsius(32) == 0""",
    },
    {
        "name": "largest_no_bug",
        "real_bug": False,
        "report": "largest([-5, -2]) returns 0, but it should return -2.",
        "code": "def largest(numbers):\n    return max(numbers)",
        "correct": "def largest(numbers):\n    return max(numbers)",
        "hidden_test": """def test_hidden():
    assert largest([-5, -2]) == -2
    assert largest([1, 9, 3]) == 9""",
    },
]


if __name__ == "__main__":
    for bug in BUGS:
        old = run_test(bug["code"], bug["hidden_test"])[0]
        new = run_test(bug["correct"], bug["hidden_test"])[0]
        expected_old = "failed" if bug["real_bug"] else "passed"
        ok = old == expected_old and new == "passed"
        print(f"{bug['name']:20} old: {old:8} correct: {new:8} {'OK' if ok else 'PROBLEM'}")