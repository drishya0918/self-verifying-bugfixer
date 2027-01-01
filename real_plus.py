"""The improved team: it searches the project and keeps reading until it has found the cause."""
import json
import re
import sys
import textwrap
from collections import Counter
from pathlib import Path, PurePosixPath

from llm import PROVIDER, ask, used
from project_team import outline
from real_bugs import BUGS_FILE
from real_exam import CONTEXT_FILE, FIX, as_diff, get_edits, grade, load, save
from real_repo import SHOW_WHOLE_FILE, apply_edits, failures, is_test, load_repo, own_tests, parts, run_tests, show_parts
from runner import clean

RESULTS_FILE = Path(f"results_practice2_{PROVIDER}.json")
MOST_LETTERS = 160_000  # of code in one question

EXPLORE = """You look for the cause of a bug in a big Python project. Do not fix it yet.
You get the bug report and the code read so far. The cause is often not where the problem shows
up, so follow the calls, the base classes and the helper functions.
Ask for what you still need, at most 6 lines, each in one of these forms:
READ folder/file.py::function
READ folder/file.py::Class.method
READ folder/file.py
FIND some exact text from the code
When you have read the exact lines that must change, reply with only the word READY."""

TEST = """You are a tester. Write one short pytest test file that shows the bug in the report.
It must fail now and pass once the bug is fixed.
Test what the user wants to work in the end, not how it works inside. If the report shows an
error, the test must expect that the same example works without an error, never the error itself.
Import everything you use. There is no internet. Reply with only the code of the test file."""


class Reader:
    """Remembers what has been read and answers READ and FIND."""

    def __init__(self, files):
        self.files = {name: text for name, text in files.items() if not is_test(name)}
        self.parts = {}
        self.items, self.notes = [], []

    def parts_of(self, name):
        if name not in self.parts:
            self.parts[name] = parts(self.files[name])
        return self.parts[name]

    def text_of(self, name, part):
        if not part:
            return self.files[name]
        start, end = self.parts_of(name)[part]
        return "\n".join(self.files[name].splitlines()[start - 1:end])

    def read(self, item):
        item = item.rstrip(":")
        name, _, part = item.partition("::")
        if name not in self.files:
            same = [other for other in self.files if PurePosixPath(other).name == PurePosixPath(name).name]
            self.notes.append(f"READ {item}: there is no such file. Files with that name: {same[:5]}")
        elif part and part not in self.parts_of(name):
            last = part.split(".")[-1]
            same = [other for other in self.parts_of(name) if other.split(".")[-1] == last]
            self.notes.append(f"READ {item}: not in this file. Similar parts: {same[:5]}")
        elif len(self.files[name]) > SHOW_WHOLE_FILE and len(self.text_of(name, part)) > SHOW_WHOLE_FILE:
            try:
                short = outline(textwrap.dedent(self.text_of(name, part)))
            except SyntaxError:
                short = "(no outline possible)"
            self.notes.append(f"READ {item}: too big, so only its outline. READ single functions from it:\n{short[:25_000]}")
        elif item not in self.items:
            self.items.append(item)

    def find(self, text):
        hits = []
        for name, content in self.files.items():
            if text not in content:
                continue
            places = self.parts_of(name)
            for number, line in enumerate(content.splitlines(), 1):
                if text in line:
                    inside = [part for part, (start, end) in places.items() if start <= number <= end]
                    hits.append(f"{name}::{inside[-1]}: {line.strip()[:150]}" if inside else f"{name}: {line.strip()[:150]}")
        more = f"\n... and {len(hits) - 20} more" if len(hits) > 20 else ""
        self.notes.append(f"FIND {text}: {len(hits)} places\n" + "\n".join(hits[:20]) + more)

    def code(self):
        """Everything read so far. If it gets too long, the oldest is dropped first."""
        items = list(self.items)
        text = show_parts(self.files, items)
        while len(text) > MOST_LETTERS and len(items) > 1:
            items.pop(0)
            text = show_parts(self.files, items)
        return text[:MOST_LETTERS]


def names_in_report(report, reader):
    """Parts of the project whose name appears in the report. No AI: this cannot be made up."""
    found = []
    for path, function in re.findall(r'File "([^"]+\.py)", line \d+, in (\w+)', report):
        for name in reader.files:
            if path.replace("\\", "/").endswith("/" + name):
                found += [f"{name}::{part}" for part in reader.parts_of(name) if part.split(".")[-1] == function]

    # Only words that look like code: some_name, SomeName, name( or .name. Not "line", "test" or "Python".
    words = Counter(
        word for word in re.findall(r"[A-Za-z_]\w{3,}", report)
        if not word.startswith("__") and (
            "_" in word.strip("_") or re.search(r"[a-z][A-Z]", word) or f"{word}(" in report or f".{word}" in report)
    )
    places = {}
    for name in reader.files:
        if re.match(r"(doc|docs|examples|galleries|tutorials|bench\w*|setup\w*\.py)(/|$)", name):
            continue
        for part in reader.parts_of(name):
            last = part.split(".")[-1]
            if last in words:
                places.setdefault(last, []).append(f"{name}::{part}")
    # A name that exists only once or twice in the project says the most.
    for word in sorted(places, key=lambda word: (len(places[word]), -words[word])):
        if len(places[word]) <= 2:
            found += places[word]
    return list(dict.fromkeys(found))


