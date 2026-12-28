"""Provider-independent conversation engine interfaces.

The engine owns validation and orchestration. A trained local model will be
plugged in behind LanguageModelBackend in a later phase. Until then, the engine
fails explicitly instead of silently calling a hosted provider or fabricating
an answer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, Sequence

from aether_brain.language.tokenizer import tokenize


@dataclass(frozen=True, slots=True)
class Message:
    role: str
    content: str

    def __post_init__(self) -> None:
        if self.role not in {"system", "user", "assistant", "tool"}:
            raise ValueError(f"unsupported message role: {self.role}")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("message content must not be empty")


@dataclass(frozen=True, slots=True)
class BrainRequest:
    messages: Sequence[Message]
    conversation_id: str = "local"
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.messages:
            raise ValueError("a brain request needs at least one message")
        if not self.conversation_id.strip():
            raise ValueError("conversation_id must not be empty")
        if self.messages[-1].role != "user":
            raise ValueError("the final message must be from the user")


@dataclass(frozen=True, slots=True)
class BrainResponse:
    text: str
    backend: str
    input_token_count: int


class ModelNotReadyError(RuntimeError):
    """Raised when no independently trained model has been installed."""


class LanguageModelBackend(Protocol):
    """Interface implemented by AETHER's future locally trained model."""

    @property
    def name(self) -> str: ...

    def generate(self, messages: Sequence[Message]) -> str: ...


class BrainEngine:
    """Validate requests and route them only to an injected local backend."""

    def __init__(self, backend: LanguageModelBackend | None = None) -> None:
        self._backend = backend

    @property
    def is_ready(self) -> bool:
        return self._backend is not None

    def generate(self, request: BrainRequest) -> BrainResponse:
        if self._backend is None:
            raise ModelNotReadyError(
                "AETHER's independent language model is not trained or configured yet."
            )
        answer = self._backend.generate(request.messages)
        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("the local model returned an empty response")
        input_text = "\n".join(message.content for message in request.messages)
        return BrainResponse(
            text=answer.strip(),
            backend=self._backend.name,
            input_token_count=len(tokenize(input_text)),
        )
