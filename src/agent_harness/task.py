from collections.abc import Mapping
from dataclasses import dataclass, field
from math import isfinite
from typing import Literal

type Importance = Literal["normal", "important", "critical"]
type JsonValue = (
    str | int | float | bool | None | list[JsonValue] | dict[str, JsonValue]
)


@dataclass(frozen=True, slots=True)
class Budget:
    max_tokens: int
    max_cost_usd: float

    def __post_init__(self) -> None:
        if (
            self.max_tokens < 0
            or not isfinite(self.max_cost_usd)
            or self.max_cost_usd < 0
        ):
            raise ValueError("Budget limits must be finite and nonnegative")


@dataclass(frozen=True, slots=True)
class Task:
    id: str
    prompt: str = field(repr=False)
    kind: str
    budget: Budget
    importance: Importance = "normal"
    risky: bool = False
    metadata: Mapping[str, JsonValue] = field(default_factory=dict, repr=False)


@dataclass(frozen=True, slots=True)
class Result:
    text: str = field(repr=False)
    input_tokens: int
    output_tokens: int
    cost_usd: float
    worker_name: str

    def __post_init__(self) -> None:
        if min(self.input_tokens, self.output_tokens) < 0:
            raise ValueError("Token counts must be nonnegative")
        if not isfinite(self.cost_usd) or self.cost_usd < 0:
            raise ValueError("Cost must be finite and nonnegative")
