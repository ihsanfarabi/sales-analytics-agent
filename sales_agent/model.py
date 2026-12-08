from collections import deque
from copy import deepcopy
from typing import Literal, Protocol, Self

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1017"


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    result_shape: Literal["scalar", "table"] | None
    period: str | None
    action: Literal["query", "ask", "cannot_answer"]
    sql: str
    question: str
    reason: str

    @model_validator(mode="after")
    def check_action_fields(self) -> Self:
        fields = {"query": self.sql, "ask": self.question, "cannot_answer": self.reason}
        if not fields[self.action].strip() or any(value for action, value in fields.items() if action != self.action):
            raise ValueError("Isi hanya kolom yang sesuai dengan tindakan. Kolom lain harus berisi string kosong.")
        if (self.action == "query") != (self.result_shape is not None):
            raise ValueError("Tetapkan result_shape hanya untuk query.")
        return self


class InvalidPlan(ValueError):
    """The model completed and billed the response, but its content violates the Plan schema."""

    def __init__(self, usage: dict):
        super().__init__(
            "Perbaiki JSON Plan. Untuk query isi sql, untuk ask isi question, untuk cannot_answer isi reason. "
            "Isi dua kolom tindakan lainnya dengan string kosong. result_shape hanya diisi untuk query."
        )
        self.usage = usage


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    sentences: list[str]


class Model(Protocol):
    def plan(self, messages: list[dict]) -> tuple[Plan, dict]: ...

    def answer(self, messages: list[dict]) -> tuple[Answer, dict]: ...


class OpenRouterModel:
    def __init__(self, key: str, model: str = DEFAULT_MODEL, *, http: httpx.Client | None = None):
        self._key = key
        self.model = model
        self._http = http

    def _complete[M: BaseModel](self, messages: list[dict], schema: type[M]) -> tuple[M, dict]:
        post = self._http.post if self._http is not None else httpx.post
        response = post(
            OPENROUTER_URL,
            headers={"Authorization": f"Bearer {self._key}", "User-Agent": "sales-analytics-agent/0.1"},
            json={
                "model": self.model,
                "messages": messages,
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": schema.__name__, "strict": True, "schema": schema.model_json_schema()},
                },
                "provider": {"require_parameters": True},
            },
            timeout=120,
        )
        response.raise_for_status()
        data = response.json()
        billed = data.get("usage") or {}
        usage = {
            "input_tokens": billed.get("prompt_tokens") or 0,
            "output_tokens": billed.get("completion_tokens") or 0,
            "cost": billed.get("cost") or 0.0,
        }
        choices = data.get("choices")
        if data.get("error") or not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ValueError("Respons OpenRouter tidak memuat pilihan model.")
        choice = choices[0]
        finish = choice.get("finish_reason")
        message = choice.get("message")
        if (
            choice.get("error")
            or finish not in ("stop", "length")
            or (isinstance(message, dict) and message.get("refusal"))
        ):
            raise ValueError("OpenRouter tidak memberi jawaban yang dapat dipakai.")
        content = message.get("content") if isinstance(message, dict) else None
        if finish == "length" or not isinstance(content, str):
            if schema is Plan:
                raise InvalidPlan(usage)
            raise ValueError("OpenRouter tidak mengembalikan keluaran terstruktur yang lengkap.")
        try:
            result = schema.model_validate_json(content)
        except ValidationError:
            if schema is Plan:
                raise InvalidPlan(usage) from None
            raise
        return result, usage

    def plan(self, messages: list[dict]) -> tuple[Plan, dict]:
        return self._complete(messages, Plan)

    def answer(self, messages: list[dict]) -> tuple[Answer, dict]:
        return self._complete(messages, Answer)


class FakeModel:
    def __init__(self, plans: list[Plan | Exception], answers: list[Answer]):
        self._plans = deque(plans)
        self._answers = deque(answers)
        self.calls: list[tuple[str, list[dict]]] = []

    def plan(self, messages: list[dict]) -> tuple[Plan, dict]:
        self.calls.append(("plan", deepcopy(messages)))
        reply = self._plans.popleft()
        if isinstance(reply, Exception):
            raise reply
        return reply, {"input_tokens": 0, "output_tokens": 0, "cost": 0.0}

    def answer(self, messages: list[dict]) -> tuple[Answer, dict]:
        self.calls.append(("answer", deepcopy(messages)))
        return self._answers.popleft(), {"input_tokens": 0, "output_tokens": 0, "cost": 0.0}
