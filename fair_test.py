"""The fair test: 10 new bugs, one run, nothing changed afterwards.

python fair_test.py pick         picks new bugs (no Docker, no AI)
python fair_test.py run <id>     runs one bug with all three systems
python fair_test.py score        puts the answers together and shows the scores
"""
import json
import sys
import time
from pathlib import Path

import real_bugs
from llm import PROVIDER, used
from real_bugs import BUGS_FILE, check, download, pick
from real_exam import as_diff, grade, lean_team, load, locate, save, smart_ai
from real_plus import MOST_LETTERS, plus_team
from real_repo import load_repo, show_parts

NEW_BUGS = Path("fair_bugs.json")
ANSWERS = Path("fair_answers")
RESULTS = Path(f"results_fair_{PROVIDER}.json")
SYSTEMS = ["smart", "lean", "plus"]


def pick_new():
    """The same rules as before, without the 10 bugs we already know."""
    known = {bug["id"] for bug in json.loads(BUGS_FILE.read_text(encoding="utf-8"))}
    rows = []
    for dataset in real_bugs.DATASETS:
        try:
            rows = download(dataset)
            break
        except OSError as error:
            print(f"Could not read {dataset}: {error}")
    if not rows:
        sys.exit("No data. Check the internet connection and try again.")
    return pick([row for row in rows if row["instance_id"] not in known])


def solve(name, bug, files, task, wanted):
    if name == "smart":
        return smart_ai(bug, files, task, wanted)
    if name == "lean":
        return lean_team(bug, files, task, wanted)
    return plus_team(bug, files, wanted)


def patiently(action):
    """Internet and provider problems are not the AI's fault: wait and try again."""
    for attempt in range(4):
        try:
            return action()
        except Exception as error:
            print(f"  Problem ({type(error).__name__}): {str(error)[:300]}")
            if attempt == 3:
                raise
            time.sleep(60)


def run(bug):
    ANSWERS.mkdir(exist_ok=True)
    path = ANSWERS / f"{bug['id']}.json"
    answer = load(path)

    if "check" not in answer:
        answer["check"] = check(bug)
        save(path, answer)
    print("Check:", answer["check"])
    if answer["check"] != "OK":
        return  # the real fix does not work here, so no system can be marked

    files = load_repo(bug)
    if "wanted" not in answer:
        answer["wanted"] = patiently(lambda: locate(bug, files))
        save(path, answer)
    wanted = answer["wanted"]
    print("Reading:", wanted)
    task = f"Bug report:\n{bug['report']}\n\nCode:\n{show_parts(files, wanted)[:MOST_LETTERS]}"

    for name in SYSTEMS:
        if name in answer:
            continue
        print(f"\n--- {name}")
        before = dict(used)
        decision, changed, reason = patiently(lambda: solve(name, bug, files, task, wanted))
        answer[name] = {
            "grade": grade(bug, decision, changed),
            "decision": decision,
            "reason": reason,
            "diff": as_diff(files, changed),
            "calls": used["calls"] - before["calls"],
            "dollars": used["dollars"] - before["dollars"],
        }
        save(path, answer)
        print(f">>> {name}: {bug['id']} -> {answer[name]['grade']}")


def score(bugs):
    results = {bug["id"]: load(ANSWERS / f"{bug['id']}.json") for bug in bugs}
    save(RESULTS, results)
    print("| Bug | " + " | ".join(SYSTEMS) + " |\n|---|" + "---|" * len(SYSTEMS))
    for name, answer in results.items():
        if answer.get("check") != "OK":
            cells = ["left out"] * len(SYSTEMS) if "check" in answer else ["did not run"] * len(SYSTEMS)
        else:
            cells = [answer.get(system, {}).get("grade", "did not finish") for system in SYSTEMS]
        print(f"| {name} | " + " | ".join(cells) + " |")

    # Only bugs that all systems finished count, so that the comparison is fair.
    complete = [answer for answer in results.values() if all(system in answer for system in SYSTEMS)]
    print(f"\nBugs that count: {len(complete)} of {len(bugs)}\n")
    for system in SYSTEMS:
        rows = [answer[system] for answer in complete]
        solved = sum(row["grade"] == "solved" for row in rows)
        print(f"{system}: solved {solved} of {len(rows)}, {sum(row['calls'] for row in rows)} AI calls, ${sum(row['dollars'] for row in rows):.4f}")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "pick":
        if NEW_BUGS.exists():
            sys.exit("The bugs are already picked. They must not change.")
        NEW_BUGS.write_text(json.dumps(pick_new(), indent=2), encoding="utf-8")

    if what not in ("pick", "run", "score") or not NEW_BUGS.exists():
        sys.exit(__doc__)
    bugs = json.loads(NEW_BUGS.read_text(encoding="utf-8"))
    if what == "pick":
        print(f"{len(bugs)} new bugs:", *[bug["id"] for bug in bugs], sep="\n  ")
    elif what == "run":
        todo = [bug for bug in bugs if sys.argv[2:] == [bug["id"]]]
        if not todo:
            sys.exit("Which bug? For example: python fair_test.py run " + bugs[0]["id"])
        run(todo[0])
    else:
        score(bugs)