def explore(reader, report, rounds, problem=""):
    for _ in range(rounds):
        notes = "\n\n".join(reader.notes[-8:])
        answer = ask(EXPLORE, f"Bug report:\n{report}\n\nCode read so far:\n{reader.code()}\n\nAnswers:\n{notes}{problem}") or ""
        wishes = re.findall(r"(?m)^[\s\-*`]*(READ|FIND)\s+(.+?)[`\s]*$", answer)[:6]
        if not wishes:
            return
        for kind, text in wishes:
            reader.read(text.split(" ")[0]) if kind == "READ" else reader.find(text.strip("\"'"))


def write_test(bug, files, task, names):
    examples = own_tests(files, names)
    folder = PurePosixPath(examples[0]).parent if examples else PurePosixPath(".")
    name = (folder / "test_new_bug.py").as_posix()
    example = f"\n\nStart of {examples[0]}, as an example:\n{files[examples[0]][:3000]}" if examples else ""
    problem = ""
    for _ in range(2):
        text = clean(ask(TEST, f"{task}{example}{problem}") or "")
        _, output, code = run_tests(bug, [name], new_test=(name, text))
        if code == 1 and re.search(r"\d+ failed", output):
            return name, text
        problem = f"\n\nYour last test:\n{text}\n\nIt must fail because of the bug, but this happened:\n{failures(output)}"
    return None


def plus_team(bug, files, wanted):
    report, reader = bug["report"], Reader(files)
    hints = names_in_report(report, reader)[:6]
    for item in wanted + hints:
        reader.read(item)
    print("  Names from the report:", hints)
    explore(reader, report, rounds=5)
    print("  Read:", reader.items)

    def task():
        return f"Bug report:\n{report}\n\nCode:\n{reader.code()}"

    answer, changed, problem = get_edits(task(), files)
    names = list(changed or dict.fromkeys(item.split("::")[0] for item in reader.items))
    test = write_test(bug, files, task(), names)
    print("  Test that shows the bug:", "found" if test else "not found")
    before, good = {}, None

    for attempt in range(1, 4):
        if changed:
            tests = own_tests(files, changed)
            for name in tests:
                if name not in before:
                    before[name] = run_tests(bug, [name])[0]
            after, output = run_tests(bug, tests, changed)[:2] if tests else (set(), "")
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
        last = f"\n\nYour last reply:\n{answer}\n\nProblem:\n{problem}"
        explore(reader, report, rounds=2, problem=last)
        answer = ask(FIX, task() + last) or ""
        if answer.strip(" .*`\n") == "KEEP" and good:
            return "ACCEPT", good, "Broke nothing. The AI says the new test is wrong."
        changed, problem = apply_edits(answer, files)

    if good:
        return "ACCEPT", good, "Broke nothing, but the new test never passed."
    return "ASK HUMAN", None, f"No good fix after 3 attempts. Last problem:\n{problem}"


if __name__ == "__main__":
    # Practice on the 10 bugs we already know. python real_plus.py <id> runs only one.
    bugs = json.loads(BUGS_FILE.read_text(encoding="utf-8"))
    contexts, results = load(CONTEXT_FILE), load(RESULTS_FILE)
    for bug in bugs:
        if (len(sys.argv) > 1 and bug["id"] != sys.argv[1]) or bug["id"] in results:
            continue
        print(f"\n################ {bug['id']}")
        files = load_repo(bug)
        before = dict(used)
        decision, changed, reason = plus_team(bug, files, contexts[bug["id"]])
        results[bug["id"]] = {
            "grade": grade(bug, decision, changed),
            "decision": decision,
            "reason": reason,
            "diff": as_diff(files, changed),
            "calls": used["calls"] - before["calls"],
            "dollars": used["dollars"] - before["dollars"],
        }
        save(RESULTS_FILE, results)
        print(f">>> {bug['id']} -> {results[bug['id']]['grade']}")

    print("\n========== PRACTICE ==========")
    for name, row in results.items():
        print(f"{name:35} {row['grade']}")
    print("Solved:", sum(row["grade"] == "solved" for row in results.values()), "of", len(results))
