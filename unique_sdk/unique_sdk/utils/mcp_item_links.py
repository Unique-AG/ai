"""Links to records whose connector result names the record but gives no link:
Jira issues, Confluence content and Slack messages."""

from __future__ import annotations

import html
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import urlsplit

_ATLASSIAN_HOST = re.compile(r"[a-z0-9-]+\.atlassian\.net")
_ISSUE_KEY = re.compile(r"[A-Z][A-Z0-9_]+-\d+")
_CONTENT_ID = re.compile(r"\d+")
_CONFLUENCE_CONTENT_TYPES = ("page", "blogpost")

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
_TITLE_CHARS = 200
# A longer read stays one source, so the Sources block does not outgrow the result.
_MAX_SLACK_MESSAGES = 30


def _one_line(text: str, *, max_chars: int) -> str:
    line = " ".join(text.split())
    return line if len(line) <= max_chars else line[:max_chars].rstrip() + "…"


def _atlassian_site(url: object) -> str | None:
    """``https://<site>.atlassian.net`` of a URL on that host, else None."""
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url.strip())
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    if parts.scheme != "https" or not _ATLASSIAN_HOST.fullmatch(host):
        return None
    return f"https://{host}"


def atlassian_sites_in(parsed: Any) -> dict[str, str]:
    """Site address by cloud id, from the result that lists the reachable sites:
    ``[{"cloudId", "url"}]``, also under ``resources`` or ``data.resources``."""
    if isinstance(parsed, dict):
        data = parsed.get("data")
        parsed = (data if isinstance(data, dict) else parsed).get("resources")
    if not isinstance(parsed, list):
        return {}
    sites: dict[str, str] = {}
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        cloud_id = entry.get("cloudId")
        site = _atlassian_site(entry.get("url"))
        if isinstance(cloud_id, str) and site:
            sites.setdefault(cloud_id, site)
    return sites


def atlassian_site_for_call(
    arguments: Mapping[str, Any] | None, *, sites: Mapping[str, str]
) -> str | None:
    """The site a call read from: the one its ``cloudId`` names, by id or by
    address. Without the argument, the only known site; None when unclear."""
    cloud_id = (arguments or {}).get("cloudId")
    if isinstance(cloud_id, str) and cloud_id.strip():
        cloud_id = cloud_id.strip()
        named = cloud_id if "://" in cloud_id else f"https://{cloud_id}"
        return _atlassian_site(sites.get(cloud_id)) or _atlassian_site(named)
    known = {site for site in map(_atlassian_site, sites.values()) if site}
    return known.pop() if len(known) == 1 else None


def atlassian_item(record: Any, *, site: str | None) -> tuple[str, str] | None:
    """Title and browser link of a Jira issue or a Confluence page, else None."""
    if not isinstance(record, dict):
        return None
    fields = record.get("fields")
    key = record.get("key")
    if isinstance(fields, dict) and isinstance(key, str) and _ISSUE_KEY.fullmatch(key):
        site = _atlassian_site(record.get("self")) or site
        if not site:
            return None
        summary = fields.get("summary")
        summary = (
            _one_line(summary, max_chars=_TITLE_CHARS)
            if isinstance(summary, str)
            else ""
        )
        title = f"{key} — {summary}" if summary else key
        return title, f"{site}/browse/{key}"
    title = record.get("title")
    content_id = record.get("id")
    if (
        site
        and record.get("type") in _CONFLUENCE_CONTENT_TYPES
        and "spaceId" in record
        and isinstance(title, str)
        and title.strip()
        and isinstance(content_id, str)
        and _CONTENT_ID.fullmatch(content_id)
    ):
        link = f"{site}/wiki/pages/viewpage.action?pageId={content_id}"
        return _one_line(title, max_chars=_TITLE_CHARS), link
    return None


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
