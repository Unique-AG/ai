"""The messages of a Slack connector result, each with a readable title and a link."""

from __future__ import annotations

import html
import re
from typing import Any

_SLACK_CHANNEL = re.compile(r"Channel: .*\((?:ID: )?([CDG][A-Z0-9]{6,})\)\s*")
_SLACK_AUTHOR = re.compile(
    r"(?:=== Message from|From:) (.+?)(?: <[^<>]*>)? \((?:ID: )?[UWB][A-Z0-9]{6,}\)(?: at (.+?) ===)?.*"
)
_SLACK_TIME = re.compile(r"Time: (.+?)\s*")
_SLACK_TS = re.compile(r"Message(?: TS|_ts): (\d+\.\d+)\s*")
_SLACK_PERMALINK = re.compile(
    r"Permalink: \[link\]\((https://[a-z0-9-]+(?:\.enterprise)?\.slack\.com/archives/[^\s()]+)\)\s*"
)
_SLACK_CODE = re.compile(r"<([^<>|]+)(?:\|([^<>]*))?>")
_SLACK_EMOJI = re.compile(r"(?<![\w:]):[a-z0-9_+'-]*[a-z_+][a-z0-9_+'-]*:(?![\w])")
_SLACK_BOLD = re.compile(r"(?<!\w)\*(?=\S)([^*\n]+)(?<=\S)\*(?!\w)")
_SLACK_REPLIES_HEADER = "=== THREAD REPLIES"
_SLACK_TITLE_CHARS = 80
# A longer read stays one source, so the Sources block does not outgrow the result.
_MAX_SLACK_MESSAGES = 30


def _one_line(text: str, *, max_chars: int) -> str:
    line = " ".join(text.split())
    return line if len(line) <= max_chars else line[:max_chars].rstrip() + "…"


def slack_items(text: str) -> list[dict[str, Any]]:
    """One item per message of a detailed Slack read or search. Slack starts
    every line a person typed with ``>``, so typed text is never read as a header."""
    items: list[dict[str, Any]] = []
    channel = thread_ts = author = time = None
    in_replies = False
    typed: list[str] = []
    # Not splitlines(): it also breaks at characters a person can type, such as U+2028.
    for line in text.split("\n"):
        if line.startswith(">"):
            typed.append(line[1:].strip())
            continue
        if match := _SLACK_CHANNEL.fullmatch(line):
            channel, thread_ts, in_replies = match.group(1), None, False
        elif line.startswith(_SLACK_REPLIES_HEADER):
            in_replies = True
        elif match := _SLACK_AUTHOR.fullmatch(line):
            author, time = match.group(1), match.group(2)
        elif match := _SLACK_TIME.fullmatch(line):
            time = match.group(1)
        elif (match := _SLACK_TS.fullmatch(line)) and channel:
            ts = match.group(1)
            url = f"https://slack.com/archives/{channel}/p{ts.replace('.', '')}"
            if in_replies and thread_ts:
                url += f"?thread_ts={thread_ts}&cid={channel}"
            thread_ts = thread_ts or ts
            typed = []
            items.append({"author": author, "time": time, "typed": typed, "url": url})
        elif (match := _SLACK_PERMALINK.fullmatch(line)) and items:
            items[-1]["url"] = match.group(1)
    if len(items) > _MAX_SLACK_MESSAGES:
        return []
    return [_slack_item(**item) for item in items]


def _readable_slack_code(match: re.Match[str]) -> str:
    target, label = match.group(1), (match.group(2) or "").strip()
    if target.startswith(("@", "#")):
        # Slack leaves the name out for some people and channels.
        return f"{target[0]}{label.lstrip('@#')}" if label else ""
    if target.startswith("!"):
        return label or ("" if "^" in target else f"@{target[1:]}")
    return label or target.removeprefix("mailto:")


def _readable_slack_line(line: str) -> str:
    """The line as Slack shows it, without the codes of mentions, links and emoji."""
    line = _SLACK_CODE.sub(_readable_slack_code, line)
    line = _SLACK_BOLD.sub(r"\1", _SLACK_EMOJI.sub(" ", line))
    return " ".join(html.unescape(line).split())


def _slack_item(
    *, author: str | None, time: str | None, typed: list[str], url: str
) -> dict[str, Any]:
    body = "\n".join(typed).strip()
    readable = (_readable_slack_line(line) for line in typed)
    first_line = _one_line(
        next((line for line in readable if line), ""), max_chars=_SLACK_TITLE_CHARS
    )
    name = _one_line(author or "Slack message", max_chars=_SLACK_TITLE_CHARS)
    return {
        "title": f"{name}: {first_line}" if first_line else name,
        "snippet": None,
        "details": time,
        "text": f"{name}, {time or 'time unknown'}\n{body}",
        "url": url,
    }
