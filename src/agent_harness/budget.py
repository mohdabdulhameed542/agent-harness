from dataclasses import dataclass, field
from decimal import Decimal
from math import isfinite

from .task import Budget, Result


@dataclass(frozen=True, slots=True)
class Pricing:
    input_usd_per_million: float
    output_usd_per_million: float
    estimated_output_tokens: int = 64

    def __post_init__(self) -> None:
        rates = (self.input_usd_per_million, self.output_usd_per_million)
        if any(not isfinite(rate) or rate < 0 for rate in rates):
            raise ValueError("Rates must be finite and nonnegative")
        if self.estimated_output_tokens < 0:
            raise ValueError("Estimated output tokens must be nonnegative")

    def cost(self, input_tokens: int, output_tokens: int) -> Decimal:
        return (
            Decimal(str(self.input_usd_per_million)) * input_tokens
            + Decimal(str(self.output_usd_per_million)) * output_tokens
        ) / 1_000_000


class OverBudget(Exception):
    """The estimated or reported usage exceeds a task limit."""


@dataclass(slots=True)
class BudgetTracker:
    limit: Budget
    tokens: int = field(init=False, default=0)
    cost_usd: Decimal = field(init=False, default=Decimal(0))
    exhausted: bool = field(init=False, default=False)

    def _check(self, tokens: int, cost: Decimal) -> None:
        self.exhausted = (
            self.exhausted
            or tokens > self.limit.max_tokens
            or cost > Decimal(str(self.limit.max_cost_usd))
        )
        if self.exhausted:
            raise OverBudget

    def check_call(self, pricing: Pricing, prompt: str, feedback: str | None) -> int:
        """Check the estimate and return the output token cap for this call.

        The cap is the smaller of the remaining token budget and the output
        tokens the remaining cost budget can pay for, after the estimated input.
        """
        input_tokens = max(1, (len(prompt) + 3) // 4)
        if feedback:
            input_tokens += (len(feedback) + 3) // 4
        output_tokens = pricing.estimated_output_tokens
        self._check(
            self.tokens + input_tokens + output_tokens,
            self.cost_usd + pricing.cost(input_tokens, output_tokens),
        )
        cap = self.limit.max_tokens - self.tokens - input_tokens
        rate = Decimal(str(pricing.output_usd_per_million))
        if rate > 0:
            remaining = (
                Decimal(str(self.limit.max_cost_usd))
                - self.cost_usd
                - pricing.cost(input_tokens, 0)
            )
            cap = min(cap, int(remaining * 1_000_000 / rate))
        if cap < 1:
            self.exhausted = True
            raise OverBudget
        return cap

    def charge(self, result: Result) -> None:
        self.tokens += result.input_tokens + result.output_tokens
        self.cost_usd += Decimal(str(result.cost_usd))
        self._check(self.tokens, self.cost_usd)
