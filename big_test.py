"""The big test: three AI agents and a choice by code, against the older versions.

python big_test.py pick                 picks the new bugs for the final test (no Docker, no AI)
python big_test.py run practice <id>    runs one bug that we already know
python big_test.py run final <id>       runs one new bug
python big_test.py score practice       shows the scores (or: score final)
"""
import json
import math
import random
import sys
from pathlib import Path

import real_bugs
from agent import agent_team
from fair_test import patiently
from llm import extra, used
from real_bugs import check, download, pick
from real_exam import as_diff, grade, lean_team, load, locate, save, smart_ai
from real_plus import MOST_LETTERS
from real_repo import load_repo, show_parts

KNOWN = [Path("real_bugs.json"), Path("fair_bugs.json")]
NEW_BUGS = Path("big_bugs.json")
LEFT_OUT = ["scikit-learn__scikit-learn-25232", "astropy__astropy-14309"]  # the real fix could not be marked
SYSTEMS = {
    "smart": "Smart single AI",
    "think": "Smart single AI that thinks longer",
    "lean": "Lean team",
    "team": "Agent team",
}
HOW_MANY, MOST_PER_REPO = 40, 10
FINAL_BUGS = 20  # only the first ones are used, to save money. Set before any result was seen.


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def bugs_of(part):
    if part == "practice":
        known = [bug for path in KNOWN for bug in read(path) if bug["id"] not in LEFT_OUT]
        return known[1::3]  # every third one, to save money. Round 1 used known[::3].
    return read(NEW_BUGS)[:FINAL_BUGS]


def pick_new():
    """The same rules as before, but more bugs, and none that we already know."""
    known = {bug["id"] for path in KNOWN for bug in read(path)}
    real_bugs.HOW_MANY, real_bugs.MOST_PER_REPO = HOW_MANY, MOST_PER_REPO
    for dataset in real_bugs.DATASETS:
        try:
            return pick([row for row in download(dataset) if row["instance_id"] not in known])
        except OSError as error:
            print(f"Could not read {dataset}: {error}")
    sys.exit("No data. Check the internet connection and try again.")


def think(bug, files, task, wanted):
    """The smart AI with as much thinking as the agents get, so that the comparison is fair."""
    extra["reasoning"] = {"effort": "high"}
    try:
        return smart_ai(bug, files, task, wanted)
    finally:
        del extra["reasoning"]


def run(part, bug):
    folder = Path(f"big_answers_{part}")
    folder.mkdir(exist_ok=True)
    path = folder / f"{bug['id']}.json"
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
    task = f"Bug report:\n{bug['report']}\n\nCode:\n{show_parts(files, wanted)[:MOST_LETTERS]}"

    for name, system in {"smart": smart_ai, "think": think, "lean": lean_team}.items():
        if name in answer:
            continue
        print(f"\n--- {name}")
        before = dict(used)
        decision, changed, reason = patiently(lambda: system(bug, files, task, wanted))
        answer[name] = {
            "grade": grade(bug, decision, changed),
            "reason": reason,
            "diff": as_diff(files, changed),
            "calls": used["calls"] - before["calls"],
            "dollars": used["dollars"] - before["dollars"],
        }
        save(path, answer)
        print(f">>> {name}: {answer[name]['grade']}")

    if "team" not in answer:
        print("\n--- team")
        decision, changed, reason, runs = agent_team(bug, files)
        # The hidden tests are only used from here on, after the team has decided.
        answer["agents"] = [{
            "grade": grade(bug, "ACCEPT" if single["changed"] else "", single["changed"]),
            "diff": as_diff(files, single["changed"]),
            "test": single["test"],
            "calls": single["calls"],
            "dollars": single["dollars"],
        } for single in runs]
        answer["team"] = {
            "grade": grade(bug, decision, changed),
            "reason": reason,
            "diff": as_diff(files, changed),
            "calls": sum(single["calls"] for single in runs),
            "dollars": sum(single["dollars"] for single in runs),
        }
        for number, single in enumerate(runs, 1):
            log = single["log"]
            log = log if len(log) < 40_000 else log[:15_000] + "\n\n[...]\n\n" + log[-25_000:]
            (folder / f"{bug['id']}-agent{number}.txt").write_text(log, encoding="utf-8")
        save(path, answer)
        print(">>> agents:", [single["grade"] for single in answer["agents"]])
        print(f">>> team: {answer['team']['grade']}. {reason}")


