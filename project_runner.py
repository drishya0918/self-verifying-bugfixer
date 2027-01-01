import subprocess
import tempfile
from pathlib import Path

PROJECT = Path("practice")


def load_project():
    files = {}
    for path in sorted(PROJECT.rglob("*.py")):
        name = path.relative_to(PROJECT).as_posix()
        files[name] = path.read_text(encoding="utf-8")
    return files


def run_project(files, new_test=None):
    with tempfile.TemporaryDirectory() as folder:
        for name, text in files.items():
            path = Path(folder) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

        target = "tests"
        if new_test:
            target = "tests/test_new.py"
            (Path(folder) / target).write_text(new_test, encoding="utf-8")

        command = [
            "docker", "run", "--rm",
            "--network", "none",
            "--memory", "512m",
            "--cpus", "1",
            "--pids-limit", "100",
            "--mount", f"type=bind,source={folder},target=/work,readonly",
            "bugfixer-sandbox",
            "timeout", "-k", "5", "30",
            "python", "-m", "pytest", "-q", "-p", "no:cacheprovider", target,
        ]
        result = subprocess.run(
            command, capture_output=True, encoding="utf-8", errors="replace"
        )

    if result.returncode == 0:
        return "passed", result.stdout
    if result.returncode == 1 and "FAILED" in result.stdout:
        return "failed", result.stdout
    return "error", result.stdout + result.stderr


if __name__ == "__main__":
    files = load_project()
    print("Files:", list(files))
    print("Project tests:", run_project(files)[0])

    good = "from library.dates import days_late\nfrom datetime import date\n\ndef test_new():\n    assert days_late(date(2026, 3, 1), date(2026, 3, 4)) == 3"
    print("Good new test:", run_project(files, good)[0])
    print("Wrong new test:", run_project(files, good.replace("== 3", "== 9"))[0])
