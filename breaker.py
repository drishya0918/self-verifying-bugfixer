from llm import ask
from runner import run_test

BREAKER = """A programmer claims the bug below is fixed. Try to prove them wrong.
Write 5 short pytest tests using inputs the bug report does not mention, such as
empty, mixed or unusual ones. Work out each expected answer from what the function
is meant to do, not from what the code does. The function already exists: do not
import it, do not rewrite it. Reply with only the test code."""


def failed_names(details):
    names = set()
    for line in details.splitlines():
        if line.startswith("FAILED"):
            names.add(line.split("::")[1].split(" ")[0])
    return names


def break_fix(old_code, new_code, report):
    task = f"Bug report:\n{report}\n\nFixed code:\n{new_code}"
    tests = ask(BREAKER, task)
    print("\n--- BREAKER'S TESTS ---\n" + tests)
    result, details = run_test(new_code, tests)

    if result == "error":
        print("\nThe Breaker's tests crashed. Asking for new ones.")
        tests = ask(BREAKER, f"{task}\n\nYour last tests crashed. Write them again.\nError:\n{details[-800:]}")
        print("\n--- BREAKER'S NEW TESTS ---\n" + tests)
        result, details = run_test(new_code, tests)

    broke = set()
    if result == "failed":
        old_result, old_details = run_test(old_code, tests)
        if old_result != "error":
            broke = failed_names(details) - failed_names(old_details)
    return result, details, broke


if __name__ == "__main__":
    report = "count_vowels('APPLE') returns 0, but it should return 2."

    old_code = """def count_vowels(text):
    return sum(1 for letter in text if letter in "aeiou")"""

    real_fix = """def count_vowels(text):
    return sum(1 for letter in text if letter.lower() in "aeiou")"""

    fake_fix = """def count_vowels(text):
    return 2"""

    result, details, broke = break_fix(old_code, real_fix, report)
    print("\nREAL FIX:", result, "| broke:", broke)
    result, details, broke = break_fix(old_code, fake_fix, report)
    print("\nFAKE FIX:", result, "| broke:", broke)