from llm import ask
from runner import run_test

BREAKER = """A programmer claims the bug below is fixed. Try to prove them wrong.
Write 5 short pytest tests using inputs the bug report does not mention, such as
empty, mixed or unusual ones. Work out each expected answer from what the function
is meant to do, not from what the code does. The function already exists: do not
import it, do not rewrite it. Reply with only the test code."""


def break_fix(code, report):
    tests = ask(BREAKER, f"Bug report:\n{report}\n\nFixed code:\n{code}")
    print("\n--- BREAKER'S TESTS ---\n" + tests)
    return run_test(code, tests)


if __name__ == "__main__":
    report = "count_vowels('APPLE') returns 0, but it should return 2."

    real_fix = """def count_vowels(text):
    return sum(1 for letter in text if letter.lower() in "aeiou")"""

    fake_fix = """def count_vowels(text):
    return 2"""

    print("\nREAL FIX:", break_fix(real_fix, report)[0])
    print("\nFAKE FIX:", break_fix(fake_fix, report)[0])