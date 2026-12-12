"""Monthly deterministic projections; assumptions are supplied, never predicted."""
from decimal import Decimal, localcontext
from pydantic import BaseModel, ConfigDict, Field
from src.agents.base import AgentRequest, AgentResult, BaseAgent

class GoalInput(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    initial: Decimal = Field(default=Decimal(0), ge=0, le=Decimal("1e12"))
    monthly_contribution: Decimal = Field(default=Decimal(200), ge=0, le=Decimal("1e9"))
    target: Decimal = Field(default=Decimal(10000), gt=0, le=Decimal("1e15"))
    years: int = Field(default=5, ge=1, le=60)
    annual_return_percent: Decimal = Field(default=Decimal(0), ge=-50, le=50)
    inflation_percent: Decimal = Field(default=Decimal(0), ge=0, le=20)

def project_goal(goal: GoalInput) -> dict:
    with localcontext() as ctx:
        ctx.prec = 36
        # Effective annual assumptions converted to equivalent monthly rates.
        growth = (1 + goal.annual_return_percent / 100) ** (Decimal(1) / 12)
        balance = goal.initial
        points = [{"month": 0, "value": float(balance), "contributed": float(balance)}]
        reached = 0 if balance >= goal.target else None
        for month in range(1, goal.years * 12 + 1):
            balance = balance * growth + goal.monthly_contribution
            if reached is None and balance >= goal.target:
                reached = month
            if month % 12 == 0:
                points.append({"month": month, "value": round(float(balance), 2),
                               "contributed": float(goal.initial + goal.monthly_contribution * month)})
        months = goal.years * 12
        factor = growth ** months
        annuity = Decimal(months) if growth == 1 else (factor - 1) / (growth - 1)
        required = max(Decimal(0), (goal.target - goal.initial * factor) / annuity)
        inflation = (1 + goal.inflation_percent / 100) ** goal.years
        return {
            "projected_value": round(float(balance), 2),
            "purchasing_power_today": round(float(balance / inflation), 2),
            "total_contributed": float(goal.initial + goal.monthly_contribution * months),
            "required_monthly_contribution": float(required.quantize(Decimal("0.01"), rounding="ROUND_CEILING")),
            "target": float(goal.target), "target_reached_month": reached, "points": points,
            "assumptions": goal.model_dump(mode="json"),
            "method": "Fixed effective annual growth; contributions at month end; no fees or taxes. Target is nominal.",
            "warning": "Illustrative scenario, not a forecast or guaranteed return. Actual returns fluctuate.",
        }

class GoalPlanningAgent(BaseAgent):
    name = "goals"

    def run(self, request: AgentRequest) -> AgentResult:
        goal = GoalInput.model_validate(request.context.get("goal", {}))
        result = project_goal(goal)
        answer = (f"With your assumptions, the projected value after {goal.years} years is "
                  f"${result['projected_value']:,.2f}. Total contributions are ${result['total_contributed']:,.2f}. "
                  f"Reaching the nominal ${result['target']:,.2f} target by then requires approximately "
                  f"${result['required_monthly_contribution']:,.2f} per month. "
                  f"In today's purchasing power, the final balance is ${result['purchasing_power_today']:,.2f}. "
                  + result["warning"])
        return AgentResult(agent=self.name, answer=answer, data=result)
