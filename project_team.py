import ast
import re

from breaker import failed_names
from judge import judge
from llm import ask
from project_runner import run_project
from runner import clean

CHECKER = """You check a new test before anyone fixes the code. The test was written from a bug
report, and the report may be wrong. You also get the project's rules and descriptions.
Look at what the test expects, for example the numbers in its assert lines.
Question: would a perfect project, which follows every rule and description, pass this test?
The project has a bug right now and fails the test. That is normal and not a conflict.
Your first line must be exactly one of these:
RULES_OK - a perfect project would pass the test, or the rules do not say
BREAKS_RULE - a rule or description clearly says something different from what the test expects
Then give the rule and the reason in one sentence."""

LOCATOR = """You find where a bug could be. You get a bug report and an outline of the project.
The problem may show up in one file and come from another, so follow the imports.
Reply with only the names of the files worth reading, one per line, most likely first.
Choose at most 4."""

TESTER = """You are a tester. Write one short pytest test that shows the problem in the bug report.
Use the project the way its own tests do, and import everything you use.
The test must fail now and pass once the problem is fixed.
Reply with only the code of the new test file."""

CODER = """You are a careful programmer. Find the cause of the reported bug and fix it there,
not only where it shows up. Change as little as possible. Do not change any rule,
function name, input or description.
Reply with every file you changed, complete, in exactly this form:
FILE: folder/name.py
```python
the whole file
```"""

BREAKER = """A programmer claims the bug below is fixed. Try to prove them wrong.
Write 5 short pytest tests for situations the bug report does not mention, also in other
parts of the project that use the changed code. Work out each expected answer from the
rules and descriptions, not from what the code does. Import everything you use, the way
the project's own tests do. Reply with only the code of the new test file."""


def outline(text):
    """The file without the code inside its functions: names, inputs, descriptions, rules."""
    tree = ast.parse(text)
    for part in ast.walk(tree):
        if isinstance(part, ast.FunctionDef):
            description = ast.get_docstring(part)
            part.body = [ast.Expr(ast.Constant(description or ...))]
    return ast.unparse(tree)


def show(files, names=None):
    return "\n\n".join(f"FILE: {name}\n{files[name]}" for name in names or files)


def read_files(answer, files):
    """Take the changed files out of an AI reply. None if the reply cannot be used."""
    found = re.findall(r"FILE:\s*[`*]*([\w/.]+)[^\n]*\n+```\w*\n(.*?)```", answer or "", re.DOTALL)
    changed = dict(files)
    for name, text in found:
        if name not in files or name.startswith("tests/"):
            return None
        try:
            ast.parse(text)
        except SyntaxError:
            return None
        changed[name] = text
    return changed if found else None


def changed_rules(old, new):
    """Lines of the outline that the fix removed or changed."""
    missing = []
    for name in old:
        if not name.startswith("tests/") and old[name] != new[name]:
            kept = outline(new[name]).splitlines()
            for line in outline(old[name]).splitlines():
                if line.strip() and "import " not in line and line not in kept:
                    missing.append(line.strip())
    return missing


def write_test(role, task, files):
    """Ask for a test file and run it. One more try if it crashes."""
    test = clean(ask(role, task) or "")
    result, details = run_project(files, test)
    if result == "error":
        print("The test crashed. Asking for a new one.")
        test = clean(ask(role, f"{task}\n\nYour last test crashed. Write it again.\nError:\n{details[-800:]}") or "")
        result, details = run_project(files, test)
    return test, result, details


