"""An AI that works like a programmer: it looks around, runs code, changes files and tests its own fix.

Three of them work on the same bug without seeing each other. Then plain code chooses the best fix.
"""
import ast
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import PurePosixPath

from openai import BadRequestError

from llm import chat
from real_repo import failures, own_tests, run_tests
from workshop import TEST_NAME, TOOLS, Workshop, short

AGENTS = 3
MOST_STEPS = 60       # AI calls for one agent
MOST_DOLLARS = 0.03   # for one agent
MOST_RETURNS = 3      # how often the checks may send an agent back to work
HURRY = [tool for tool in TOOLS if tool["function"]["name"] not in ("print_tree", "search")]  # for agents without a fix
MOST_TOKENS = 30_000  # when a conversation gets longer, old tool answers are shortened

ROLE = f"""You are an experienced programmer who fixes a bug in a big Python project. The project is in your
current folder, and you work on it with your tools. Work in this order:

1. Find the code that causes the problem. Read it, and read how it is used. The cause is often not
   where the problem shows up. If you cannot see the cause after a few files, do not keep reading: run the
   example from the report with exec, and let the code show you, for example with prints or
   traceback.print_stack() in the function that you suspect.
2. Write one short pytest test that shows the bug, in a new file called {TEST_NAME}, in the folder
   with the project's own tests for this code. Test what the report says should happen. Run it and see it fail.
3. Fix the cause with a small change in the style of the code around it. Also think of cases that the
   report does not mention: other types, empty values, related functions with the same mistake.
   Look at how the project already solves similar things, and keep everything working that works now.
4. Use check_work. If it reports a problem, solve it and use check_work again.
   When it reports that everything passed, you are done.

Your budget is small, about {MOST_STEPS} tool calls at most. So do not read more than you need, and do not run
the whole test suite: some old tests always fail here, for example because a package is missing. That is
not your job. Never repair tests, packages or anything else that has nothing to do with the report.
If you cannot make the bug appear, fix what the report describes anyway.

Rules: do not change the project's own tests, and put the whole fix into existing files. There is no
internet and no Git history. Nobody can answer questions, so decide yourself."""


class Checks:
    """Plain code that judges a fix by running tests. It never sees the hidden tests."""

    def __init__(self, bug, files):
        self.bug, self.files = bug, files
        self.saved, self.locks, self.lock = {}, {}, threading.Lock()

    def once(self, key, work):
        """Run the same tests only once, also when several agents ask at the same time."""
        with self.lock:
            lock = self.locks.setdefault(key, threading.Lock())
        with lock:
            if key not in self.saved:
                self.saved[key] = work()
            return self.saved[key]

    def old_tests(self, changed):
        """The project's own tests for these files: colors.py -> test_colors.py, axes/_base.py -> also test_axes.py"""
        names = list(changed)
        names += [str(PurePosixPath(name).parent) for name in changed if PurePosixPath(name).name.startswith("_")]
        return own_tests(self.files, names)

    def broken(self, changed):
        """Old tests that passed before the change and do not pass after it, and the output."""
        tests = self.old_tests(changed)
        if not tests:
            return [], ""
        before = set()
        for name in tests:
            before |= self.once(("before", name), lambda: run_tests(self.bug, [name])[0])
        after, output, _ = self.once(("after", key_of(changed)), lambda: run_tests(self.bug, tests, changed))
        return sorted(before - after), output

    def shows_bug(self, test):
        """A useful test fails on the old code, and not because it cannot even start."""
        _, output, code = self.once(("old", test), lambda: run_tests(self.bug, [test[0]], new_test=test))
        return code == 1 and " failed" in output, output

    def passes(self, test, changed):
        _, output, code = self.once(
            ("new", test, key_of(changed)), lambda: run_tests(self.bug, [test[0]], changed, test))
        return code == 0, output

    def problem(self, changed, test):
        """What is still wrong with an agent's work, or an empty text."""
        if not changed:
            return "You have not changed the project's code yet, so the bug is still there. Go on with your tools."
        broken, output = self.broken(changed)
        if broken:
            return (f"Your fix breaks tests of the project that passed before: {broken[:10]}\n{failures(output)}\n\n"
                    "Improve the fix, so that they pass again.")
        if not test or not test[1]:
            return f"There is no file {TEST_NAME} yet. Write the test that shows the bug, and run it."
        shows, output = self.shows_bug(test)
        if not shows:
            return (f"{test[0]} does not show the bug. On the old code, without your fix, it must fail, "
                    f"but this happened:\n{failures(output)}\n\nCorrect the test. Then check your fix with it.")
        passes, output = self.passes(test, changed)
        if not passes:
            return f"{test[0]} still fails with your fix:\n{failures(output)}\n\nCorrect the fix, or the test if it is wrong."
        return ""


