import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)


def ask(role, task):
    response = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL"),
        temperature=0,
        messages=[
            {"role": "system", "content": role},
            {"role": "user", "content": task},
        ],
    )
    return response.choices[0].message.content


if __name__ == "__main__":
    bug = "Fix the bug: def add(a, b): return a - b"

    print("--- CODER ---")
    print(ask("Fix only the reported bug. Change as little as possible. Reply with code only.", bug))

    print("--- TESTER ---")
    print(ask("You are a tester. Reply only with one pytest test that fails on the buggy code.", bug))