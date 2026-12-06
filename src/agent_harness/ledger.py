import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

type AttemptVerdict = Literal[
    "pending", "accept", "reject", "over_budget", "error", "cancelled"
]


@dataclass(slots=True)
class LedgerEntry:
    task_id: str
    worker: str
    attempt: int
    phase: Literal["work", "review"]
    escalated: bool
    verdict: AttemptVerdict = "pending"
    dispatched: bool = False
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    input_findings: dict[str, int] = field(default_factory=dict)
    output_findings: dict[str, int] = field(default_factory=dict)


@dataclass(slots=True)
class Ledger:
    entries: list[LedgerEntry] = field(default_factory=list)

    def write_jsonl(self, path: Path) -> None:
        with path.open("w", encoding="utf-8", newline="\n") as stream:
            for entry in self.entries:
                stream.write(json.dumps(asdict(entry), allow_nan=False) + "\n")
