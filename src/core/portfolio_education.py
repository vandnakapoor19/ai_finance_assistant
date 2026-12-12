"""Reviewed explanations: citation IDs are assigned by code, never invented by a model."""
from src.agents.portfolio import Holding, calculate_portfolio

SOURCES = [
    {"id": 1, "title": "Asset allocation and diversification", "publisher": "SEC / Investor.gov", "url": "https://www.investor.gov/introduction-investing/getting-started/asset-allocation"},
    {"id": 2, "title": "Crypto asset-related investments", "publisher": "SEC / Investor.gov", "url": "https://www.investor.gov/introduction-investing/investing-basics/investment-products/crypto-asset-related-investments"},
    {"id": 3, "title": "Capital gains and losses", "publisher": "Internal Revenue Service", "url": "https://www.irs.gov/taxtopics/tc409"},
]


def explain_portfolio(holdings: list[Holding]) -> dict:
    analysis = calculate_portfolio(holdings)
    sections = [{"title": "Why diversification matters", "text": "Spreading exposure across investments can reduce concentration, but does not guarantee gains or prevent losses. Different funds can hold the same underlying investments.", "citations": [1]}]
    for position in analysis["positions"]:
        if position["percent"] > 20:
            sections.append({"title": "Concentration in your snapshot", "text": f"{position['label']} is {position['percent']:.1f}% of your supplied portfolio. A large holding has a larger influence on changes in total value. The 20% flag is an illustrative app threshold, not a regulatory limit or instruction to trade.", "citations": [1]})
    if any(h.asset_class == "Crypto" for h in holdings):
        sections.append({"title": "Crypto exposure", "text": "Crypto assets can be highly volatile and speculative. The crypto percentage describes your supplied mix; it does not forecast returns or quantify future losses.", "citations": [2]})
    sections.append({"title": "Risk and your timeframe", "text": "An allocation should be understood alongside your goals, time horizon, and ability and willingness to bear losses. A percentage alone cannot establish whether a portfolio is suitable.", "citations": [1]})
    sections.append({"title": "Understanding the Term column", "text": "For ordinary purchases in a U.S. taxable brokerage account, more than one year is generally long-term and one year or less is short-term. Labels use the acquisition date as of today, not a sale date. Special rules may apply. Retirement accounts are identified separately; no tax liability or withdrawal treatment is calculated.", "citations": [3]})
    return {"sections": sections, "sources": [s for s in SOURCES if any(s["id"] in block["citations"] for block in sections)]}
