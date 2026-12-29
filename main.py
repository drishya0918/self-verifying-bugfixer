from llm import ask
from runner import run_test

TESTER = """You are a tester. Write one short pytest test that checks the behaviour
described in the bug report. The function already exists: do not import it,
do not rewrite it. Reply with only the test code."""

CODER = """You are a careful programmer. Fix only the reported bug and change as
little as possible. Reply with only the full corrected code, no tests."""


def fix_bug(code, report):
    # 1. Tester writes a test
    test = ask(TESTER, f"Code:\n{code}\n\nBug report:\n{report}")
    print("\n--- TEST WRITTEN ---\n" + test)

    # 2. Lab runs it on the buggy code: it must fail
    result, details = run_test(code, test)
    print("\nTest on the OLD code:", result)
    if result != "failed":
        print("Stopping: this test does not prove the bug.")
        print(details)
        return None

    # 3. Coder tries to fix it, at most 3 times
    for attempt in range(1, 4):
        fix = ask(CODER, f"Code:\n{code}\n\nBug report:\n{report}\n\nTest result:\n{details}")
        print(f"\n--- FIX, ATTEMPT {attempt} ---\n" + fix)

        # 4. Lab runs the same test on the new code: it must pass
        result, details = run_test(fix, test)
        print("\nTest on the NEW code:", result)
        if result == "passed":
            return fix
        code = fix

    print("Stopping: no working fix after 3 attempts.")
    return None


if __name__ == "__main__":
    code = """def count_vowels(text):
    return sum(1 for letter in text if letter in "aeiou")"""

    report = "count_vowels('APPLE') returns 0, but it should return 2."

    answer = fix_bug(code, report)
    print("\nBUG FIXED" if answer else "\nNOT FIXED")