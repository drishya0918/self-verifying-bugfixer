import atexit
import os
import threading
import time
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

PROVIDER = "openrouter"  # "openrouter" or "groq"

if PROVIDER == "openrouter":
    client = OpenAI(
        api_key=os.getenv("OPENROUTER_API_KEY"),
        base_url="https://openrouter.ai/api/v1",
        max_retries=6,
    )
    wait = 0
    extra = {"provider": {"order": ["deepinfra"], "allow_fallbacks": False}}
else:
    client = OpenAI(
        api_key=os.getenv("GROQ_API_KEY"),
        base_url="https://api.groq.com/openai/v1",
        max_retries=6,
    )
    wait = 7
    extra = {}

used = {"calls": 0, "tokens": 0, "dollars": 0}
counting = threading.Lock()


def ask(role, task):
    time.sleep(wait)
    response = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL"),
        temperature=0,
        messages=[
            {"role": "system", "content": role},
            {"role": "user", "content": task},
        ],
        extra_body=extra,
    )
    used["calls"] += 1
    used["tokens"] += response.usage.total_tokens
    used["dollars"] += getattr(response.usage, "cost", 0) or 0
    return response.choices[0].message.content


def chat(messages, tools, effort="high"):
    """One step of an AI that works with tools. Returns its message, the cost and the length of the question."""
    time.sleep(wait)
    if PROVIDER == "openrouter":
        thinking = {"reasoning": {"effort": effort}}
    else:
        thinking = {"reasoning_effort": effort}
    response = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL"),
        temperature=1,
        max_tokens=30_000,
        messages=messages,
        tools=tools,
        extra_body={**extra, **thinking},
        timeout=400,
    )
    if not response.choices:
        raise RuntimeError(f"The provider sent no answer: {getattr(response, 'error', None)}")
    dollars = getattr(response.usage, "cost", 0) or 0
    with counting:  # three AIs work at the same time
        used["calls"] += 1
        used["tokens"] += response.usage.total_tokens
        used["dollars"] += dollars
    return response.choices[0].message.model_dump(exclude_none=True), dollars, response.usage.prompt_tokens


def show_usage():
    if used["calls"]:
        print(f"\n[{PROVIDER}] {used['calls']} calls, {used['tokens']} tokens, ${used['dollars']:.4f}")


atexit.register(show_usage)


if __name__ == "__main__":
    print(ask("You are a teacher.", "Explain in one sentence what a Python list is."))