def compare(ours, theirs):
    """Is the difference more than luck? ours and theirs are lists of 0 and 1 for the same bugs."""
    wins = sum(a > b for a, b in zip(ours, theirs))
    losses = sum(a < b for a, b in zip(ours, theirs))
    total = wins + losses
    chance = min(1, 2 * sum(math.comb(total, k) for k in range(max(wins, losses), total + 1)) / 2 ** total) if total else 1
    dice, gaps = random.Random(2027), []
    for _ in range(10_000):
        sample = dice.choices(range(len(ours)), k=len(ours))
        gaps.append(sum(ours[i] - theirs[i] for i in sample) / len(ours) * 100)
    gaps.sort()
    return f"won {wins}, lost {losses}, p = {chance:.3f}, difference between {gaps[250]:+.0f} and {gaps[9749]:+.0f} points (95%)"


def score(part):
    bugs = bugs_of(part)
    results = {bug["id"]: load(Path(f"big_answers_{part}") / f"{bug['id']}.json") for bug in bugs}
    print(f"## Big test: {part}\n\n| Bug | " + " | ".join(SYSTEMS) + " | single agents |\n|---" + "|---" * (len(SYSTEMS) + 1) + "|")
    for name, answer in results.items():
        state = "left out" if answer.get("check", "OK") != "OK" else "did not finish"
        cells = [answer.get(system, {}).get("grade", state) for system in SYSTEMS]
        print(f"| {name} | " + " | ".join(cells) + f" | {', '.join(single['grade'] for single in answer.get('agents', []))} |")

    # Only bugs that all systems finished count, so that the comparison is fair.
    complete = [answer for answer in results.values() if all(system in answer for system in SYSTEMS)]
    print(f"\nBugs that count: {len(complete)} of {len(bugs)}\n")
    if not complete:
        return
    solved = {system: [int(answer[system]["grade"] == "solved") for answer in complete] for system in SYSTEMS}
    print("| System | Solved | AI calls | Cost |\n|---|---|---|---|")
    for system, title in SYSTEMS.items():
        rows = [answer[system] for answer in complete]
        print(f"| {title} | {sum(solved[system])} of {len(rows)} | {sum(row['calls'] for row in rows)} | ${sum(row['dollars'] for row in rows):.2f} |")
    agents = [[single["grade"] == "solved" for single in answer["agents"]] for answer in complete]
    print(f"\nOne agent alone, average: {sum(sum(row) / len(row) for row in agents):.1f} of {len(agents)}")
    print(f"At least one of the three agents was right: {sum(any(row) for row in agents)} of {len(agents)}\n")
    for system in ("smart", "think", "lean"):
        print(f"- Agent team against {SYSTEMS[system].lower()}: {compare(solved['team'], solved[system])}")


if __name__ == "__main__":
    words = sys.argv[1:]
    if words == ["pick"]:
        if NEW_BUGS.exists():
            sys.exit("The bugs are already picked. They must not change.")
        NEW_BUGS.write_text(json.dumps(pick_new(), indent=2), encoding="utf-8")
        names = [bug["id"] for bug in read(NEW_BUGS)]
        print(f"{len(names)} new bugs:", *names, sep="\n  ")
    elif len(words) < 2 or words[0] not in ("run", "score", "list") or words[1] not in ("practice", "final"):
        sys.exit(__doc__)
    elif words[1] == "final" and not NEW_BUGS.exists():
        sys.exit("Pick the new bugs first: python big_test.py pick")
    elif words[0] == "list":  # for GitHub
        print(json.dumps([bug["id"] for bug in bugs_of(words[1])]))
    elif words[0] == "score":
        score(words[1])
    else:
        todo = [bug for bug in bugs_of(words[1]) if words[2:] == [bug["id"]]]
        if not todo:
            sys.exit("Which bug? For example: python big_test.py run practice " + bugs_of("practice")[0]["id"])
        run(words[1], todo[0])
