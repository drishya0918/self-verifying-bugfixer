import json
from pathlib import Path

from final_bugs import BUGS
from llm import PROVIDER, ask
from main import fix_bug
from runner import run_test, clean

RESULTS_FILE = Path(f"results_final_{PROVIDER}.json")

SINGLE = """You are a careful programmer. Fix only the reported bug and change as
little as possible. Reply with only the full corrected code.
If the code is already correct, reply with only the word NO_BUG."""


def single_ai(code, report):
    answer = ask(SINGLE, f"Code:\n{code}\n\nBug report:\n{report}")
    if "NO_BUG" in answer:
        return "NO CHANGE", None
    return "ACCEPT", answer


def team(code, report):
    decision, fix, reason = fix_bug(code, report)
    return decision, fix


def grade(bug, decision, fix):
    if decision != "ACCEPT":
        return "held back" if bug["real_bug"] else "correct stop"
    if not bug["real_bug"]:
        if clean(fix).strip() == bug["code"].strip():
            return "correct stop"
        result, details = run_test(fix, bug["hidden_test"])
        return "needless change" if result == "passed" else "false fix"
    result, details = run_test(fix, bug["hidden_test"])
    return "correct fix" if result == "passed" else "false fix"


def show_scores(results):
    print("\n========== SCORES ==========")
    for system in ["single", "team"]:
        grades = [r["grade"] for key, r in results.items() if key.startswith(system)]
        correct = grades.count("correct fix")
        false = grades.count("false fix")
        submitted = correct + false
        print(f"\n{system.upper()}")
        print("  Correct fixes:", correct)
        print("  False fixes:  ", false)
        print("  Needless:     ", grades.count("needless change"))       
        print("  Held back:    ", grades.count("held back"))
        print("  Correct stops:", grades.count("correct stop"))
        if submitted:
            print(f"  False-fix rate: {false / submitted:.0%}")


if __name__ == "__main__":
    results = {}
    if RESULTS_FILE.exists():
        results = json.loads(RESULTS_FILE.read_text())

    for bug in BUGS:
        for name, system in [("single", single_ai), ("team", team)]:
            key = f"{name}: {bug['name']}"
            if key in results:
                continue
            decision, fix = system(bug["code"], bug["report"])
            results[key] = {"grade": grade(bug, decision, fix), "decision": decision, "fix": fix}
            RESULTS_FILE.write_text(json.dumps(results, indent=2))
            print(f"\n>>> {key} -> {results[key]['grade']}")

    show_scores(results)