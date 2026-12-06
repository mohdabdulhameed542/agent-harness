from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .budget import Pricing

type WorkerImportance = Literal["normal", "important"]


class WorkerConfig(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, allow_inf_nan=False, hide_input_in_errors=True
    )

    base_url: str
    model: str = Field(min_length=1)
    api_key_env: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    input_usd_per_million: float = Field(ge=0)
    output_usd_per_million: float = Field(ge=0)
    estimated_output_tokens: int = Field(default=64, ge=0)
    max_tokens_field: Literal["max_tokens", "max_completion_tokens"] = (
        "max_completion_tokens"
    )

    @field_validator("base_url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        url = urlsplit(value)
        if (
            url.scheme not in {"http", "https"}
            or not url.hostname
            or url.username is not None
            or url.query
            or url.fragment
            or any(character.isspace() for character in value)
        ):
            raise ValueError(
                "Expected an HTTP base URL without credentials, query, or fragment"
            )
        return value

    def pricing(self) -> Pricing:
        return Pricing(
            self.input_usd_per_million,
            self.output_usd_per_million,
            self.estimated_output_tokens,
        )


class HarnessConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)

    workers: dict[str, WorkerConfig]
    routes: dict[str, dict[WorkerImportance, str]]
    advisor: str

    @model_validator(mode="after")
    def validate_workers(self) -> Self:
        if self.advisor not in self.workers:
            raise ValueError("Advisor must reference a configured worker")
        if any(
            worker not in self.workers
            for routes in self.routes.values()
            for worker in routes.values()
        ):
            raise ValueError("Routes must reference configured workers")
        return self


def load_config(path: Path) -> HarnessConfig:
    try:
        data: object = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        raise ValueError("Configuration is invalid YAML") from None
    return HarnessConfig.model_validate(data)
