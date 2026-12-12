from fastapi import FastAPI, HTTPException
from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    RateLimitError,
)
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

from src.core.workflow import workflow
from src.agents.portfolio import Holding

app = FastAPI(title="Finnie API")


class ChatMessage(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class FinanceQuestion(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=4000)
    holdings: list[Holding] | None = Field(default=None, min_length=1, max_length=100)
    history: list[ChatMessage] = Field(
        default_factory=list,
        max_length=12,
    )


class FinanceAnswer(BaseModel):
    answer: str


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "message": "Finnie backend is running",
    }


@app.post("/api/finance-qa", response_model=FinanceAnswer)
def finance_qa(request: FinanceQuestion):
    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=422,
            detail="Please enter a question.",
        )

    try:
        history = [message.model_dump() for message in request.history]
        state = {"agent": "collaborate" if request.holdings else "finance", "question": question, "history": history}
        if request.holdings:
            state["holdings"] = request.holdings
        answer = workflow.invoke(state)["answer"]
        return FinanceAnswer(answer=answer)

    except AuthenticationError:
        raise HTTPException(
            status_code=503,
            detail="OpenAI authentication failed. Check the backend API key.",
        ) from None

    except RateLimitError:
        raise HTTPException(
            status_code=429,
            detail="OpenAI usage or rate limit reached. Check API quota or retry later.",
        ) from None

    except APIConnectionError:
        raise HTTPException(
            status_code=503,
            detail="Unable to reach OpenAI. Please try again.",
        ) from None

    except (APIStatusError, ValueError) as error:
        if isinstance(error, APIStatusError):
            print("OpenAI status:", error.status_code)
            # Do not log provider bodies: they may contain user financial data.
        else:
            print("Response error:", str(error))

        raise HTTPException(
            status_code=502,
            detail="Unable to generate an answer. Check the backend terminal.",
        ) from None

class PortfolioQuestion(FinanceQuestion):
    holdings: list[Holding] = Field(min_length=1, max_length=100)


@app.post("/api/portfolio-analysis")
def portfolio_analysis(request: PortfolioQuestion):
    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Please enter a question.")
    # One symbol must not be assigned contradictory asset classes.
    classes = {}
    for holding in request.holdings:
        if holding.symbol in classes and classes[holding.symbol] != holding.asset_class:
            raise HTTPException(status_code=422, detail="Use one asset class per symbol.")
        classes[holding.symbol] = holding.asset_class
    result = workflow.invoke({"agent": "portfolio", "question": question,
                              "history": [m.model_dump() for m in request.history],
                              "holdings": request.holdings})
    return {key: result[key] for key in ("answer", "analysis", "degraded")}


@app.post("/api/portfolio-explanation")
def portfolio_explanation(request: PortfolioQuestion):
    from src.core.portfolio_education import explain_portfolio
    return explain_portfolio(request.holdings)


from src.core.features_api import router as features_router
app.include_router(features_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
