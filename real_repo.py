"""Everything that happens inside a real project: reading files, changing them, running tests."""
import ast
import io
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

from real_bugs import image

SHOW_WHOLE_FILE = 30_000  # letters; from bigger files we only show the chosen parts


def docker(bug, folder, command):
    return subprocess.run([
        "docker", "run", "--rm", "--network", "none", "--memory", "4g", "--pids-limit", "1000",
        "--mount", f"type=bind,source={folder},target=/work,readonly",
        image(bug), "bash", "-c", command,
    ], capture_output=True)


def load_repo(bug):
    """All Python files of the project, as a dictionary of name and text."""
    with tempfile.TemporaryDirectory() as folder:
        result = docker(bug, folder, "cd /testbed && git ls-files -z '*.py' | tar --null -T - -cf -")
    if result.returncode != 0:
        raise RuntimeError("Could not read the project:\n" + result.stderr.decode(errors="replace")[-500:])
    files = {}
    with tarfile.open(fileobj=io.BytesIO(result.stdout)) as archive:
        for member in archive:
            if member.isfile():
                try:
                    files[member.name] = archive.extractfile(member).read().decode("utf-8")
                except UnicodeDecodeError:
                    pass
    return files


def is_test(name):
    path = PurePosixPath(name)
    return (
        path.name.startswith("test_") or path.name.endswith("_test.py") or path.name == "conftest.py"
        or any(part in ("test", "tests", "testing") for part in path.parts[:-1])
    )


def parts(text):
    """Names of functions, classes and methods, with their first and last line."""
    found = {}

    def look(nodes, before):
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                start = min([node.lineno] + [item.lineno for item in node.decorator_list])
                found.setdefault(before + node.name, (start, node.end_lineno))
                if isinstance(node, ast.ClassDef):
                    look(node.body, before + node.name + ".")

    try:
        look(ast.parse(text).body, "")
    except SyntaxError:
        pass
    return found


def show_parts(files, wanted):
    """Small files completely, big files only the wanted parts."""
    by_file = {}
    for item in wanted:
        name, _, part = item.partition("::")
        by_file.setdefault(name, []).append(part)

    shown = []
    for name, names in by_file.items():
        text = files[name]
        if len(text) <= SHOW_WHOLE_FILE:
            shown.append(f"FILE: {name} (complete)\n{text}")
            continue
        lines, places = text.splitlines(), parts(text)
        for part in names:
            if part in places:
                start, end = places[part]
                shown.append(f"FILE: {name} (only {part})\n" + "\n".join(lines[start - 1:end]))
    return "\n\n".join(shown)


EDIT = re.compile(r"<{5,} *FIND[^\n]*\n(.*?)\n?={5,}[^\n]*\n(.*?)\n?>{5,} *REPLACE", re.DOTALL)


def apply_edits(answer, files):
    """Carry out the edits in an AI reply. Returns (changed files, None) or (None, problem)."""
    changed = {}
    for block in re.split(r"(?m)^[*`# ]*FILE: *", answer)[1:]:
        name = block.split("\n")[0].split(" (")[0].strip(" *`")
        edits = EDIT.findall(block)
        if not edits:
            continue
        if name not in files:
            return None, f"There is no file called {name}."
        if is_test(name):
            return None, f"{name} is a test file. Do not change tests."
        text = changed.get(name, files[name])
        for find, replace in edits:
            count = text.count(find) if find.strip() else 0
            if count != 1:
                return None, f"In {name}, this FIND text appears {count} times. It must appear exactly once:\n{find[:500]}"
            text = text.replace(find, replace)
        try:
            ast.parse(text)
        except SyntaxError as error:
            return None, f"{name} is not valid Python any more: {error}"
        changed[name] = text
    changed = {name: text for name, text in changed.items() if text != files[name]}
    if not changed:
        return None, "No usable edit found. Follow the form exactly."
    return changed, None


def own_tests(files, names):
    """The project's own test files for these files, found by name: colors.py -> test_colors.py"""
    wanted = {f"test_{PurePosixPath(name).stem.strip('_')}.py" for name in names}
    return [name for name in files if PurePosixPath(name).name in wanted][:4]


def run_tests(bug, test_files, changed=None, new_test=None, hidden=False, patch="", strip=1):
    """Run test files on the project. Returns the names of passed tests, the output and the exit code.

    The fix is either a dictionary of changed files or a patch.
    """
    command = "source /opt/miniconda3/bin/activate testbed\ncd /testbed\ncp -r /work/files/. /testbed/\n"
    if hidden:
        command += "git apply /work/tests.patch || exit 90\n"
    if patch:
        command += f"git apply -p{strip} /work/fix.patch || exit 91\n"
    names = " ".join(f"'{name}'" for name in test_files)
    command += "echo PROJECT_READY\n"
    # A also lists names printed inside tests, and the official answers of pytest's own bugs count
    # those. Very old versions ignore A, so f, E and p are there as well.
    option = "-rAfEp" if hidden else "-rfEp"
    command += f"timeout -k 5 900 python -m pytest {option} --tb=short -p no:cacheprovider {names}\n"

    with tempfile.TemporaryDirectory() as folder:
        everything = dict(changed or {})
        if new_test:
            everything[new_test[0]] = new_test[1]
        (Path(folder) / "files").mkdir()
        for name, text in everything.items():
            path = Path(folder) / "files" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())  # bytes: Windows must not change line endings
        if hidden:
            (Path(folder) / "tests.patch").write_bytes(bug["hidden_tests"].encode())
        (Path(folder) / "fix.patch").write_bytes(patch.encode())
        result = docker(bug, folder, command)

    output = (result.stdout + result.stderr).decode("utf-8", errors="replace")
    if "PROJECT_READY" not in output:  # Docker stopped or the project did not open: not the fix's fault
        raise RuntimeError("The tests could not start. Is Docker running?\n" + output[-1000:])
    passed = {line.split()[1] for line in output.splitlines() if line.startswith("PASSED ")}
    return passed, output, result.returncode
