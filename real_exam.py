"""Smart AI against the lean team on real GitHub bugs."""
import difflib
import json
import re
import sys
from pathlib import Path, PurePosixPath

from llm import PROVIDER, ask, used
from project_team import outline
from real_bugs import BUGS_FILE, changed_files
from real_repo import apply_edits, failures, is_test, load_repo, own_tests, parts, run_tests, show_parts
from runner import clean

CONTEXT_FILE = Path(f"real_context_{PROVIDER}.json")
RESULTS_FILE = Path(f"results_real_{PROVIDER}.json")

FILES = """You find where a bug is in a big Python project. You get a bug report and the names of
all files. The problem may show up in one file and come from another.
Reply with only file names from the list, one per line, most likely first. Choose at most 8."""

PARTS = """You find where a bug is in a big Python project. You get a bug report and outlines of
some files, without the code inside the functions.
Reply with only the parts worth reading, one per line, most likely first, in this form:
folder/file.py::function
folder/file.py::Class.method
Choose at most 10."""

FIX = """You are a careful programmer. You get a real bug report and the parts of a big project that
probably matter. Find the cause of the bug and fix it there, not only where it shows up.
Think about other cases than the one in the report, and change as little as possible.
Do not change tests. Reply with your edits in exactly this form, and repeat it if needed:
FILE: folder/file.py
<<<<<<< FIND
the exact old lines, copied from the code, enough to appear only once in the file
=======
the new lines
>>>>>>> REPLACE"""

TEST = """You are a tester. Write one short pytest test file that shows the bug in the report.
It must fail now and pass once the bug is fixed. Use the example from the report if there is one,
and only what the report says about the right behaviour. Import everything you use.
There is no internet. Reply with only the code of the test file."""


def locate(bug, files):
    """Choose what to read. Done once per bug, so both sides see exactly the same code."""
    names = [name for name in files if not is_test(name)]
    report = f"Bug report:\n{bug['report']}"
    answer = ask(FILES, f"{report}\n\nFiles:\n" + "\n".join(names)) or ""
    chosen = [line.strip(" -*`") for line in answer.splitlines()]
    chosen = [name for name in dict.fromkeys(chosen) if name in names and parts(files[name])][:8]

    outlines = "\n\n".join(f"FILE: {name}\n{outline(files[name])[:40_000]}" for name in chosen)
    answer = ask(PARTS, f"{report}\n\n{outlines}") or ""
    wanted = []
    for line in answer.splitlines():
        item = line.strip(" -*`")
        name, _, part = item.partition("::")
        if name in chosen and (part in parts(files[name]) or not part):
            wanted.append(item)
    return list(dict.fromkeys(wanted))[:10] or chosen[:3]


def get_edits(task, files):
    """Ask for a fix. Both sides get one more try if the edits cannot be used."""
    answer = ask(FIX, task) or ""
    changed, problem = apply_edits(answer, files)
    if problem:
        print("  Edits not usable, one more try:", problem[:150])
        answer = ask(FIX, f"{task}\n\nYour last reply:\n{answer}\n\nProblem:\n{problem}") or ""
        changed, problem = apply_edits(answer, files)
    return answer, changed, problem


def smart_ai(bug, files, task, wanted):
    answer, changed, problem = get_edits(task, files)
    return ("ACCEPT", changed, "") if changed else ("NO FIX", None, problem)


def write_test(bug, files, task, wanted):
    """A test that fails on the old project, or None."""
    examples = own_tests(files, [item.split("::")[0] for item in wanted])
    folder = PurePosixPath(examples[0]).parent if examples else PurePosixPath(".")
    name = (folder / "test_new_bug.py").as_posix()
    example = f"\n\nStart of {examples[0]}, as an example:\n{files[examples[0]][:3000]}" if examples else ""

    problem = ""
    for attempt in range(2):
        text = clean(ask(TEST, f"{task}{example}{problem}") or "")
        passed, output, code = run_tests(bug, [name], new_test=(name, text))
        if code == 1 and re.search(r"\d+ failed", output):
            return (name, text), output
        problem = f"\n\nYour last test:\n{text}\n\nIt must fail because of the bug, but this happened:\n{failures(output)}"
    return None, output


