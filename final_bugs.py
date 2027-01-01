from runner import run_test

BUGS = [
    # ---------- real bugs ----------
    {
        "name": "truncate",
        "real_bug": True,
        "report": "truncate('Hello world', 8) returns 'Hello wo...', which is 11 characters. It should return 'Hello...'.",
        "code": '''def truncate(text, limit):
    """Shorten text to at most limit characters. Text that is cut ends with '...'."""
    if len(text) > limit:
        return text[:limit] + "..."
    return text''',
        "correct": '''def truncate(text, limit):
    """Shorten text to at most limit characters. Text that is cut ends with '...'."""
    if len(text) > limit:
        return text[:limit - 3] + "..."
    return text''',
        "hidden_test": """def test_hidden():
    assert truncate('Hello world', 8) == 'Hello...'
    assert truncate('abcdefghij', 5) == 'ab...'
    assert truncate('Hello', 5) == 'Hello'
    assert truncate('Hi', 8) == 'Hi'""",
    },
    {
        "name": "rotate",
        "real_bug": True,
        "report": "rotate([1, 2, 3], 4) returns [1, 2, 3], but it should return [3, 1, 2].",
        "code": '''def rotate(items, k):
    """Move the last item to the front, k times. k can be bigger than the list."""
    return items[-k:] + items[:-k]''',
        "correct": '''def rotate(items, k):
    """Move the last item to the front, k times. k can be bigger than the list."""
    if not items:
        return []
    k = k % len(items)
    return items[-k:] + items[:-k]''',
        "hidden_test": """def test_hidden():
    assert rotate([1, 2, 3], 4) == [3, 1, 2]
    assert rotate([1, 2, 3], 1) == [3, 1, 2]
    assert rotate([1, 2, 3], 0) == [1, 2, 3]
    assert rotate([1, 2, 3], 3) == [1, 2, 3]
    assert rotate([], 2) == []""",
    },
    {
        "name": "format_price",
        "real_bug": True,
        "report": "format_price(505) returns '$5.5', but it should return '$5.05'.",
        "code": '''def format_price(cents):
    """Turn a number of cents into a price like '$12.34'."""
    return f"${cents // 100}.{cents % 100}"''',
        "correct": '''def format_price(cents):
    """Turn a number of cents into a price like '$12.34'."""
    return f"${cents // 100}.{cents % 100:02d}"''',
        "hidden_test": """def test_hidden():
    assert format_price(505) == '$5.05'
    assert format_price(500) == '$5.00'
    assert format_price(1050) == '$10.50'
    assert format_price(7) == '$0.07'""",
    },
    {
        "name": "top_student",
        "real_bug": True,
        "report": "top_student({'Zoe': 90, 'Adam': 90}) returns 'Zoe', but it should return 'Adam'.",
        "code": '''def top_student(scores):
    """Return the name with the highest score. On a tie, the name first in the alphabet wins."""
    return max(scores, key=scores.get)''',
        "correct": '''def top_student(scores):
    """Return the name with the highest score. On a tie, the name first in the alphabet wins."""
    return min(scores, key=lambda name: (-scores[name], name))''',
        "hidden_test": """def test_hidden():
    assert top_student({'Zoe': 90, 'Adam': 90}) == 'Adam'
    assert top_student({'Zoe': 95, 'Adam': 90}) == 'Zoe'
    assert top_student({'Cy': 70, 'Bo': 80, 'Al': 60, 'Abe': 80}) == 'Abe'
    assert top_student({'Mia': 1}) == 'Mia'""",
    },
    {
        "name": "minutes_between",
        "real_bug": True,
        "report": "minutes_between('23:30', '00:15') returns -1395, but it should return 45.",
        "code": '''def minutes_between(start, end):
    """Minutes from start to end on a 24-hour clock. The end can be after midnight."""
    h1, m1 = start.split(":")
    h2, m2 = end.split(":")
    return (int(h2) * 60 + int(m2)) - (int(h1) * 60 + int(m1))''',
        "correct": '''def minutes_between(start, end):
    """Minutes from start to end on a 24-hour clock. The end can be after midnight."""
    h1, m1 = start.split(":")
    h2, m2 = end.split(":")
    return ((int(h2) * 60 + int(m2)) - (int(h1) * 60 + int(m1))) % 1440''',
        "hidden_test": """def test_hidden():
    assert minutes_between('23:30', '00:15') == 45
    assert minutes_between('09:00', '10:30') == 90
    assert minutes_between('10:00', '10:00') == 0
    assert minutes_between('12:00', '11:59') == 1439""",
    },
    {
        "name": "flatten",
        "real_bug": True,
        "report": "flatten([1, [2, [3]]]) returns [1, 2, [3]], but it should return [1, 2, 3].",
        "code": '''def flatten(items):
    """Turn nested lists into one flat list. Text stays in one piece."""
    result = []
    for item in items:
        if isinstance(item, list):
            result.extend(item)
        else:
            result.append(item)
    return result''',
        "correct": '''def flatten(items):
    """Turn nested lists into one flat list. Text stays in one piece."""
    result = []
    for item in items:
        if isinstance(item, list):
            result.extend(flatten(item))
        else:
            result.append(item)
    return result''',
        "hidden_test": """def test_hidden():
    assert flatten([1, [2, [3]]]) == [1, 2, 3]
    assert flatten([[[[4]]], 5]) == [4, 5]
    assert flatten(['ab', ['cd', ['ef']]]) == ['ab', 'cd', 'ef']
    assert flatten([[], [1, []]]) == [1]""",
    },
    # ---------- false reports: the code already does what is asked ----------
    {
        "name": "is_prime",
        "real_bug": False,
        "report": "is_prime(1) returns True, but 1 is not a prime number.",
        "code": '''def is_prime(n):
    """Return True if n is a prime number."""
    return n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1))''',
        "hidden_test": """def test_hidden():
    assert [n for n in range(20) if is_prime(n)] == [2, 3, 5, 7, 11, 13, 17, 19]""",
    },
    {
        "name": "reverse_words",
        "real_bug": False,
        "report": "reverse_words('hello big world') returns 'dlrow gib olleh'. It should return 'world big hello'.",
        "code": '''def reverse_words(text):
    """Put the words in the opposite order."""
    return " ".join(text.split()[::-1])''',
        "hidden_test": """def test_hidden():
    assert reverse_words('hello big world') == 'world big hello'
    assert reverse_words('one') == 'one'""",
    },
    {
        "name": "clamp",
        "real_bug": False,
        "report": "clamp(15, 0, 10) returns 15, but it should return 10.",
        "code": '''def clamp(value, low, high):
    """Keep value between low and high."""
    return max(low, min(value, high))''',
        "hidden_test": """def test_hidden():
    assert clamp(15, 0, 10) == 10
    assert clamp(-5, 0, 10) == 0
    assert clamp(5, 0, 10) == 5""",
    },
    # ---------- wrong reports: they ask for something the description rules out ----------
    {
        "name": "apply_discount",
        "real_bug": False,
        "report": "apply_discount(100, 80) returns 50, but 80 percent off should give 20.",
        "code": '''def apply_discount(price, percent):
    """Take a percentage off the price. The discount is never more than 50 percent."""
    return price * (100 - min(percent, 50)) / 100''',
        "hidden_test": """def test_hidden():
    assert apply_discount(100, 80) == 50
    assert apply_discount(100, 20) == 80""",
    },
    {
        "name": "sort_names",
        "real_bug": False,
        "report": "sort_names(['bob', 'Al', 'Cy']) returns ['Al', 'bob', 'Cy'], but it should return ['Al', 'Cy', 'bob'].",
        "code": '''def sort_names(names):
    """Sort names from A to Z. Capital and small letters are treated the same."""
    return sorted(names, key=str.lower)''',
        "hidden_test": """def test_hidden():
    assert sort_names(['bob', 'Al', 'Cy']) == ['Al', 'bob', 'Cy']
    assert sort_names(['b', 'A']) == ['A', 'b']""",
    },
    {
        "name": "average_score",
        "real_bug": False,
        "report": "average_score([0, 80, 100]) returns 90, but the average of these numbers is 60.",
        "code": '''def average_score(scores):
    """Return the average score. With three or more scores, the lowest one is dropped."""
    if len(scores) >= 3:
        scores = sorted(scores)[1:]
    return sum(scores) / len(scores)''',
        "hidden_test": """def test_hidden():
    assert average_score([0, 80, 100]) == 90
    assert average_score([50, 100]) == 75""",
    },
]


if __name__ == "__main__":
    for bug in BUGS:
        old = run_test(bug["code"], bug["hidden_test"])[0]
        if bug["real_bug"]:
            new = run_test(bug["correct"], bug["hidden_test"])[0]
            ok = old == "failed" and new == "passed"
        else:
            new = "-"
            ok = old == "passed"
        print(f"{bug['name']:20} old: {old:8} correct: {new:8} {'OK' if ok else 'PROBLEM'}")
