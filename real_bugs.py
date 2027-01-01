"""Picks 10 real GitHub bugs from SWE-bench Verified and checks that they run here."""
import json
import random
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

BUGS_FILE = Path("real_bugs.json")
DATASETS = ["SWE-bench/SWE-bench_Verified", "princeton-nlp/SWE-bench_Verified"]

# Our rules for picking, fixed before we have seen any bug.
REPOS = [  # projects whose tests run with pytest and need no internet
    "astropy/astropy", "matplotlib/matplotlib", "mwaskom/seaborn", "pallets/flask",
    "pydata/xarray", "pylint-dev/pylint", "pytest-dev/pytest", "scikit-learn/scikit-learn",
]
DIFFICULTY = "<15 min fix"
HOW_MANY = 10
MOST_PER_REPO = 3
SEED = 2027


def download(dataset):
    rows, total = [], 1
    while len(rows) < total:
        query = urllib.parse.urlencode({
            "dataset": dataset, "config": "default", "split": "test",
            "offset": len(rows), "length": 100,
        })
        with urllib.request.urlopen(f"https://datasets-server.huggingface.co/rows?{query}", timeout=60) as page:
            data = json.load(page)
        if not data["rows"]:
            break
        total = data["num_rows_total"]
        rows += [item["row"] for item in data["rows"]]
    return rows


def changed_files(patch):
    return [line[6:].strip() for line in patch.splitlines() if line.startswith("+++ b/")]


def as_list(value):
    return json.loads(value) if isinstance(value, str) else list(value)


def pick(rows):
    rows = sorted(rows, key=lambda row: row["instance_id"])
    random.Random(SEED).shuffle(rows)
    chosen, per_repo = [], {}
    for row in rows:
        repo = row["repo"]
        if repo not in REPOS or row["difficulty"] != DIFFICULTY or per_repo.get(repo, 0) >= MOST_PER_REPO:
            continue
        per_repo[repo] = per_repo.get(repo, 0) + 1
        chosen.append({
            "id": row["instance_id"],
            "repo": repo,
            "report": row["problem_statement"],
            "correct_patch": row["patch"],
            "hidden_tests": row["test_patch"],
            "must_be_fixed": as_list(row["FAIL_TO_PASS"]),
            "must_still_work": as_list(row["PASS_TO_PASS"]),
        })
        if len(chosen) == HOW_MANY:
            break
    return chosen


def image(bug):
    return f"swebench/sweb.eval.x86_64.{bug['id'].replace('__', '_1776_')}:latest".lower()


def run_hidden_tests(bug, fix=""):
    """Run the hidden tests on the real project, with a fix if there is one."""
    files = " ".join(f"'{name}'" for name in changed_files(bug["hidden_tests"]) if name.endswith(".py"))
    script = "source /opt/miniconda3/bin/activate testbed\ncd /testbed\n"
    script += "git apply /work/tests.patch || exit 90\n"
    if fix:
        script += "git apply /work/fix.patch || exit 91\n"
    script += f"timeout -k 5 900 python -m pytest -rAfEp --tb=short -p no:cacheprovider {files}\n"

    with tempfile.TemporaryDirectory() as folder:
        # Bytes, so that Windows does not change the line endings.
        (Path(folder) / "tests.patch").write_bytes(bug["hidden_tests"].encode())
        (Path(folder) / "fix.patch").write_bytes(fix.encode())
        (Path(folder) / "run.sh").write_bytes(script.encode())
        result = subprocess.run([
            "docker", "run", "--rm", "--network", "none", "--memory", "4g", "--pids-limit", "1000",
            "--mount", f"type=bind,source={folder},target=/work,readonly",
            image(bug), "bash", "/work/run.sh",
        ], capture_output=True, encoding="utf-8", errors="replace")

    passed = set()
    for line in result.stdout.splitlines():
        if line.startswith("PASSED "):
            passed.add(line.split()[1])
    return passed, result


def check(bug):
    """The hidden tests must fail before the real fix and pass after it."""
    print(f"\n{bug['id']}\nDownloading the project (about 1 GB, only the first time)...")
    if subprocess.run(["docker", "pull", image(bug)]).returncode != 0:
        return "PROBLEM: the download failed"

    before, _ = run_hidden_tests(bug)
    after, result = run_hidden_tests(bug, bug["correct_patch"])
    need, keep = set(bug["must_be_fixed"]), set(bug["must_still_work"])
    print(f"  Broken tests passing before the real fix: {len(need & before)} of {len(need)}")
    print(f"  Broken tests passing after the real fix:  {len(need & after)} of {len(need)}")
    print(f"  Other tests passing after the real fix:   {len(keep & after)} of {len(keep)}")
    if not need & before and need <= after and keep <= after:
        return "OK"
    print("  Last lines:\n" + (result.stdout + result.stderr)[-1500:])
    return "PROBLEM: see above"


if __name__ == "__main__":
    if not BUGS_FILE.exists():
        rows = []
        for dataset in DATASETS:
            try:
                rows = download(dataset)
                break
            except OSError as error:
                print(f"Could not read {dataset}: {error}")
        if not rows:
            sys.exit("No data. Check your internet connection and try again.")
        BUGS_FILE.write_text(json.dumps(pick(rows), indent=2), encoding="utf-8")

    bugs = json.loads(BUGS_FILE.read_text(encoding="utf-8"))
    print(f"{len(bugs)} bugs picked:")
    for bug in bugs:
        print("  " + bug["id"])

    # python real_bugs.py        -> only the first bug
    # python real_bugs.py all    -> every bug
    # python real_bugs.py <id>   -> that bug
    wanted = sys.argv[1] if len(sys.argv) > 1 else bugs[0]["id"]
    todo = [bug for bug in bugs if wanted in ("all", bug["id"])]
    if not todo:
        sys.exit(f"There is no bug called {wanted}.")
    answers = {bug["id"]: check(bug) for bug in todo}
    print()
    for name, answer in answers.items():
        print(f"{name:35} {answer}")
    if any(answer != "OK" for answer in answers.values()):
        sys.exit(1)
