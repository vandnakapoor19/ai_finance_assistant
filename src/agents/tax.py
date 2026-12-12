from src.agents.base import AgentRequest, AgentResult, BaseAgent
from src.core.knowledge import retrieve, sources_for

class TaxEducationAgent(BaseAgent):
    name = "tax"

    def run(self, request: AgentRequest) -> AgentResult:
        articles = [a for a in retrieve(request.question, limit=8) if a["category"] in {"tax", "retirement"}][:3]
        if not articles:
            articles = retrieve("capital gains cost basis tax accounts", category="tax", limit=3)
        answer = "\n\n".join(f"{a['title']}: {a['text']}\nReference: {a['url']}" for a in articles)
        answer += ("\n\nGeneral U.S. tax education. These draft briefs do not establish current rates, "
                   "limits, eligibility, or your tax liability. Verify the applicable tax year and jurisdiction.")
        return AgentResult(agent=self.name, answer=answer, sources=sources_for(articles))