def prove_bug(files, report):
    """Steps 1 to 3. Returns the decision, the reason, and what the Coder needs."""
    outlines = {name: outline(text) for name, text in files.items() if not name.startswith("tests/")}
    rules = f"Project outline:\n{show(outlines)}"
    task = f"Bug report:\n{report}\n\n{rules}"

    # 1. Locator: which files should we read?
    answer = ask(LOCATOR, task) or ""
    names = [name for name in outlines if name in answer] or list(outlines)
    print("\nLocator:", names)
    task += f"\n\nFiles to look at:\n{show(files, names)}"
    task += f"\n\nThe project's own tests:\n{show(files, [name for name in files if name.startswith('tests/')])}"

    # 2. Tester: prove the bug on the old project
    test, result, details = write_test(TESTER, task, files)
    print("\n--- TEST ---\n" + test + "\n\nTest on the old project:", result)
    if result != "failed":
        return "ASK HUMAN", f"Could not prove the bug. The test {result}.", task, test, details

    # 3. Checker: does the test expect what the rules say?
    answer = ask(CHECKER, f"Bug report:\n{report}\n\nNew test:\n{test}\n\n{rules}") or ""
    print("\nChecker:", answer)
    if "RULES_OK" not in answer.strip().split("\n")[0]:
        return "ASK HUMAN", f"Checker: {answer}", task, test, details
    return "GO AHEAD", answer, task, test, details


def fix_project(files, report):
    decision, reason, task, test, details = prove_bug(files, report)
    if decision != "GO AHEAD":
        return "ASK HUMAN", None, reason

    outlines = {name: outline(text) for name, text in files.items() if not name.startswith("tests/")}
    problem = f"The new test fails:\n{details[-1500:]}"
    for attempt in range(1, 4):
        # 4. Coder: fix it
        answer = ask(CODER, f"{task}\n\nNew test:\n{test}\n\n{problem}")
        new = read_files(answer, files)
        print(f"\n--- FIX, ATTEMPT {attempt} ---\n{answer}")
        if new is None:
            problem = "Your last reply could not be used. Follow the form exactly."
            continue

        # 5. Lab: the new test, the project's own tests, and the rules
        result, details = run_project(new, test)
        print("\nNew test:", result)
        if result != "passed":
            problem = f"Your last fix:\n{answer}\n\nIt does not work:\n{details[-1500:]}"
            continue
        result, details = run_project(new)
        print("Project's own tests:", result)
        if result != "passed":
            problem = f"Your last fix:\n{answer}\n\nIt breaks the project's own tests:\n{details[-1500:]}"
            continue
        missing = changed_rules(files, new)
        if missing:
            print("Rejected, rules changed:", missing)
            problem = f"Your last fix:\n{answer}\n\nIt changed these lines, which must stay: {missing}"
            continue

        # 6. Breaker attacks, Lab compares with the old project, Judge decides the rest
        changed = [name for name in files if files[name] != new[name]]
        attack = f"Bug report:\n{report}\n\nProject outline:\n{show(outlines)}\n\nChanged files:\n{show(new, changed)}"
        attack += f"\n\nThe project's own tests:\n{show(files, [name for name in files if name.startswith('tests/')])}"
        tests, result, details = write_test(BREAKER, attack, new)
        print("\n--- BREAKER'S TESTS ---\n" + tests + "\n\nBreaker's tests:", result)
        if result == "failed":
            old_result, old_details = run_project(files, tests)
            broke = failed_names(details) - failed_names(old_details)
            if old_result != "error" and broke:
                print("It broke things that worked before:", broke)
                problem = f"Your last fix:\n{answer}\n\nIt broke things that worked before:\n{details[-1500:]}"
                continue

        decision, reason = judge(f"{show(outlines)}\n\n{show(new, changed)}", report, result, details)
        print("Judge:", decision)
        if decision == "REJECT":
            problem = f"Your last fix:\n{answer}\n\nIt was rejected:\n{reason}"
            continue
        return decision, new, reason

    return "ASK HUMAN", None, f"No good fix after 3 attempts. Last problem:\n{problem[-800:]}"


if __name__ == "__main__":
    from project_bugs import BUGS, add_bug
    from project_runner import load_project

    good = load_project()
    rows = []
    for bug in BUGS:
        print(f"\n\n################ {bug['name']}")
        decision, reason, *rest = prove_bug(add_bug(good, bug), bug["report"])
        wanted = "GO AHEAD" if bug["real_bug"] else "ASK HUMAN"
        rows.append(f"{bug['name']:22} {decision:10} {'OK' if decision == wanted else 'WRONG'}")
    print("\n\n" + "\n".join(rows))
