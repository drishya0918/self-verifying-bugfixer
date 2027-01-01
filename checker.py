import ast

from llm import ask

CHECKER = """You check a bug report before anyone starts working on it.
Compare what the report asks for with the description of the function.
Do not decide whether the code works. That is tested later.
Your first line must be exactly one of these:
CONFLICT - the report asks for something the description says should not happen
GO_AHEAD - the report fits the description, or the description does not say
Then give the reason in one sentence."""


def get_description(code):
    for part in ast.parse(code).body:
        if isinstance(part, ast.FunctionDef):
            return ast.get_docstring(part, clean=False) or ""
    return ""


def check_report(code, report):
    description = get_description(code)
    if not description:
        return "GO AHEAD", "There is no description to compare with."

    answer = ask(CHECKER, f"Description:\n{description}\n\nBug report:\n{report}")
    if not answer:
        return "ASK HUMAN", "The Checker gave no answer."

    first_line = answer.strip().splitlines()[0]
    if "GO_AHEAD" in first_line:
        return "GO AHEAD", answer
    return "ASK HUMAN", answer


if __name__ == "__main__":
    cases = [
        (
            "Report fits the description",
            '''def first_word(text):
    """Return the first word in lower case."""
    return text.split()[0]''',
            "first_word('Hello world') returns 'Hello', but it should return 'hello'.",
        ),
        (
            "Report goes against the description",
            '''def shout(text):
    """Return the text in capital letters. Never add an exclamation mark."""
    return text.upper()''',
            "shout('hi') returns 'HI', but it should return 'HI!'.",
        ),
        (
            "No description",
            "def double(n):\n    return n + 2",
            "double(5) returns 7, but it should return 10.",
        ),
    ]

    for name, code, report in cases:
        decision, reason = check_report(code, report)
        print(f"\n{name}: {decision}\n{reason}")
