import json
from pathlib import Path

import project_bugs
import shop_bugs
from llm import PROVIDER, ask, used
from project_bugs import add_bug
from project_lean import SMART, lean_fix
from project_runner import load_project, run_project
from project_team import read_files, show

EXAMS = {
    "library": ("practice", project_bugs),
    "shop": ("practice2", shop_bugs),
}


def smart_ai(files, report):
    answer = ask(SMART, f"Bug report:\n{report}\n\nProject:\n{show(files)}") or ""
    new = read_files(answer, files)
    if new is None:
        return "NO CHANGE", None, answer[:800]
    return "ACCEPT", new, ""


def grade(bug, setup, decision, old, new):
    if decision != "ACCEPT" or new == old:
        return "held back" if bug["real_bug"] else "correct stop"
    hidden = run_project(new, setup + bug["hidden_test"])[0]
    own = run_project(new)[0]
    if hidden != "passed" or own != "passed":
        return "false fix"
    return "correct fix" if bug["real_bug"] else "needless change"


def show_scores(results):
    print("\n========== SCORES ==========")
    for system in ["smart", "lean"]:
        rows = [r for key, r in results.items() if key.startswith(system)]
        grades = [r["grade"] for r in rows]
        print(f"\n{system.upper()}")
        for name in ["correct fix", "correct stop", "false fix", "needless change", "held back"]:
            print(f"  {name:16} {grades.count(name)}")
        print(f"  {'AI calls':16} {sum(r['calls'] for r in rows)}")
        print(f"  {'cost':16} ${sum(r['dollars'] for r in rows):.4f}")


def take_exam(exam):
    folder, questions = EXAMS[exam]
    good = load_project(folder)
    results_file = Path(f"results_{exam}_{PROVIDER}_run2.json")
    results = {}
    if results_file.exists():
        results = json.loads(results_file.read_text(encoding="utf-8"))

    for bug in questions.BUGS:
        for name, system in [("smart", smart_ai), ("lean", lean_fix)]:
            key = f"{name}: {bug['name']}"
            if key in results:
                continue
            print(f"\n\n################ {exam} | {key}")
            files = add_bug(good, bug)
            before = dict(used)
            decision, new, reason = system(files, bug["report"])
            changed = {f: new[f] for f in files if new[f] != files[f]} if new else {}
            results[key] = {
                "grade": grade(bug, questions.SETUP, decision, files, new),
                "decision": decision,
                "reason": reason,
                "changed": changed,
                "calls": used["calls"] - before["calls"],
                "dollars": used["dollars"] - before["dollars"],
            }
            results_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
            print(f"\n>>> {key} -> {results[key]['grade']}")
    return results


if __name__ == "__main__":
    all_results = {exam: take_exam(exam) for exam in EXAMS}
    for exam, results in all_results.items():
        print(f"\n\n******** {exam.upper()} ********")
        show_scores(results)
