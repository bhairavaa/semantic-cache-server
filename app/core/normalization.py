import hashlib
import re
import unicodedata

_WHITESPACE_RE = re.compile(r"\s+")
_TRAILING_PUNCT_RE = re.compile(r"[?!.,;:]+$")


def normalize(text: str) -> str:
    """Canonicalize a query so trivial variations (case, whitespace, trailing
    punctuation, unicode form) all hash to the same L1 cache key."""
    text = unicodedata.normalize("NFKC", text)
    text = text.strip().lower()
    text = _TRAILING_PUNCT_RE.sub("", text)
    text = _WHITESPACE_RE.sub(" ", text)
    return text


def digest(normalized_text: str) -> str:
    return hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()
