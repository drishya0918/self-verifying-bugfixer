import json
from pathlib import Path

from llm import PROVIDER, ask, used
from project_bugs import add_bug
from project_runner import load_project, run_project
from project_team import fix_project, read_files, show
from shop_bugs import BUGS, FOLDER, SETUP

RESULTS_FILE = Path(f"results_shop_{PROVIDER}.json")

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


def smart_ai(files, report):
    answer = ask(SMART, f"Bug report:\n{report}\n\nProject:\n{show(files)}") or ""
    new = read_files(answer, files)
    if new is None:
        return "NO CHANGE", None, answer[:800]
    return "ACCEPT", new, ""


def grade(bug, decision, old, new):
    if decision != "ACCEPT" or new == old:
        return "held back" if bug["real_bug"] else "correct stop"
    hidden = run_project(new, SETUP + bug["hidden_test"])[0]
    own = run_project(new)[0]
    if hidden != "passed" or own != "passed":
        return "false fix"
    return "correct fix" if bug["real_bug"] else "needless change"


def show_scores(results):
    print("\n========== SCORES ==========")
    for system in ["smart", "team"]:
        rows = [r for key, r in results.items() if key.startswith(system)]
        grades = [r["grade"] for r in rows]
        print(f"\n{system.upper()}")
        for name in ["correct fix", "correct stop", "false fix", "needless change", "held back"]:
            print(f"  {name:16} {grades.count(name)}")
        print(f"  {'AI calls':16} {sum(r['calls'] for r in rows)}")
        print(f"  {'cost':16} ${sum(r['dollars'] for r in rows):.4f}")


if __name__ == "__main__":
    good = load_project(FOLDER)
    results = {}
    if RESULTS_FILE.exists():
        results = json.loads(RESULTS_FILE.read_text(encoding="utf-8"))

    for bug in BUGS:
        for name, system in [("smart", smart_ai), ("team", fix_project)]:
            key = f"{name}: {bug['name']}"
            if key in results:
                continue
            print(f"\n\n################ {key}")
            files = add_bug(good, bug)
            before = dict(used)
            decision, new, reason = system(files, bug["report"])
            changed = {f: new[f] for f in files if new[f] != files[f]} if new else {}
            results[key] = {
                "grade": grade(bug, decision, files, new),
                "decision": decision,
                "reason": reason,
                "changed": changed,
                "calls": used["calls"] - before["calls"],
                "dollars": used["dollars"] - before["dollars"],
            }
            RESULTS_FILE.write_text(json.dumps(results, indent=2), encoding="utf-8")
            print(f"\n>>> {key} -> {results[key]['grade']}")

    show_scores(results)