def key_of(changed):
    return tuple(sorted(changed.items()))


def ask_patiently(messages, tools=TOOLS):
    """Internet and provider problems are not the AI's fault: wait and try again."""
    for attempt in range(6):
        try:
            return chat(messages, tools)
        except Exception as error:
            print(f"  Problem ({type(error).__name__}): {str(error)[:200]}")
            if attempt == 5:
                raise
            if isinstance(error, BadRequestError):
                shorten(messages, keep=6)  # most often the conversation is too long
            time.sleep(15 * (attempt + 1))


def shorten(messages, keep=10):
    """Cut old tool answers. The newest ones stay complete."""
    answers = [message for message in messages if message["role"] == "tool"]
    for message in answers[:-keep]:
        message["content"] = short(message["content"], 400)


def read_inputs(call):
    """The inputs of a tool call, or None if they are not valid JSON."""
    try:
        inputs = json.loads(call["function"].get("arguments") or "{}", strict=False)
    except ValueError:
        inputs = None
    if not isinstance(inputs, dict):
        call["function"]["arguments"] = "{}"  # broken JSON must not go back to the provider
        return None
    return inputs


def run_agent(bug, files, checks, number):
    """One agent works on the bug until the checks are happy or its steps are used up."""
    messages = [
        {"role": "system", "content": ROLE},
        {"role": "user", "content": f"Bug report:\n{bug['report']}"},
    ]
    log, steps, dollars, returns, warnings, tools = [], 0, 0, 0, 0, TOOLS

    with Workshop(bug) as shop:
        while steps < MOST_STEPS and dollars < MOST_DOLLARS:
            try:
                message, price, size = ask_patiently(messages, tools)
            except BadRequestError as error:
                log.append(f"STOPPED: {error}")
                break
            steps, dollars = steps + 1, dollars + price
            calls = message.get("tool_calls") or []
            saved = {key: message[key] for key in ("reasoning_details", "reasoning") if message.get(key)}
            if "reasoning_details" in saved:
                saved.pop("reasoning", None)  # the same thoughts, and only one of them may go back
            messages.append({"role": "assistant", "content": message.get("content") or "", **saved})
            if calls:
                messages[-1]["tool_calls"] = calls
            log.append(f"THINKS: {short(message.get('reasoning') or '', 1200)}\nSAYS: {short(message.get('content') or '', 600)}")

            done = False
            for call in calls:
                name, inputs = call["function"]["name"], read_inputs(call)
                call["function"]["name"] = re.sub(r"[^A-Za-z0-9_-]", "_", name)  # other letters are refused
                if "check_work" in name:
                    answer = checks.problem(*shop.work(files))
                    done = not answer
                elif inputs is None:
                    answer = "Error: the inputs are not valid JSON. Try again."
                else:
                    answer = shop.use(name, inputs)
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": answer})
                log.append(f"TOOL {name}: {short(json.dumps(inputs), 1500)}\nANSWER: {short(answer, 800)}")

            if done:
                log.append("CHECKS: all passed")
                break
            if size > MOST_TOKENS:
                shorten(messages)
            if calls:
                spent = max(steps / MOST_STEPS, dollars / MOST_DOLLARS)
                if spent > 0.7 and warnings < 2:
                    warnings = 2
                    changed, test = shop.work(files)
                    problem = checks.problem(changed, test)
                    tools = TOOLS if changed else HURRY
                    log.append("CHECKS at 70%: " + short(problem or "all passed", 1500))
                    if not problem:
                        break
                    messages.append({"role": "user", "content": f"Most of your budget is used. check_work says now:\n{problem}\n\n"
                                     "Solve this in as few steps as possible, and leave only good code in the files."
                                     + ("" if changed else " You cannot search any more. Change the code now: a likely fix is better than none.")})
                elif spent > 0.4 and warnings < 1:
                    warnings = 1
                    if not shop.work(files)[0]:
                        log.append("WARNED at 40%: no fix yet")
                        messages.append({"role": "user", "content": "Almost half of your budget is used, and the project's code is "
                                         "not changed yet. Stop searching. Write the most likely fix now, then test it."})
                continue

            changed, test = shop.work(files)
            problem = checks.problem(changed, test)
            log.append("CHECKS: " + short(problem or "all passed", 1500))
            print(f"  Agent {number}, step {steps}:", (problem or "all checks passed")[:110].replace("\n", " "))
            if not problem or returns == MOST_RETURNS:
                break
            returns += 1
            messages.append({"role": "user", "content": problem})
        changed, test = shop.work(files)

    print(f"  Agent {number}: {steps} steps, ${dollars:.4f}, changed {list(changed) or 'nothing'}")
    return {"changed": changed, "test": test, "calls": steps, "dollars": dollars, "log": "\n\n".join(log)}


