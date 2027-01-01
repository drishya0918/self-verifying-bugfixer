"""The AI's workplace: one Docker container with the project, and the tools the AI may use in it."""
import ast
import re
import subprocess

from real_bugs import image
from real_repo import is_test

MOST_SECONDS = 300     # for one command
MOST_LETTERS = 10_000  # of one answer that the AI gets to see
TEST_NAME = "test_reproduce_bug.py"


def tool(name, description, **inputs):
    """Describe one tool in the form the AI service expects. Inputs that end with _ may be left out."""
    return {"type": "function", "function": {
        "name": name,
        "description": description,
        "parameters": {
            "type": "object",
            "properties": {key.rstrip("_"): {"type": kind, "description": text} for key, (kind, text) in inputs.items()},
            "required": [key for key in inputs if not key.endswith("_")],
        },
    }}


TOOLS = [
    tool("print_tree", "List the files and folders in a folder.",
         path=("string", "the folder, for example src"),
         depth_=("integer", "how many levels to show, normally 2")),
    tool("search", "Search the project's files for a text or a regular expression. Shows file, line number and line.",
         query=("string", "what to look for"),
         path_=("string", "the file or folder to search in, normally the whole project")),
    tool("open_file", "Show a part of a file with line numbers, at most 300 lines at once.",
         path=("string", "the file"),
         line_start_=("integer", "the first line, normally 1"),
         line_end_=("integer", "the last line")),
    tool("apply_patch", "Change or create files. The patch must have exactly this form:\n"
         "*** Begin Patch\n*** Update File: folder/file.py\n@@ def name_of_the_function\n"
         " a line that stays the same\n-a line to remove\n+a line to add\n a line that stays the same\n*** End Patch\n"
         "Give about 3 unchanged lines before and after each change, without line numbers. "
         "Start a new file with '*** Add File: folder/file.py' and put + before each of its lines.",
         patch=("string", "the whole patch")),
    tool("exec", "Run a bash command in the project's folder, for example: python -m pytest tests/test_x.py -k name",
         cmd=("string", "the command")),
    tool("check_work", "Check your fix. It runs your test on the old and on the new code, and the project's own tests for the "
         "files that you changed. It only reports tests that passed before your change and fail now."),
]

# Names the AI sometimes uses for the same tools.
OTHER_NAMES = {
    "list_files": "print_tree", "list_dir": "print_tree", "ls": "print_tree",
    "find": "search", "grep": "search", "read_file": "open_file", "cat": "open_file",
    "bash": "exec", "shell": "exec", "run": "exec", "python": "python",
}


def short(text, most=MOST_LETTERS):
    """Keep the start and the end of a long text. The end matters most: that is where errors are."""
    if len(text) <= most:
        return text
    start = most * 2 // 5
    return f"{text[:start]}\n\n... {len(text) - most} letters left out ...\n\n{text[start - most:]}"


class PatchError(Exception):
    """The AI's patch cannot be used. The message tells it why."""


def find_lines(wanted, lines, start):
    """Where the wanted lines are in the file. Exact places first, then places that differ only in spaces."""
    for clean in (str, str.rstrip, str.strip):
        cleaned = [clean(line) for line in wanted]
        places = [
            at for at in range(start, len(lines) - len(wanted) + 1)
            if [clean(line) for line in lines[at:at + len(wanted)]] == cleaned
        ]
        if places:
            return places
    return []


def indent(line):
    return len(line) - len(line.lstrip())


def change_lines(lines, hunk, anchors, hint, start):
    """Carry out one part of a patch. Returns the new lines and the place where the next part may start."""
    anchored = False
    for anchor in anchors:  # a line such as "def name_of_the_function" that comes before the change
        places = [at for at in range(start, len(lines)) if lines[at].strip().startswith(anchor)]
        if not places and not anchored:
            places = [at for at in range(len(lines)) if lines[at].strip().startswith(anchor)]
        if places:
            start, anchored = places[0], True
    old = [line[1:] for line in hunk if line[0] in " -"]
    if not any(line.strip() for line in old):
        raise PatchError("A part of the patch has no unchanged or removed lines, so its place is unknown. "
                         "Add about 3 unchanged lines around it.")
    places = find_lines(old, lines, start)
    if not places:
        places, anchored = find_lines(old, lines, 0), False
    if not places:
        raise PatchError("These lines are not in the file, at least not directly after each other:\n" + "\n".join(old)
                         + "\n\nOpen the file again and copy the lines exactly.")
    if len(places) > 1 and not anchored:
        if hint is None:
            raise PatchError(f"These lines appear {len(places)} times (lines {[at + 1 for at in places[:6]]}):\n" + "\n".join(old)
                             + "\n\nAdd more unchanged lines, or the function's name after @@.")
        places.sort(key=lambda at: abs(at + 1 - hint))
    at = places[0]

    # If the AI's lines have other spaces at the start, move its new lines as well.
    shifts = {indent(real) - indent(line) for real, line in zip(lines[at:], old) if line.strip()}
    if len(shifts) > 1:
        raise PatchError("The spaces at the start of your lines are not the same as in the file. Copy the lines exactly:\n"
                         + "\n".join(lines[at:at + len(old)]))
    shift = shifts.pop()
    result, here = [], at
    for line in hunk:
        if line[0] == "+":
            text = line[1:]
            if text.strip() and shift > 0:
                text = " " * shift + text
            elif text.strip() and shift < 0:
                text = text[min(-shift, indent(text)):]
            result.append(text)
        else:
            if line[0] == " ":
                result.append(lines[here])  # unchanged lines stay as they really are
            here += 1
    return lines[:at] + result + lines[here:], at + len(result)


