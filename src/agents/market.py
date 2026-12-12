from src.agents.base import AgentRequest, AgentResult, BaseAgent
from src.core.market_data import market_data, MarketUnavailable

class MarketAnalysisAgent(BaseAgent):
    name = "market"

    def run(self, request: AgentRequest) -> AgentResult:
        symbol = request.context.get("symbol", "SPY")
        try:
            quote = market_data.quote(symbol)
            warning = quote.get("warning")
            answer = (f"{quote['symbol']}: {quote['price']:,.2f} in the listing's currency, "
                      f"a change of {quote['change_percent']:+.2f}% for the provider's reported session. "
                      f"Provider date: {quote['data_as_of']}. {quote['price_note']}")
            if quote["stale"]:
                answer += " The cached response is stale. " + (warning or "")
            return AgentResult(agent=self.name, answer=answer, data=quote, degraded=quote["stale"],
                               warnings=[warning] if warning else [],
                               sources=[{"title": "Alpha Vantage market data", "url": "https://www.alphavantage.co/"}])
        except MarketUnavailable as error:
            return AgentResult(agent=self.name, answer=str(error), degraded=True, warnings=[str(error)])
