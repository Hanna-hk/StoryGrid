"""Guarantee English output.

Every text that ends up in a post goes through `ensure_english`. Translators are tried in order:

  1. DeepL         - set DEEPL_API_KEY (free tier: 500,000 characters/month; best quality)
  2. Argos         - offline; only if `pip install argostranslate` was done (pulls in PyTorch, large)
  3. Google        - free, no key, needs internet (via the `deep-translator` package)
  4. MyMemory      - free, no key, needs internet, small daily quota

Force one with CONTENT_HUB_TRANSLATOR=deepl|argos|google|mymemory.
If none works, TranslationError is raised and the step stops with a clear message:
we never silently publish German (or any non-English) text.
"""
from __future__ import annotations

import os
import re
from functools import lru_cache

ENGINES = ["deepl", "argos", "google", "mymemory"]
MAX_CHUNK = 4500  # characters per request (Google limit is 5000)

STOPWORDS = {
    "de": {"und", "der", "die", "das", "ist", "nicht", "mit", "für", "auf", "ein", "eine", "wird", "auch", "sich", "wir", "den", "dem", "von", "zu", "im"},
    "en": {"the", "and", "is", "of", "to", "in", "that", "for", "with", "on", "are", "this", "we", "be", "it", "as", "by", "from"},
    "fr": {"le", "la", "les", "et", "est", "des", "une", "pour", "dans", "que", "pas", "sur", "du", "au"},
    "es": {"el", "los", "las", "y", "es", "una", "para", "con", "que", "por", "del", "se"},
    "nl": {"het", "een", "en", "is", "van", "niet", "met", "voor", "op", "zijn", "wij", "ook"},
    "it": {"il", "lo", "gli", "e", "è", "di", "che", "per", "con", "non", "una", "della"},
}
GERMAN_CHARS = re.compile(r"[äöüß]", re.I)


class TranslationError(Exception):
    pass


def detect_language(text: str, minimum_words: int = 4) -> str:
    """Rough stop-word vote. Returns '' when there is too little text to tell."""
    words = re.findall(r"[a-zäöüßéèàçñì]+", text.lower())[:5000]
    if len(words) < minimum_words:
        return "de" if GERMAN_CHARS.search(text) else ""
    scores = {lang: sum(1 for w in words if w in stop) for lang, stop in STOPWORDS.items()}
    lang, score = max(scores.items(), key=lambda item: item[1])
    if score == 0:
        return "de" if GERMAN_CHARS.search(text) else ""
    if lang != "en" and scores["en"] >= score:
        return "en"
    return lang


def clearly_english(text: str) -> bool:
    """Only true with real evidence (several English function words, more than any other language)."""
    words = re.findall(r"[a-zäöüßéèàçñì]+", text.lower())
    scores = {lang: sum(1 for w in words if w in stop) for lang, stop in STOPWORDS.items()}
    english = scores.pop("en")
    return english >= 2 and english > max(scores.values()) and not GERMAN_CHARS.search(text)


def looks_english(text: str) -> bool:
    lang = detect_language(text)
    return lang in {"", "en"}


def _chunks(text: str) -> list[str]:
    if len(text) <= MAX_CHUNK:
        return [text]
    parts, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if len(current) + len(sentence) + 1 > MAX_CHUNK and current:
            parts.append(current)
            current = ""
        current = f"{current} {sentence}".strip()
    if current:
        parts.append(current)
    return parts


# ----------------------------------------------------------------------------- engines


def _deepl(text: str, source: str) -> str:
    key = os.environ.get("DEEPL_API_KEY", "").strip()
    if not key:
        raise TranslationError("DEEPL_API_KEY not set")
    from deep_translator import DeeplTranslator

    return DeeplTranslator(api_key=key, source=source or "auto", target="en", use_free_api=key.endswith(":fx")).translate(text)


@lru_cache(maxsize=8)
def _argos_ready(source: str) -> bool:
    import argostranslate.package
    import argostranslate.translate

    installed = {(l.code) for l in argostranslate.translate.get_installed_languages()}
    if source in installed and "en" in installed:
        return True
    argostranslate.package.update_package_index()
    for package in argostranslate.package.get_available_packages():
        if package.from_code == source and package.to_code == "en":
            argostranslate.package.install_from_path(package.download())
            return True
    return False


def _argos(text: str, source: str) -> str:
    try:
        import argostranslate.translate
    except ImportError as exc:
        raise TranslationError("argostranslate not installed") from exc
    if not source or not _argos_ready(source):
        raise TranslationError(f"no offline model for {source or 'unknown language'}")
    return argostranslate.translate.translate(text, source, "en")


def _google(text: str, source: str) -> str:
    from deep_translator import GoogleTranslator

    return GoogleTranslator(source=source or "auto", target="en").translate(text)


def _mymemory(text: str, source: str) -> str:
    from deep_translator import MyMemoryTranslator

    codes = {"de": "de-DE", "fr": "fr-FR", "es": "es-ES", "nl": "nl-NL", "it": "it-IT"}
    return MyMemoryTranslator(source=codes.get(source, "de-DE"), target="en-GB").translate(text)


_ENGINE_FN = {"deepl": _deepl, "argos": _argos, "google": _google, "mymemory": _mymemory}
_last_engine = {"name": ""}


def engine_order() -> list[str]:
    forced = os.environ.get("CONTENT_HUB_TRANSLATOR", "").strip().lower()
    if forced in _ENGINE_FN:
        return [forced]
    import importlib.util

    order = list(ENGINES)
    if not os.environ.get("DEEPL_API_KEY", "").strip():
        order.remove("deepl")
    if importlib.util.find_spec("argostranslate") is None:
        order.remove("argos")
    return order


def status() -> dict:
    order = engine_order()
    names = {"deepl": "DeepL", "argos": "Argos (offline)", "google": "Google Translate (free)", "mymemory": "MyMemory (free)"}
    return {"order": [names[e] for e in order], "last_used": names.get(_last_engine["name"], "")}


@lru_cache(maxsize=4096)
def _translate_one(text: str, source: str) -> str:
    errors = []
    for name in engine_order():
        try:
            out = " ".join(_ENGINE_FN[name](chunk, source) or "" for chunk in _chunks(text)).strip()
            if out:
                _last_engine["name"] = name
                return out
        except Exception as exc:  # try the next engine
            errors.append(f"{name}: {exc.__class__.__name__}")
    raise TranslationError(
        "Could not translate the text to English (" + "; ".join(errors) + "). "
        "Check the internet connection (free Google Translate is used), or set DEEPL_API_KEY or an AI key."
    )


def to_english(text: str, source: str = "") -> str:
    """Translate one text to English unless it already is English."""
    text = (text or "").strip()
    if not text:
        return text
    if source and source != "en":
        # The publication's language is known: translate every phrase unless it is clearly English already.
        # (Short phrases like "Was war in 2025 wichtig?" are too short to detect on their own.)
        if clearly_english(text):
            return text
        return _translate_one(text, source if source in STOPWORDS else "")
    lang = detect_language(text)
    if lang in {"en", ""} and not GERMAN_CHARS.search(text):
        return text
    return _translate_one(text, lang if lang in STOPWORDS else "")


def ensure_english(texts: list[str], source: str = "") -> list[str]:
    """Translate a list; the source language is detected from all texts together (better than per short title)."""
    joined = " ".join(t for t in texts if t)
    lang = source or detect_language(joined)
    if lang in {"", "en"} and not GERMAN_CHARS.search(joined):
        return list(texts)
    return [to_english(t, lang if lang != "en" else "") for t in texts]
