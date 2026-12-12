"""Portfolio calculations use supplied values only; no market data is implied."""
from collections import defaultdict
from decimal import Decimal
from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

class Holding(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)
    symbol: str = Field(min_length=1, max_length=120)
    value: Decimal = Field(gt=0, le=Decimal("1000000000000"), max_digits=18, decimal_places=4)
    asset_class: Literal["Stocks", "International stocks", "Bonds", "Cash", "Real estate", "Precious metals", "Crypto", "Other"]

    name: str | None = Field(default=None, max_length=120)
    account_type: Literal["brokerage", "401k", "403b", "ira", "roth_ira", "529", "hsa", "savings", "other"] = "other"
    shares: Decimal = Field(default=Decimal(1), gt=0, le=Decimal("1000000000000"), decimal_places=4)
    cost_basis_per_share: Decimal | None = Field(default=None, ge=0, le=Decimal("1000000000000"), decimal_places=4)
    acquisition_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")

    @field_validator("acquisition_date")
    @classmethod
    def validate_acquisition_date(cls, value):
        if value is not None and date.fromisoformat(value) > date.today():
            raise ValueError("Acquisition date cannot be in the future.")
        return value

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value):
        return value.upper()


def calculate_portfolio(holdings: list[Holding]) -> dict:
    if not holdings:
        raise ValueError("Add at least one holding.")
    total = sum((h.value for h in holdings), Decimal(0))
    by_symbol = defaultdict(Decimal)
    by_class = defaultdict(Decimal)
    by_account = defaultdict(Decimal)
    known_gain = Decimal(0)
    known_count = 0
    for holding in holdings:
        by_symbol[holding.symbol] += holding.value
        by_class[holding.asset_class] += holding.value
        by_account[holding.account_type] += holding.value
        if holding.cost_basis_per_share is not None:
            known_gain += holding.value - holding.cost_basis_per_share * holding.shares
            known_count += 1
    allocations = [dict(label=key, value=float(value), percent=float(value / total * 100))
                   for key, value in sorted(by_class.items())]
    positions = [dict(label=key, value=float(value), percent=float(value / total * 100))
                 for key, value in sorted(by_symbol.items())]
    largest = max(positions, key=lambda item: item["percent"])
    warnings = []
    if largest["percent"] > 20:
        warnings.append(f"{largest['label']} represents more than 20% of reported value. This is a concentration flag, not a recommendation.")
    if by_class.get("Crypto", Decimal(0)):
        warnings.append(f"Crypto is {by_class['Crypto'] / total * 100:.1f}% of supplied value. Crypto assets can be highly volatile and speculative.")
    if len([v for v in by_class.values() if v]) == 1:
        warnings.append("All reported holdings are in one asset class.")
    warnings.append("Fund holdings may overlap. Symbols and asset classes are user supplied; underlying exposure is not verified.")
    return dict(total_value=float(total), holding_count=len(by_symbol), allocations=allocations,
                positions=positions, warnings=warnings,
                by_account=[dict(label=k, value=float(v), percent=float(v / total * 100)) for k, v in sorted(by_account.items())],
                unrealized_gain_loss=float(known_gain) if known_count else None,
                cost_basis_known_count=known_count, lot_count=len(holdings),
                lots=[dict(name=h.name or h.symbol, symbol=h.symbol, asset_class=h.asset_class,
                           account_type=h.account_type, value=float(h.value), percent=float(h.value / total * 100),
                           acquisition_date=h.acquisition_date,
                           unrealized_gain_loss=float(h.value - h.cost_basis_per_share * h.shares)
                           if h.cost_basis_per_share is not None else None) for h in holdings])