def same_code(changed):
    """The fix without comments and spacing, to see whether two agents found the same one."""
    try:
        return tuple((name, ast.dump(ast.parse(text))) for name, text in sorted(changed.items()))
    except (SyntaxError, ValueError):
        return key_of(changed)


def size_of(files, changed):
    """How many lines a fix adds."""
    return sum(len(set(text.splitlines()) - set(files[name].splitlines())) for name, text in changed.items())


def choose(files, checks, runs):
    """Choose the best fix without any AI. Every fix must face the tests of all agents."""
    fixes = [run["changed"] for run in runs if run["changed"]]
    good = [changed for changed in fixes if not checks.broken(changed)[0]]
    if not good:
        return "ASK HUMAN", None, "Every fix broke something that worked before." if fixes else "No agent found a fix."
    tests = list(dict.fromkeys(run["test"] for run in runs if run["test"] and run["test"][1]))
    tests = [test for test in tests if checks.shows_bug(test)[0]]

    def points(changed):
        passed = sum(checks.passes(test, changed)[0] for test in tests)
        agree = sum(same_code(changed) == same_code(other) for other in good)
        return passed, agree, -size_of(files, changed)

    best = max(good, key=points)
    passed, agree, _ = points(best)
    return "ACCEPT", best, f"Passed {passed} of {len(tests)} tests that show the bug. {agree} of {len(runs)} agents found this fix."


def agent_team(bug, files):
    """Three agents, then the choice. Returns the decision, the fix, the reason and the single results."""
    checks = Checks(bug, files)
    with ThreadPoolExecutor(AGENTS) as pool:
        runs = list(pool.map(lambda number: run_agent(bug, files, checks, number), range(1, AGENTS + 1)))
    return *choose(files, checks, runs), runs


if __name__ == "__main__":
    # A small question to see whether the provider, the key and the tools work. Costs almost nothing.
    talk = [{"role": "user", "content": "Use the exec tool to run: echo hello. Then tell me what it printed."}]
    for _ in range(3):
        message, _, _ = ask_patiently(talk)
        calls = message.get("tool_calls") or []
        print("The AI", f"wants: {calls[0]['function']}" if calls else f"says: {message.get('content')}")
        talk.append({key: message[key] for key in ("role", "content", "tool_calls", "reasoning_details") if message.get(key)})
        talk += [{"role": "tool", "tool_call_id": call["id"], "content": "Exit code 0\nhello"} for call in calls]
        if not calls:
            break
    used_tool = any(message["role"] == "tool" for message in talk)
    if not used_tool or "hello" not in (message.get("content") or "").lower():
        raise SystemExit("The AI could not use the tools.")
    print("The tools work. The AI's thoughts are", "sent back." if "reasoning_details" in talk[1] else "NOT visible.")