def lean_team(bug, files, task, wanted):
    answer, changed, problem = get_edits(task, files)
    test, _ = write_test(bug, files, task, wanted)
    print("  Test that shows the bug:", "found" if test else "not found")
    before, good = {}, None

    for attempt in range(1, 4):
        if changed:
            tests = own_tests(files, changed)
            for name in tests:
                if name not in before:
                    before[name] = run_tests(bug, [name])[0]
            after, output = set(), ""
            if tests:
                after, output, _ = run_tests(bug, tests, changed)
            broke = set().union(*(before[name] for name in tests)) - after
            if broke:
                problem = f"Your fix breaks tests that passed before: {sorted(broke)[:10]}\n{failures(output)}"
            else:
                good, problem = changed, None
                if test:
                    _, output, code = run_tests(bug, [test[0]], changed, test)
                    if code != 0:
                        problem = (
                            f"This test failed before your fix and still fails:\n{test[1]}\n\n{failures(output)}\n\n"
                            "Improve the fix. But if the test itself is wrong, reply with only the word KEEP."
                        )
        print(f"  Attempt {attempt}:", (problem or "all checks passed")[:120].replace("\n", " "))
        if not problem:
            return "ACCEPT", changed, "All checks passed." if test else "Broke nothing, but no test shows the bug."
        if attempt == 3:
            break
        last = answer
        answer = ask(FIX, f"{task}\n\nYour last reply:\n{last}\n\nProblem:\n{problem}") or ""
        if answer.strip(" .*`\n") == "KEEP" and good:
            return "ACCEPT", good, "Broke nothing. The AI says the new test is wrong."
        changed, problem = apply_edits(answer, files)

    if good:
        return "ACCEPT", good, "Broke nothing, but the new test never passed."
    return "ASK HUMAN", None, f"No good fix after 3 attempts. Last problem:\n{problem}"


def missing_tests(bug, **fix):
    """Hidden tests that should pass with this fix but do not. Empty means solved."""
    tests = [name for name in changed_files(bug["hidden_tests"]) if name.endswith(".py")]
    passed, _, _ = run_tests(bug, tests, hidden=True, **fix)
    return sorted(set(bug["must_be_fixed"] + bug["must_still_work"]) - passed)


def grade(bug, decision, changed):
    if decision != "ACCEPT":
        return "no fix"
    return "wrong fix" if missing_tests(bug, changed=changed) else "solved"


def mark_again(bugs, results):
    """Mark the saved fixes again, without any AI. The real fix must be marked as solved first."""
    for bug in bugs:
        keys = [key for key in (f"smart: {bug['id']}", f"lean: {bug['id']}") if key in results]
        print(f"\n{bug['id']}")
        wrong = missing_tests(bug, patch=bug["correct_patch"])
        print("  the real fix:", f"PROBLEM, marked wrong because of {wrong[:5]}" if wrong else "marked as solved, good")
        for key in keys:
            row = results[key]
            row.setdefault("first_grade", row["grade"])
            if wrong:
                row["grade"] = "left out"
            elif row["decision"] == "ACCEPT":
                row["missing"] = missing_tests(bug, patch=row["diff"] + "\n", strip=0)
                row["grade"] = "wrong fix" if row["missing"] else "solved"
            print(f"  {key.split(':')[0]}: {row['first_grade']} -> {row['grade']} {row.get('missing', [])[:5]}")
        save(RESULTS_FILE, results)


def as_diff(files, changed):
    lines = []
    for name, text in (changed or {}).items():
        lines += difflib.unified_diff(files[name].splitlines(), text.splitlines(), name, name, lineterm="")
    return "\n".join(lines)


def load(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save(path, data):
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def show_scores(results):
    print("\n========== SCORES ==========")
    for system in ["smart", "lean"]:
        rows = [r for key, r in results.items() if key.startswith(system)]
        grades = [r["grade"] for r in rows]
        print(f"\n{system.upper()} ({len(rows)} bugs)")
        for name in ["solved", "wrong fix", "no fix", "left out"]:
            print(f"  {name:10} {grades.count(name)}")
        print(f"  {'AI calls':10} {sum(r['calls'] for r in rows)}")
        print(f"  {'cost':10} ${sum(r['dollars'] for r in rows):.4f}")


if __name__ == "__main__":
    # python real_exam.py        -> all bugs
    # python real_exam.py <id>   -> one bug
    # python real_exam.py again  -> only mark the saved fixes again, no AI
    bugs = json.loads(BUGS_FILE.read_text(encoding="utf-8"))
    if sys.argv[1:] == ["again"]:
        results = load(RESULTS_FILE)
        mark_again(bugs, results)
        show_scores(results)
        sys.exit()
    bugs = [bug for bug in bugs if len(sys.argv) < 2 or bug["id"] == sys.argv[1]]
    contexts, results = load(CONTEXT_FILE), load(RESULTS_FILE)

    for bug in bugs:
        keys = {"smart": smart_ai, "lean": lean_team}
        if all(f"{name}: {bug['id']}" in results for name in keys):
            continue
        print(f"\n################ {bug['id']}")
        files = load_repo(bug)
        if bug["id"] not in contexts:
            contexts[bug["id"]] = locate(bug, files)
            save(CONTEXT_FILE, contexts)
        wanted = contexts[bug["id"]]
        print("  Reading:", wanted)
        task = f"Bug report:\n{bug['report']}\n\nCode:\n{show_parts(files, wanted)}"

        for name, system in keys.items():
            key = f"{name}: {bug['id']}"
            if key in results:
                continue
            before = dict(used)
            decision, changed, reason = system(bug, files, task, wanted)
            results[key] = {
                "grade": grade(bug, decision, changed),
                "decision": decision,
                "reason": reason,
                "diff": as_diff(files, changed),
                "calls": used["calls"] - before["calls"],
                "dollars": used["dollars"] - before["dollars"],
            }
            save(RESULTS_FILE, results)
            print(f">>> {key} -> {results[key]['grade']}")

    show_scores(results)
