"""Provider-independent conversation engine interfaces.

A trained local model can be injected behind LanguageModelBackend in a later
phase. Until then, the engine fails explicitly rather than silently calling a
hosted provider or fabricating an answer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping, Protocol, Sequence

from aether_brain.language.tokenizer import tokenize


@dataclass(frozen=True, slots=True)
class Message:
    role: str
    content: str

    def __post_init__(self) -> None:
        if not isinstance(self.role, str) or self.role not in {
            "system", "user", "assistant", "tool"
        }:
            raise ValueError("role must be one of: system, user, assistant, tool")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("message content must be a non-empty string")


@dataclass(frozen=True, slots=True)
class BrainRequest:
    messages: Sequence[Message]
    conversation_id: str = "local"
    metadata: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if isinstance(self.messages, (str, bytes)) or not isinstance(self.messages, Sequence):
            raise TypeError("messages must be a sequence of Message objects")
        frozen_messages = tuple(self.messages)
        if not frozen_messages:
            raise ValueError("a brain request needs at least one message")
        if any(not isinstance(message, Message) for message in frozen_messages):
            raise TypeError("every request item must be a Message")
        if not isinstance(self.conversation_id, str) or not self.conversation_id.strip():
            raise ValueError("conversation_id must be a non-empty string")
        if frozen_messages[-1].role != "user":
            raise ValueError("the final message must be from the user")
        if not isinstance(self.metadata, Mapping):
            raise TypeError("metadata must be a mapping of string keys to string values")
        if any(not isinstance(key, str) or not isinstance(value, str)
               for key, value in self.metadata.items()):
            raise TypeError("metadata keys and values must be strings")
        object.__setattr__(self, "messages", frozen_messages)
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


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
        if not isinstance(request, BrainRequest):
            raise TypeError("request must be a BrainRequest")
        if self._backend is None:
            raise ModelNotReadyError(
                "AETHER's independent language model is not trained or configured yet."
            )
        try:
            backend_name = self._backend.name
        except Exception as exc:
            raise RuntimeError("the local backend name could not be read") from exc
        if not isinstance(backend_name, str) or not backend_name.strip():
            raise RuntimeError("the local backend must provide a non-empty name")
        answer = self._backend.generate(request.messages)
        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("the local model returned an empty or invalid response")
        input_text = "\n".join(message.content for message in request.messages)
        return BrainResponse(
            text=answer.strip(),
            backend=backend_name.strip(),
            input_token_count=len(tokenize(input_text)),
        )
