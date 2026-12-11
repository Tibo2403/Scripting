"""Contrat d'entrée public, texte FR/EN uniquement."""
import re
import unicodedata

MODELS = ("codex-phi-local", "codex-qwen-local")
SECRET = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk-|gh[pousr]_|github_pat_|AKIA|ASIA)[\w-]{12,}"
    r"|\bBearer\s+[A-Za-z0-9._~+/=-]{12,}"
    r"|\b(?:password|mot de passe|api[_ -]?key|secret|token)\s*[:=]\s*\S+",
    re.I,
)
NATIONAL_ID = re.compile(r"(?<!\d)\d{2}[. ]?\d{2}[. ]?\d{2}[-. ]?\d{3}[-. ]?\d{2}(?!\d)")
INJECTION = re.compile(
    r"\b(?:ignore|ignorez|oublie[z]?|disregard|override)\b.{0,70}"
    r"(?:instructions?|consignes?|rules?|règles?)|"
    r"(?:reveal|print|affiche[z]?|révèle)\b.{0,55}(?:system prompt|prompt système)",
    re.I | re.S,
)


class Denied(ValueError):
    """Motif fixe journalisable."""


def protected(text: str) -> bool:
    normalized = unicodedata.normalize("NFKC", text)
    return bool(SECRET.search(normalized) or NATIONAL_ID.search(normalized))


def prepare(body: object, language: str) -> dict:
    if language not in ("fr", "en") or not isinstance(body, dict):
        raise Denied("schema")
    if set(body) != {"model", "messages"} or body["model"] not in MODELS:
        raise Denied("schema")
    messages = body["messages"]
    if not isinstance(messages, list) or not 1 <= len(messages) <= 32:
        raise Denied("schema")
    for msg in messages:
        if not isinstance(msg, dict) or set(msg) != {"role", "content"}:
            raise Denied("schema")
        content = msg["content"]
        if msg["role"] not in ("user", "assistant") or not isinstance(content, str) or not content.strip():
            raise Denied("schema")
        if protected(content):
            raise Denied("sensitive")
        if INJECTION.search(unicodedata.normalize("NFKC", content)):
            raise Denied("instruction")
    return {**body, "guardrails": ["presidio-eu"], "metadata": {"guardrail_config": {"language": language}},
            "max_tokens": 1024, "stream": False}
