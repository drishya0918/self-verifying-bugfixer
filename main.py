from breaker import break_fix
from judge import judge
from llm import ask
from runner import run_test

TESTER = """You are a tester. Write one short pytest test that checks the behaviour
described in the bug report. The function already exists: do not import it,
do not rewrite it. Reply with only the test code."""

CODER = """You are a careful programmer. Fix only the reported bug and change as
little as possible. Reply with only the full corrected code, no tests."""


def fix_bug(code, report):
    original = code
    test = ask(TESTER, f"Code:\n{code}\n\nBug report:\n{report}")
    print("\n--- TEST ---\n" + test)
    result, details = run_test(code, test)
    print("\nTest on the old code:", result)
    if result != "failed":
        return "ASK HUMAN", None, "Could not prove that the bug exists."

    for attempt in range(1, 4):
        fix = ask(CODER, f"Code:\n{code}\n\nBug report:\n{report}\n\nTest result:\n{details}")
        print(f"\n--- FIX, ATTEMPT {attempt} ---\n" + fix)

        result, details = run_test(fix, test)
        print("\nTest on the new code:", result)
        if result != "passed":
            code = fix
            continue

        result, details, broke = break_fix(original, fix, report)
        print("\nBreaker's tests:", result)
        if broke:
            decision, reason = "REJECT", f"It broke things that worked before: {broke}"
            print(reason)
        else:
            decision, reason = judge(fix, report, result, details)
        print("Judge:", decision)
        if decision == "REJECT":
            code = fix
            continue

        return decision, fix, reason

    return "ASK HUMAN", None, "No good fix after 3 attempts."


if __name__ == "__main__":
    code = """def count_vowels(text):
    return sum(1 for letter in text if letter in "aeiou")"""

    report = "count_vowels('APPLE') returns 0, but it should return 2."

    decision, fix, reason = fix_bug(code, report)
    print("\n========== FINAL ==========")
    print("Decision:", decision)
    print("Reason:", reason)