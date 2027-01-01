import json
from pathlib import Path

from final_bugs import BUGS
from llm import PROVIDER, ask
from main import fix_bug
from runner import run_test, clean

RESULTS_FILE = Path(f"results_final_{PROVIDER}_run2.json")

SINGLE = """You are a careful programmer. Fix only the reported bug and change as
little as possible. Reply with only the full corrected code.
If the code is already correct, reply with only the word NO_BUG."""

SMART = """You are a careful programmer. The bug report may be wrong, so check it first:
1. Work out by hand what the code really returns. Does the report describe it correctly?
2. Compare the report with the function's description. Does it ask for something the
   description says should not happen?
If the code is already correct, or the report goes against the description, or you are
not sure, reply with only the word NO_CHANGE.
Otherwise fix only the reported bug and change as little as possible. Keep the first line
and the description exactly as they are, and make sure unusual inputs still work.
Reply with only the full corrected code."""


def single_ai(code, report):
    answer = ask(SINGLE, f"Code:\n{code}\n\nBug report:\n{report}")
    if "NO_BUG" in answer:
        return "NO CHANGE", None, ""
    return "ACCEPT", answer, ""


def smart_ai(code, report):
    answer = ask(SMART, f"Code:\n{code}\n\nBug report:\n{report}")
    if "NO_CHANGE" in answer:
        return "NO CHANGE", None, ""
    return "ACCEPT", answer, ""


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
    for system in ["single", "smart", "team"]:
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
        for name, system in [("single", single_ai), ("smart", smart_ai), ("team", fix_bug)]:
            key = f"{name}: {bug['name']}"
            if key in results:
                continue
            decision, fix, reason = system(bug["code"], bug["report"])
            results[key] = {"grade": grade(bug, decision, fix), "decision": decision, "fix": fix, "reason": reason}
            RESULTS_FILE.write_text(json.dumps(results, indent=2))
            print(f"\n>>> {key} -> {results[key]['grade']}")

    show_scores(results)