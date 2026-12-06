import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import replace

from .task import JsonValue, Task

_PATTERNS = (
    (
        "PRIVATE_KEY",
        r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
    ),
    ("CONNECTION_STRING", r"(?i)\b[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]+@[^\s<>\"']+"),
    (
        "CONNECTION_PASSWORD",
        r"(?i)\b(?:password|pwd|accountkey)\s*=\s*(?:\"[^\"]*\"|'[^']*'|\{[^}]*\}|[^;\r\n\"'\[\]]+)",
    ),
    (
        "BASIC_AUTH",
        r"(?i)\b(?:proxy-)?authorization\b[ \t]*[:=][ \t]*basic[ \t]+[a-z0-9+/]{8,}={0,2}",
    ),
    ("BEARER_TOKEN", r"(?i)\bbearer[ \t]+[a-z0-9._~+/=-]{16,}"),
    ("JWT", r"(?<![\w-])eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+(?![\w-])"),
    ("API_KEY", r"(?<![\w-])sk-[A-Za-z0-9_-]{20,}(?![\w-])"),
    (
        "GITHUB_TOKEN",
        r"(?<![\w-])(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})(?![\w-])",
    ),
    ("SLACK_TOKEN", r"(?<![\w-])(?:xox[abposr]|xapp)-[A-Za-z0-9-]{10,}(?![\w-])"),
    (
        "CLOUD_ACCESS_KEY",
        r"\b(?:AKIA|ASIA|ABIA|ACCA)[A-Z0-9]{16}\b|(?<![\w-])AIza[\w-]{35}(?![\w-])",
    ),
    (
        "EMAIL",
        r"(?i)(?<![\w.+-])[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+",
    ),
)


class Redactor:
    _patterns = tuple((label, re.compile(pattern)) for label, pattern in _PATTERNS)

    def text(self, value: str, findings: Counter[str]) -> str:
        for label, pattern in self._patterns:
            value, count = pattern.subn(f"[{label}]", value)
            if count:
                findings[label] += count
        return value

    def _mapping(
        self, value: Mapping[str, JsonValue], findings: Counter[str]
    ) -> dict[str, JsonValue]:
        return {
            self.text(key, findings): self._value(item, findings)
            for key, item in value.items()
        }

    def _value(self, value: JsonValue, findings: Counter[str]) -> JsonValue:
        if isinstance(value, str):
            return self.text(value, findings)
        if isinstance(value, list):
            return [self._value(item, findings) for item in value]
        if isinstance(value, dict):
            return self._mapping(value, findings)
        return value

    def task(self, task: Task, findings: Counter[str]) -> Task:
        return replace(
            task,
            id=self.text(task.id, findings),
            prompt=self.text(task.prompt, findings),
            kind=self.text(task.kind, findings),
            metadata=self._mapping(task.metadata, findings),
        )
