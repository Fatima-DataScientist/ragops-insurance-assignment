import os
import time

from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

BASE_DIR = Path(__file__).resolve().parents[1]

load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GROQ_API_KEY")
model = os.getenv("GROQ_MODEL")

if not api_key:
    raise ValueError("GROQ_API_KEY is missing")

client = Groq(
    api_key=api_key,
    timeout=30.0,
    max_retries=2
)

start = time.perf_counter()

response = client.chat.completions.create(
    model=model,
    messages=[
        {
            "role": "system",
            "content": "You are a helpful insurance assistant."
        },
        {
            "role": "user",
            "content": "Explain motor insurance in one sentence."
        }
    ],
    temperature=0.1,
    max_completion_tokens=512
)

elapsed = time.perf_counter() - start

print("\n" + "=" * 50)
print("GROQ CONNECTION TEST")
print("=" * 50)

print(f"Model: {model}")

print(f"Response: {response.choices[0].message.content}")

if response.usage:
    print(f"Input tokens: {response.usage.prompt_tokens}")
    print(f"Output tokens: {response.usage.completion_tokens}")
    print(f"Total tokens: {response.usage.total_tokens}")

print(f"Latency: {elapsed:.4f} seconds")

print("Groq connection: PASSED")