"""Initial multilingual target catalog for AETHER.

The catalog records language and common writing-system metadata only. It does
not claim that the current tokenizer or any model is fluent in these languages.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping


@dataclass(frozen=True, slots=True)
class LanguageProfile:
    code: str
    name: str
    script: str


_PROFILES = (
    LanguageProfile("en", "English", "Latin"),
    LanguageProfile("bn", "Bengali", "Bengali"),
    LanguageProfile("hi", "Hindi", "Devanagari"),
    LanguageProfile("ur", "Urdu", "Arabic"),
    LanguageProfile("ta", "Tamil", "Tamil"),
    LanguageProfile("te", "Telugu", "Telugu"),
    LanguageProfile("mr", "Marathi", "Devanagari"),
    LanguageProfile("gu", "Gujarati", "Gujarati"),
    LanguageProfile("pa", "Punjabi", "Gurmukhi"),
    LanguageProfile("kn", "Kannada", "Kannada"),
    LanguageProfile("ml", "Malayalam", "Malayalam"),
    LanguageProfile("or", "Odia", "Odia"),
    LanguageProfile("as", "Assamese", "Bengali-Assamese"),
    LanguageProfile("ne", "Nepali", "Devanagari"),
    LanguageProfile("si", "Sinhala", "Sinhala"),
    LanguageProfile("es", "Spanish", "Latin"),
    LanguageProfile("fr", "French", "Latin"),
    LanguageProfile("de", "German", "Latin"),
    LanguageProfile("pt", "Portuguese", "Latin"),
    LanguageProfile("ar", "Arabic", "Arabic"),
    LanguageProfile("ja", "Japanese", "Japanese"),
    LanguageProfile("ko", "Korean", "Hangul"),
    LanguageProfile("zh", "Chinese", "Hans/Hant"),
    LanguageProfile("ru", "Russian", "Cyrillic"),
    LanguageProfile("id", "Indonesian", "Latin"),
)

SUPPORTED_LANGUAGES: Mapping[str, LanguageProfile] = MappingProxyType(
    {profile.code: profile for profile in _PROFILES}
)


def get_language_profile(code: str) -> LanguageProfile | None:
    """Look up a two-letter language code, case-insensitively."""
    if not isinstance(code, str):
        raise TypeError("language code must be a string")
    normalized = code.strip().lower().replace("_", "-").split("-", 1)[0]
    return SUPPORTED_LANGUAGES.get(normalized)