def read_patch(patch):
    """Split a patch into (kind, file name, its lines)."""
    if "*** Begin Patch" in patch:
        patch = patch.split("*** Begin Patch", 1)[1]
    patch = patch.split("*** End Patch")[0]
    jobs = []
    for line in patch.split("\n"):
        found = re.match(r"\*\*\* (Update|Add|Delete) File: *(.+?)\s*$", line)
        if found:
            jobs.append((found[1], found[2], []))
        elif line.startswith("*** End of File"):
            continue
        elif line.startswith("*** Move to"):
            raise PatchError("Files cannot be moved or renamed here.")
        elif jobs:
            jobs[-1][2].append(line)
    if not jobs:
        raise PatchError("No '*** Update File: folder/file.py' line found. Use the form from the tool's description.")
    return jobs


def update_text(text, body):
    """Carry out all parts of a patch for one file."""
    while body and not body[-1].strip():
        body = body[:-1]
    lines, start = text.split("\n"), 0
    hunks, anchors, hint, hunk = [], [], None, []
    for line in body:
        if line.startswith("@@"):
            if hunk:
                hunks.append((hunk, anchors, hint))
                hunk, anchors, hint = [], [], None
            numbers = re.match(r"@@ *-(\d+)(,\d+)? \+\d+(,\d+)? *@@(.*)", line)
            if numbers:
                hint = int(numbers[1])
            elif line.strip("@ "):
                anchors = anchors + [line.strip("@ ").strip()]
        elif not line or line[0] in " +-":
            hunk.append(line or " ")
        else:
            raise PatchError(f"Every line must start with a space, - or +. This one does not:\n{line}")
    if hunk:
        hunks.append((hunk, anchors, hint))
    if not hunks:
        raise PatchError("The patch does not change anything.")
    for hunk, anchors, hint in hunks:
        lines, start = change_lines(lines, hunk, anchors, hint, start)
    return "\n".join(lines)


def is_python(text):
    try:
        ast.parse(text)
        return True
    except (SyntaxError, ValueError):
        return False


