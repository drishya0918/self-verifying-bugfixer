from llm import ask
from project_runner import run_project
from project_team import changed_rules, prove_bug, read_files, show

SMART = """You are a careful programmer. You get a bug report and a whole project.
The report may be wrong, so check it first:
1. Work out by hand what the code really does. Does the report describe it correctly?
2. Compare the report with the rules and descriptions in the project. Does it ask for
   something they say should not happen?
If the code is already correct, or the report goes against a rule or description, or you
are not sure, reply with only the word NO_CHANGE.
Otherwise find the cause of the bug and fix it there, not only where it shows up. Change as
little as possible. Do not change any rule, function name, input or description, and make
sure the other parts of the project that use the changed code still work.
Reply with every file you changed, complete, in exactly this form:
FILE: folder/name.py
```python
the whole file
```"""


def check_fix(old, new, test=None):
    """Facts only, no AI. Returns what is wrong with a fix, or None if all is well."""
    missing = changed_rules(old, new)
    if missing:
        return (
            f"Your fix changed these rules or descriptions: {missing}\n"
            "They must stay exactly as they are. If the report asks for something that goes "
            "against them, the report is wrong: reply with only the word NO_CHANGE."
        )
    result, details = run_project(new)
    if result != "passed":
        return f"Your fix breaks the project's own tests:\n{details[-1500:]}"
    if test:
        result, details = run_project(new, test)
        if result != "passed":
            return f"This test still does not pass:\n{details[-1500:]}"
    return None


def lean_fix(files, report):
    task = f"Bug report:\n{report}\n\nProject:\n{show(files)}"
    answer = ask(SMART, task) or ""
    test = None

    # The AI sees no bug. Before we believe it, try to prove the bug with a test.
    if "NO_CHANGE" in answer:
        print("\nFirst answer: no change needed. Trying to prove the bug.")
        decision, reason, _, test, details = prove_bug(files, report)
        if decision != "GO AHEAD":
            return "ASK HUMAN", None, reason
        task += (
            f"\n\nThis test fails on the project, and it seems to follow the rules:\n{test}\n\n"
            f"{details[-1500:]}\n\nLook again. If the test is wrong, reply with only the word NO_CHANGE."
        )
        answer = ask(SMART, task) or ""

    for attempt in range(1, 4):
        if "NO_CHANGE" in answer:
            return "ASK HUMAN", None, "The AI found no bug that it may fix."
        new = read_files(answer, files)
        problem = check_fix(files, new, test) if new else "Your reply could not be used. Follow the form exactly."
        print(f"\nAttempt {attempt}:", problem or "all checks passed")
        if problem is None:
            return "ACCEPT", new, "Rules unchanged, all tests passed."
        if attempt < 3:
            answer = ask(SMART, f"{task}\n\nYour last reply:\n{answer}\n\nProblem:\n{problem}") or ""

    return "ASK HUMAN", None, f"No good fix after 3 attempts. Last problem:\n{problem}"
