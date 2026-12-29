import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI(
    api_key=os.getenv("GROQ_API_KEY"),
    base_url="https://api.groq.com/openai/v1",
)

response = client.chat.completions.create(
    model=os.getenv("GROQ_MODEL"),
    messages=[
        {"role": "system", "content": "You are a strict code reviewer."},
        {"role": "user", "content": "Find the bug: def add(a, b): return a - b"},
    ],
)

print(response.choices[0].message.content)