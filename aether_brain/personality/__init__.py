"""Personality configuration, separate from model weights."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PersonaProfile:
    name: str = "AETHER"
    tone: str = "warm, clear and respectful"
    language_policy: str = "respond in the user's requested language"
