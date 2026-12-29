import subprocess
import tempfile
from pathlib import Path


def clean(text):
    lines = text.splitlines()
    kept = [line for line in lines if not line.strip().startswith("```")]
    return "\n".join(kept)


def run_test(code, test):
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "test_bug.py"
        file.write_text(clean(code) + "\n\n" + clean(test), encoding="utf-8")

        command = [
            "docker", "run", "--rm",
            "--network", "none",
            "--memory", "512m",
            "--cpus", "1",
            "--pids-limit", "100",
            "--mount", f"type=bind,source={folder},target=/work,readonly",
            "bugfixer-sandbox",
            "timeout", "-k", "5", "30",
            "python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_bug.py",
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
    buggy = "def add(a, b): return a - b"
    fixed = "def add(a, b): return a + b"
    test = "def test_add():\n    assert add(2, 3) == 5"
    internet = "import urllib.request\ndef test_net():\n    urllib.request.urlopen('https://example.com', timeout=5)"

    print("Buggy code:", run_test(buggy, test)[0])
    print("Fixed code:", run_test(fixed, test)[0])
    print("Internet test:", run_test(fixed, internet)[0])