class Workshop:
    """One container. Use it with "with", so that it is always thrown away at the end."""

    def __init__(self, bug):
        self.bug = bug

    def __enter__(self):
        result = subprocess.run([
            "docker", "run", "-d", "--rm", "--init", "--network", "none", "--memory", "4g", "--pids-limit", "1000",
            image(self.bug), "sleep", "infinity",
        ], capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError("The container did not start:\n" + result.stderr[-500:])
        self.id = result.stdout.strip()
        # Without its Git history the AI cannot look up how the bug was really fixed.
        code, _ = self.inside("rm -rf /testbed/.git && touch /tmp/start")
        if code != 0:
            self.__exit__()
            raise RuntimeError("The container could not be prepared.")
        return self

    def __exit__(self, *_):
        subprocess.run(["docker", "kill", self.id], capture_output=True)

    def inside(self, command, *inputs, text=None, seconds=120):
        """Run a command in the container. The inputs become $1, $2, ... so no quoting is needed."""
        keys = ["-i"] if text is not None else []
        try:
            result = subprocess.run(
                ["docker", "exec", *keys, self.id, "bash", "-c", command, "bash", *inputs],
                input=text, stdin=None if text is not None else subprocess.DEVNULL, capture_output=True, timeout=seconds,
            )
        except subprocess.TimeoutExpired:
            return 124, b""
        return result.returncode, result.stdout + result.stderr

    def read(self, path):
        """A file's text, or None."""
        code, data = self.inside('cd /testbed && [ -f "$1" ] && cat -- "$1"', path)
        return data.decode("utf-8", errors="replace") if code == 0 else None

    def write(self, path, text):
        code, output = self.inside('cd /testbed && mkdir -p "$(dirname "$1")" && cat > "$1"', path, text=text.encode())
        if code != 0:
            raise PatchError("The file could not be written: " + output.decode(errors="replace")[:300])

    def use(self, name, inputs):
        """Carry out one wish of the AI. It always gets a text back, also when something is wrong."""
        name = re.split(r"[.<]", name.split("repo_browser.")[-1].split("container.")[-1].split("functions.")[-1])[0].strip()
        name = OTHER_NAMES.get(name, name)
        try:
            if name == "print_tree":
                return self.print_tree(str(inputs.get("path") or "."), int(inputs.get("depth") or 2))
            if name == "search":
                return self.search(str(inputs["query"]), str(inputs.get("path") or "."))
            if name == "open_file":
                return self.open_file(str(inputs["path"]), inputs.get("line_start"), inputs.get("line_end"))
            if name == "apply_patch":
                return self.apply_patch(str(inputs.get("patch") or inputs.get("input") or ""))
            if name in ("exec", "python"):
                command = inputs.get("cmd") or inputs.get("command") or inputs.get("code") or ""
                if isinstance(command, list):  # ["bash", "-lc", "the command"]
                    shell = len(command) == 3 and command[0] in ("bash", "sh")
                    command = command[2] if shell else subprocess.list2cmdline(map(str, command))
                if "*** Begin Patch" in command:
                    return self.apply_patch(command)
                return self.run(command) if name == "exec" else self.run('python -c "$1"', command)
        except KeyError as error:
            return f"Error: the input {error} is missing."
        except (TypeError, ValueError) as error:
            return f"Error: wrong input ({error})."
        except PatchError as error:
            return f"Error, nothing was changed. {error}"
        return f"Error: there is no tool called {name}. Use print_tree, search, open_file, apply_patch, exec or check_work."

    def print_tree(self, path, depth):
        path = tidy(path)
        code, output = self.inside(
            'cd /testbed && find "$1" -maxdepth "$2" -not -path "*/.*" -not -name __pycache__ -not -name "*.pyc" '
            r'\( -type d -printf "%p/\n" -o -printf "%p\n" \) | sort | head -n 300', path, str(min(max(depth, 1), 5)))
        return short(output.decode(errors="replace")) or "Nothing found."

    def search(self, query, path):
        # First as plain text, because code is full of letters that mean something else in an expression.
        for kind in ("-F", "-E"):
            code, output = self.inside(
                'cd /testbed && grep -rnI "$1" --exclude-dir=.git --exclude-dir=build -e "$2" -- "$3" 2>/dev/null '
                "| cut -c1-250 | head -n 61", kind, query, tidy(path))
            lines = output.decode(errors="replace").splitlines()
            if lines:
                more = "\n... and more. Search in a smaller folder or for something rarer." if len(lines) > 60 else ""
                return short("\n".join(lines[:60]) + more)
        return "Nothing found."

    def open_file(self, path, first=None, last=None):
        path = tidy(path)
        text = self.read(path)
        if text is None:
            code, _ = self.inside('cd /testbed && [ -d "$1" ]', path)
            return self.print_tree(path, 1) if code == 0 else f"Error: there is no file called {path}."
        lines = text.splitlines()
        first = max(int(first or 1), 1)
        last = min(int(last or first + 249), first + 299, len(lines))
        if first > len(lines):
            return f"Error: the file has only {len(lines)} lines."
        shown = "\n".join(f"{number}: {line[:400]}" for number, line in enumerate(lines[first - 1:last], first))
        return f"{path}, lines {first} to {last} of {len(lines)}\n{shown[:20_000]}"

    def apply_patch(self, patch):
        new, names = {}, []
        for kind, path, body in read_patch(patch):
            path = tidy(path)
            if kind == "Delete":
                raise PatchError("A patch cannot delete files. Use exec with: rm " + path)
            if kind == "Add":
                new[path] = "\n".join(line[1:] if line[:1] == "+" else line for line in body).rstrip("\n") + "\n"
            else:
                text = new[path] if path in new else self.read(path)
                if text is None:
                    raise PatchError(f"There is no file called {path}.")
                new[path] = update_text(text, body)
                if path.endswith(".py") and is_python(text) and not is_python(new[path]):
                    raise PatchError(f"{path} would not be valid Python any more. Check the spaces at the start of the lines.")
            names.append(path)
        for path, text in new.items():
            self.write(path, text)
        return "Done. Changed: " + ", ".join(dict.fromkeys(names))

    def run(self, command, *inputs):
        script = "source /opt/miniconda3/bin/activate testbed\ncd /testbed\n" + command
        # head stops endless output, timeout stops endless commands.
        code, output = self.inside(
            f'timeout -k 5 {MOST_SECONDS} bash -c "$@" < /dev/null 2>&1 | head -c 1000000; exit ${{PIPESTATUS[0]}}',
            script, "bash", *inputs, seconds=MOST_SECONDS + 60)
        text = short(output.decode(errors="replace")) or "(no output)"
        if code == 124:
            text += f"\nStopped after {MOST_SECONDS} seconds."
        return f"Exit code {code}\n{text}"

    def work(self, files):
        """What the AI has made: its changes to the project (without tests) and its own test."""
        code, output = self.inside("cd /testbed && find . -type f -name '*.py' -newer /tmp/start")
        if code != 0:
            raise RuntimeError("The container stopped.")
        changed, test = {}, None
        for path in output.decode(errors="replace").splitlines():
            name = path.removeprefix("./")
            if name.endswith("/" + TEST_NAME) or name == TEST_NAME:
                test = (name, self.read(name))
            elif name in files and not is_test(name):
                text = self.read(name)
                if text != files[name]:
                    changed[name] = text
        return changed, test


def tidy(path):
    path = path.strip().removeprefix("/testbed").lstrip("/")
    return path.removeprefix("./") or "."
