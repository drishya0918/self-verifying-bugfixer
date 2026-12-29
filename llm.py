import os
import time
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
    max_retries=6,
)


def ask(role, task):
    time.sleep(7)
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
    print(ask("You are a teacher.", "Explain in one sentence what a Python list is."))