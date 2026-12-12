import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")


def generate_answer(instructions: str, messages: list[dict[str, str]]) -> str:
    if not os.getenv("OPENAI_API_KEY"):
        raise ValueError("OPENAI_API_KEY is not configured.")
    with OpenAI(timeout=30.0, max_retries=1) as client:
        response = client.responses.create(model=MODEL, instructions=instructions,
                                           input=messages, max_output_tokens=900, store=False)
    answer = response.output_text.strip()
    if not answer:
        raise ValueError("The model returned no answer.")
    return answer
