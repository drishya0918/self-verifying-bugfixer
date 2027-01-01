from llm import ask
from runner import run_test

JUDGE = """A programmer fixed a bug, then a tester attacked the fix and some tests failed.
Decide who is wrong, using only the bug report and the normal meaning of the function.
Your first line must be exactly one of these:
FIX_WRONG  - at least one failing test is about the reported problem and expects the right answer
TEST_WRONG - every failing test expects a wrong answer, or asks for something the report never mentions
UNSURE     - the bug report does not make the right answer clear
Then give the reason in one or two sentences."""


def read_decision(answer):
    if not answer:
        return "ASK HUMAN"
    first_line = answer.strip().splitlines()[0]
    if "FIX_WRONG" in first_line:
        return "REJECT"
    if "TEST_WRONG" in first_line:
        return "ACCEPT"
    return "ASK HUMAN"


def judge(code, report, result, details):
    if result == "passed":
        return "ACCEPT", "The fix survived every attack."
    if result == "error":
        return "ASK HUMAN", f"The attack tests could not run:\n{details[-800:]}"

    task = f"Bug report:\n{report}\n\nFixed code:\n{code}\n\nFailed tests:\n{details}"
    votes = []
    for number in range(3):
        answer = ask(JUDGE, task)
        votes.append(read_decision(answer))

    if len(set(votes)) == 1:
        return votes[0], answer
    return "ASK HUMAN", f"The Judge disagreed with itself: {votes}"

if __name__ == "__main__":
    report = "count_vowels('APPLE') returns 0, but it should return 2."
    fake_fix = "def count_vowels(text):\n    return 2"
    real_fix = """def count_vowels(text):
    return sum(1 for letter in text if letter.lower() in "aeiou")"""

    cases = [
        ("Fake fix, correct test", fake_fix, "def test_a():\n    assert count_vowels('EAGLE') == 3"),
        ("Real fix, wrong test", real_fix, "def test_b():\n    assert count_vowels('cat') == 3"),
        ("Real fix, unclear test", real_fix, "def test_c():\n    assert count_vowels('café') == 2"),
    ]

    for name, code, test in cases:
        result, details = run_test(code, test)
        decision, reason = judge(code, report, result, details)
        print(f"\n{name}: {decision}\n{reason}")