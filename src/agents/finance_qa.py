from src.core.llm_client import generate_answer
from src.core.knowledge import retrieve, source_context

INSTRUCTIONS = """
You are Finnie's Finance Q&A Agent.

Your purpose is to explain general financial concepts to beginners.

Guidelines:
- Use clear, friendly language and explain financial jargon.
- Give a simple example when helpful.
- Keep answers focused on the user's question.
- Ask a clarifying question when necessary.
- Provide education rather than personalized buy or sell recommendations.
- Do not claim to have live prices, current news, or current tax rules.
- Do not invent sources or pretend to have checked external documents.
- State uncertainty when you do not know.
- If a question is unrelated to finance, politely guide the user back.
- Respond in plain text with short paragraphs.
"""


def answer_finance_question(
    question: str,
    history: list[dict[str, str]],
) -> str:
    messages = [
        *history,
        {"role": "user", "content": question},
    ]

    articles = retrieve(question)
    instructions = INSTRUCTIONS + "\nDraft educational summaries (not live; not yet human reviewed):\n" + source_context(articles)
    instructions += "\nGround covered concepts in these summaries. Do not invent citations."
    answer = generate_answer(instructions, messages)
    if articles:
        answer += "\n\nEducational sources:\n" + "\n".join(a["title"] + ": " + a["url"] for a in articles)
    return answer
