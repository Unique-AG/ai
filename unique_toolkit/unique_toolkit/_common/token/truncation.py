"""Cut text to a token budget at a line boundary, with an optional marker."""

from __future__ import annotations

from typing import TYPE_CHECKING, Callable

import tiktoken

from unique_toolkit._common.token.token_counting import DEFAULT_ENCODING

if TYPE_CHECKING:
    from unique_toolkit.language_model.infos import LanguageModelInfo


def _tokenizer(
    model: LanguageModelInfo | None,
) -> tuple[Callable[[str], list[int]], Callable[[list[int]], str]]:
    if model is None:
        encoding = tiktoken.get_encoding(DEFAULT_ENCODING)
        return encoding.encode, encoding.decode
    return model.get_encoder(), model.get_decoder()


def truncate_to_token_limit(
    text: str,
    max_tokens: int,
    model: LanguageModelInfo | None = None,
    *,
    marker: str = "",
) -> str:
    """Return ``text`` if it fits ``max_tokens``, else cut it and append ``marker``.

    Cuts at line boundaries (whole bullets stay intact) and falls back to a
    token cut when even the first line does not fit. The result, marker
    included, never exceeds ``max_tokens``.
    """
    if not text:
        return text
    encode, decode = _tokenizer(model)

    def count(content: str) -> int:
        return len(encode(content)) if content else 0

    def prefix(content: str, tokens: int) -> str:
        # A cut inside a multi-byte character decodes to U+FFFD; drop it.
        return decode(encode(content)[:tokens]).rstrip("\ufffd")

    if count(text) <= max_tokens:
        return text

    target = max(0, max_tokens - count(marker))
    accepted: list[str] = []
    running = 0
    for line in text.split("\n"):
        line_tokens = count(line + "\n")
        if running + line_tokens > target:
            break
        accepted.append(line)
        running += line_tokens

    truncated = "\n".join(accepted) if accepted else prefix(text, target)
    result = truncated.rstrip() + marker
    shrink = target
    while count(result) > max_tokens and shrink > 0:
        shrink -= 1
        result = prefix(result, shrink).rstrip() + marker
    if count(result) > max_tokens:
        result = prefix(result, max_tokens)
    return result
