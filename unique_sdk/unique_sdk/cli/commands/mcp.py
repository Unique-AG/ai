"""MCP command: call MCP server tools via the Unique platform."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import unique_sdk
from unique_sdk.cli.commands._citation_manifest import (
    UnsafeRefsLogPathError,
    _append_turn_refs_manifest_entry,
    _locked_turn_refs_manifest,
    _read_turn_refs_manifest,
    _rewrite_turn_refs_manifest,
)
from unique_sdk.cli.formatting import format_mcp_response
from unique_sdk.cli.state import ShellState
from unique_sdk.cli.workspace import manifest_path as workspace_manifest_path
from unique_sdk.cli.workspace import unique_dir as workspace_unique_dir

_LOGGER = logging.getLogger(__name__)

MCP_ERROR_PREFIX = "mcp:"
_FORMATTER_ERROR_PREFIX = "mcp: formatter error"

# Per-turn manifest of MCP tool output text, consumed by the Swappable
# Intelligence runner to ground the hallucination check against MCP-retrieved
# information (UN-21951). Carries *text only* — no source numbers/markers
# (referencing is UN-21285, tracked separately).
_MCP_OUTPUT_LOG_RELATIVE_PATH = Path(".unique") / "mcp-output.jsonl"
# Runaway guard, four times the largest judge window; the runner trims by tokens.
_MCP_TEXT_GUARD_CHARS = 16_000_000
# Bytes of tool text each per-turn manifest may hold, about 16 judge windows.
_MCP_TURN_TEXT_BUDGET_BYTES = 64_000_000

# Per-turn manifest of citable MCP sources, consumed by the runner to stitch
# ``[mcpsourceN]`` markers into ``<sup>N</sup>`` footnotes + reference chips
# (UN-21285). One entry per retrieved item: a short *title* describing what was
# retrieved, plus that item's own http(s) link when the tool result includes
# one. The link is stored on the row and is not copied into the Sources block.
# The runner labels the chip with that title + the MCP tool name; falls back
# to the tool alone when the result carries no recognizable title.
_MCP_REFS_LOG_RELATIVE_PATH = Path(".unique") / "mcp-refs.jsonl"
_MCP_REFS_LOCK_FILENAME = "mcp-refs.lock"
# Persistent per-chat seed for ``[mcpsourceN]`` numbering. The SI runner wipes
# ``mcp-refs.jsonl`` between turns, so manifest-derived numbering restarts at 1
# every turn; this sibling file records the highest source number ever assigned
# in the chat so numbering stays monotonic across turns (UN-23199). Body is
# ``{"maxSourceNumber": <int>}``; the monorepo runner preserves this file across
# its per-turn reset. Absent/unreadable → seed 0 → identical to pre-seed
# behavior (forward/backward compatible).
_MCP_REFS_SEED_FILENAME = "mcp-refs-seed.json"
_MCP_SNIPPET_CHAR_LIMIT = 300

# Keys an MCP tool's JSON result commonly uses for a record's human title.
_TITLE_KEYS = (
    "title",
    "name",
    "displayName",
    "display_name",
    "subject",
    "summary",
    "key",
)

# Preferred keys for a record's own http(s) link, tried before other fields.
# One present but empty means the record has no link.
_URL_KEYS = (
    "url",
    "uri",
    "href",
    "webUrl",
    "web_url",
    "webLink",
    "web_link",
    "outlookWebLink",
    "link",
)

# How deep untitled wrapper objects are searched for lists of titled records.
_MAX_WRAPPER_DEPTH = 4

# Markdown list item: a bullet or numbered title, then an indented http(s) URL.
# A list marker is required so a prose line above an indented link is not a hit.
_MARKDOWN_TITLE_URL = re.compile(
    r"(?m)^(?:[-*]\s+|\d+\.\s+)(.+?)\n[ \t]+(https?://\S+)\s*$"
)

# Keys an MCP tool's JSON result commonly uses for the optional "details" line
# (UN-22310) — e.g. a date and an author such as "10/10/2026 - Jamie Dimon".
# Best-effort: only top-level record keys are inspected for these (nested
# provenance is too tool-specific to generalize). The values themselves may be
# nested one level — a date is read as a top-level string, while an author may
# be a plain string or an object whose name is pulled via `_AUTHOR_NAME_KEYS`
# (e.g. Atlassian's `{"displayName": "..."}`). The line is omitted when neither
# a date nor an author is found.
_DETAILS_DATE_KEYS = (
    "date",
    "updated",
    "updatedAt",
    "updatedDate",
    "lastModified",
    "modified",
    "created",
    "createdAt",
    "createdDate",
    "timestamp",
)
_DETAILS_AUTHOR_KEYS = (
    "author",
    "creator",
    "owner",
    "createdBy",
    "updatedBy",
    "by",
    "sender",
    "from",
)
# Keys to read a human name out of an author value that is itself an object
# (e.g. Atlassian's ``{"displayName": "Jamie Dimon"}``).
_AUTHOR_NAME_KEYS = ("displayName", "name", "fullName", "emailAddress", "email")
_MCP_DETAILS_CHAR_LIMIT = 200

# Canonical ``toolName`` written to both manifests: the **bare advertised tool
# name** (the payload ``name`` the agent passes to ``unique-cli mcp``).
# ``unique-cli mcp`` only runs in skills mode, where the agent invokes a tool by
# its bare advertised name (the SI ``mcp_skill_generator`` renders the example
# payload with that bare name). The SI runner therefore resolves a friendly
# display label by keying its tool-config map on this bare name. The
# ``mcp__<server>__<tool>`` parsing below is a defensive fallback for that
# double-underscore convention and does not fire in skills mode; there
# ``serverName`` is sourced from ``response.mcpServerId`` instead (see
# ``cmd_mcp``).


def _server_name_from_tool(name: str) -> str | None:
    """Best-effort server name for the ``mcp__<server>__<tool>`` convention.

    Defensive only — the bare advertised tool name carries no ``mcp__`` prefix
    in skills mode (the only mode that runs this command), so this returns
    ``None`` there and the caller falls back to ``response.mcpServerId``.
    """
    parts = name.split("__")
    if len(parts) >= 3 and parts[0] == "mcp":
        return parts[1]
    return None


def _snippet(text: str | None) -> str | None:
    if not isinstance(text, str):
        return None
    collapsed = " ".join(text.split())
    return collapsed[:_MCP_SNIPPET_CHAR_LIMIT] or None


def _title_from_json(obj: dict[str, Any]) -> str | None:
    for key in _TITLE_KEYS:
        value = obj.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _first_str_by_keys(obj: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = obj.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _author_display(obj: dict[str, Any]) -> str | None:
    """Read an author name from a record, whether the author value is a plain
    string or a nested object (e.g. ``{"displayName": "..."}``)."""
    for key in _DETAILS_AUTHOR_KEYS:
        value = obj.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            name = _first_str_by_keys(value, _AUTHOR_NAME_KEYS)
            if name:
                return name
    return None


def _details_from_json(obj: dict[str, Any]) -> str | None:
    """Best-effort optional "details" line (UN-22310): a date and/or author
    composed as "<date> - <author>". Returns ``None`` when neither is found."""
    date = _first_str_by_keys(obj, _DETAILS_DATE_KEYS)
    author = _author_display(obj)
    parts = [part for part in (date, author) if part]
    if not parts:
        return None
    return " - ".join(parts)[:_MCP_DETAILS_CHAR_LIMIT]


# Keys under which a JSON object commonly wraps the actual list of retrieved
# records, e.g. Jira's ``{"issues": [...]}`` or a generic ``{"results": [...]}``.
# When a result wraps its records this way, we iterate the list so each record
# becomes its own reference instead of collapsing to one title-less chip.
_CONTAINER_KEYS = (
    "issues",
    "results",
    "items",
    "values",
    "data",
    "hits",
    "records",
    "entries",
    "elements",
    "content",
)

# Subset of ``_CONTAINER_KEYS`` that are also plausible fields of a *single*
# titled record — e.g. a page/document payload ``{"title": ..., "content": [...]}``
# whose ``content`` is the body, not a list of separate results. When one of
# these matches on an object that carries its own top-level title, we keep the
# object as one record rather than splitting it into title-less inner rows.
_AMBIGUOUS_CONTAINER_KEYS = ("data", "content")


def _loads_embedded_json(text: str) -> Any:
    """Parse a JSON value from a tool-result string, tolerating a non-JSON
    preamble.

    Some MCP servers (e.g. Atlassian) prefix the JSON body with a human-readable
    notice like ``[IMPORTANT: ...]\\n{...}``, so a direct ``json.loads`` of the
    whole string fails. Try a direct parse first, then fall back to decoding the
    first JSON object/array that appears. Returns ``None`` when no JSON is found.
    """
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        pass
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char in "{[":
            try:
                value, _ = decoder.raw_decode(text, index)
            except ValueError:
                continue
            return value
    return None


def _records_from_parsed(parsed: Any) -> tuple[list[dict[str, Any]], bool]:
    """Records of a known container key's list, else of every titled list in a wrapper.
    The flag marks wrapper records, which are cited only with a link."""
    if isinstance(parsed, list):
        return [entry for entry in parsed if isinstance(entry, dict)], False
    if isinstance(parsed, dict):
        for key in _CONTAINER_KEYS:
            value = parsed.get(key)
            if isinstance(value, list):
                records = [entry for entry in value if isinstance(entry, dict)]
                if records:
                    # A single titled record must not be split apart by an
                    # incidental ambiguous key (a page body under ``content`` /
                    # ``data``) — keep the object as one record so its title
                    # survives instead of collapsing to a title-less chip.
                    if key in _AMBIGUOUS_CONTAINER_KEYS and _title_from_json(parsed):
                        return [parsed], False
                    return records, False
        if not _is_record(parsed):
            titled = _titled_lists(parsed, depth=0)
            if titled:
                return titled, True
        return [parsed], False
    return [], False


def _is_record(obj: dict[str, Any]) -> bool:
    """A titled object, or one with its own link key, is one record rather than
    a wrapper: a chat message with no subject is not split into its attachments."""
    return bool(_title_from_json(obj)) or any(key in obj for key in _URL_KEYS)


def _titled_lists(wrapper: dict[str, Any], *, depth: int) -> list[dict[str, Any]]:
    """Records of every list holding a titled record, searching wrapper objects
    but not inside a record."""
    records: list[dict[str, Any]] = []
    for value in wrapper.values():
        value = _connection_nodes(value) or value
        if isinstance(value, list):
            entries = [entry for entry in value if isinstance(entry, dict)]
            if any(_title_from_json(entry) for entry in entries):
                records.extend(entries)
        elif (
            isinstance(value, dict)
            and depth < _MAX_WRAPPER_DEPTH
            and not _is_record(value)
        ):
            records.extend(_titled_lists(value, depth=depth + 1))
    return records


def _connection_nodes(value: object) -> list[Any] | None:
    """The ``nodes`` list of a GraphQL-style connection, such as Atlassian's
    ``{"issues": {"nodes": [...], "webUrl": ...}}``, whose own link is the search page."""
    if isinstance(value, dict):
        nodes = value.get("nodes")
        if isinstance(nodes, list):
            return nodes
    return None


def _is_http_url(value: object) -> str | None:
    """Return ``value`` when it is an http(s) URL, else None."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if stripped.startswith("https://") or stripped.startswith("http://"):
        return stripped
    return None


def _url_from_item(obj: dict[str, Any]) -> str | None:
    """First http(s) field on a record. Preferred keys, then any string field,
    unless a preferred key is present but empty: the record then has no link."""
    for key in _URL_KEYS:
        url = _is_http_url(obj.get(key))
        if url:
            return url
    if any(key in obj and obj[key] in ("", None) for key in _URL_KEYS):
        return None
    for value in obj.values():
        url = _is_http_url(value)
        if url:
            return url
    return None


def _with_url(item: dict[str, Any], url: str | None) -> dict[str, Any]:
    if url:
        item["url"] = url
    return item


def _titles_from_json(text: str) -> list[dict[str, Any]]:
    """Best-effort: pull a human title out of a JSON result, e.g. an Atlassian
    page/issue returned as JSON-in-text. Tolerates a non-JSON preamble before
    the JSON body and unwraps a container key (``{"issues": [...]}``) so each
    retrieved record yields its own item. A record from a wrapper's list, or
    titled only by ``display_name``, needs a link. Returns [] when the text
    carries no JSON or no record qualifies.
    """
    parsed = _loads_embedded_json(text)
    if parsed is None:
        return []
    records, needs_link = _records_from_parsed(parsed)
    items: list[dict[str, Any]] = []
    for entry in records:
        title = _title_from_json(entry)
        if not title:
            continue
        url = _url_from_item(entry)
        if not url and (needs_link or _titled_by_display_name_only(entry)):
            continue
        items.append(
            _with_url(
                {
                    "title": title,
                    "snippet": None,
                    "details": _details_from_json(entry),
                    "text": _record_text(entry),
                },
                url,
            )
        )
    return items


def _titled_by_display_name_only(entry: dict[str, Any]) -> bool:
    return _title_from_json({**entry, "display_name": None}) is None


def _titles_from_markdown_list(text: str) -> list[dict[str, Any]]:
    """One item per markdown list entry that pairs a title with an http(s) URL.

    Returns [] when no pair is found.
    """
    if not text.strip():
        return []
    items: list[dict[str, Any]] = []
    for match in _MARKDOWN_TITLE_URL.finditer(text):
        title = match.group(1).strip().lstrip("-* ").strip()
        url = _is_http_url(match.group(2))
        if not title or not url:
            continue
        items.append(
            {
                "title": title,
                "snippet": None,
                "details": None,
                "text": match.group(0).strip(),
                "url": url,
            }
        )
    return items


def _get_by_dotted_path(obj: Any, path: str) -> Any:
    """Walk a dotted path over dicts and lists (numeric segments index lists),
    e.g. ``"issues"``, ``"fields.summary"``, ``"result.items.0.key"``. Returns
    ``None`` when any segment is missing."""
    current = obj
    for segment in path.split("."):
        if isinstance(current, dict):
            current = current.get(segment)
        elif isinstance(current, list) and segment.lstrip("-").isdigit():
            index = int(segment)
            try:
                current = current[index]
            except IndexError:
                return None
        else:
            return None
        if current is None:
            return None
    return current


_TEMPLATE_TOKEN = re.compile(r"\{([^{}]+)\}")


def _render_title_template(template: str, record: dict[str, Any]) -> str | None:
    """Substitute ``{dotted.path}`` tokens from ``record`` into ``template``.
    Missing tokens render empty; returns ``None`` if the result is blank."""

    def _sub(match: re.Match[str]) -> str:
        value = _get_by_dotted_path(record, match.group(1).strip())
        return str(value).strip() if value is not None else ""

    rendered = _TEMPLATE_TOKEN.sub(_sub, template).strip()
    # Collapse artifacts left by empty tokens (e.g. a dangling " — ").
    rendered = rendered.strip(" -—–|:").strip()
    return rendered or None


def _as_content_dict(block: Any) -> dict[str, Any] | None:
    """Normalize an MCP content block to a dict.

    Client libraries often hand back typed objects (``mcp.types.TextContent``)
    with the same fields as the wire dict. Only known attribute names are
    copied so a hostile object cannot inject unexpected keys.
    """
    if isinstance(block, dict):
        return block
    block_type = getattr(block, "type", None)
    if not isinstance(block_type, str) or not block_type.strip():
        return None
    out: dict[str, Any] = {"type": block_type}
    for key in ("text", "name", "description", "uri"):
        value = getattr(block, key, None)
        if value is not None:
            out[key] = value
    return out


def _mapped_records(response: Any, list_path: str | None) -> list[Any]:
    """Locate the records a reference mapping applies to, preferring the
    MCP-native ``structuredContent`` then any JSON-in-text block (preamble
    tolerant). ``list_path`` (dotted) points at the array; when unset the parsed
    value itself is used. List entries may be objects (field/template titles) or
    plain strings (text titles), so both are kept; a single object is wrapped.
    An empty object/list is ignored (not treated as a record) so the caller can
    still fall back to ``titleFromText`` / the generic heuristic — e.g. an empty
    ``structuredContent`` alongside a Markdown doc."""
    sources: list[Any] = []
    structured = getattr(response, "structuredContent", None) or getattr(
        response, "structured_content", None
    )
    if structured is not None:
        sources.append(structured)
    for block in getattr(response, "content", None) or []:
        normalized = _as_content_dict(block)
        if normalized is not None and normalized.get("type") == "text":
            parsed = _loads_embedded_json(normalized.get("text") or "")
            if parsed is not None:
                sources.append(parsed)

    for parsed in sources:
        target = _get_by_dotted_path(parsed, list_path) if list_path else parsed
        target = _connection_nodes(target) or target
        if isinstance(target, list):
            records = [entry for entry in target if isinstance(entry, (dict, str))]
            if records:
                return records
        elif isinstance(target, dict) and target:
            return [target]
    return []


_MCP_TEXT_TITLE_DEFAULT_CHARS = 120


def _leading_title_line(text: str | None, max_chars: int) -> str | None:
    """First non-empty line of ``text`` with leading Markdown heading/list
    markers (``# * - >``) stripped, capped at ``max_chars``. Used to title a
    plain-text document (or a plain-text list item) by its heading. ``None``
    when ``text`` is not a non-empty string."""
    if not isinstance(text, str):
        return None
    for line in text.splitlines():
        stripped = line.strip().lstrip("#*->").strip()
        if stripped:
            return stripped[:max_chars]
    return None


def _first_text_title(response: Any, max_chars: int) -> str | None:
    """Title from the first non-empty line of the first text block — for a
    non-JSON result such as a fetched Markdown document (e.g. ``read_doc``)."""
    for block in getattr(response, "content", None) or []:
        normalized = _as_content_dict(block)
        if normalized is not None and normalized.get("type") == "text":
            title = _leading_title_line(normalized.get("text"), max_chars)
            if title:
                return title
    return None


def _all_text_blocks(response: Any) -> str | None:
    """Concatenation of every text block — the underlying text of a single-item
    result (e.g. a fetched document) recorded as that item's ground truth."""
    texts: list[str] = []
    for block in getattr(response, "content", None) or []:
        normalized = _as_content_dict(block)
        if normalized is None or normalized.get("type") != "text":
            continue
        text = normalized.get("text")
        if isinstance(text, str) and text.strip():
            texts.append(text)
    return "\n\n".join(texts) or None


def _record_text(record: Any) -> str | None:
    """A record's underlying text for citation grounding: the record itself
    when it is a plain string, else the serialized record — which carries the
    titled field plus all metadata the agent may cite."""
    if isinstance(record, str):
        return record or None
    try:
        return json.dumps(record, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return None


def _extract_with_reference_mapping(
    response: Any, mapping: dict[str, Any]
) -> list[dict[str, Any]]:
    """Destructure a result into ``{title, snippet, details}`` items using an
    admin-configured reference mapping. For a list result, one item per record;
    for a non-JSON text result with ``titleFromText`` set, a single item titled
    from the leading text. Returns [] when the mapping locates nothing, so the
    caller can fall back to the generic heuristic."""
    list_path = mapping.get("listPath") or mapping.get("list_path")
    title_path = mapping.get("titlePath") or mapping.get("title_path")
    title_template = mapping.get("titleTemplate") or mapping.get("title_template")
    details_path = mapping.get("detailsPath") or mapping.get("details_path")
    title_from_text = mapping.get("titleFromText") or mapping.get("title_from_text")
    # When titling from text and the list items are objects, this dotted path
    # points at the text field within each item (e.g. ``content``); leave unset
    # when each item is itself a plain string.
    title_text_path = mapping.get("titleTextPath") or mapping.get("title_text_path")
    url_path = mapping.get("urlPath") or mapping.get("url_path")
    try:
        title_max_chars = int(
            mapping.get("titleMaxChars")
            or mapping.get("title_max_chars")
            or _MCP_TEXT_TITLE_DEFAULT_CHARS
        )
    except (TypeError, ValueError):
        title_max_chars = _MCP_TEXT_TITLE_DEFAULT_CHARS

    records = _mapped_records(response, list_path)
    items: list[dict[str, Any]] = []
    for record in records:
        is_dict = isinstance(record, dict)
        if title_from_text:
            # Title from the item's text: the item itself when it's a plain
            # string, else its ``title_text_path`` field.
            if isinstance(record, str):
                text = record
            elif is_dict and title_text_path:
                text = _get_by_dotted_path(record, title_text_path)
            else:
                text = None
            title = _leading_title_line(text, title_max_chars)
        elif title_template and is_dict:
            title = _render_title_template(title_template, record)
        elif title_path and is_dict:
            value = _get_by_dotted_path(record, title_path)
            title = str(value).strip() if isinstance(value, (str, int, float)) else None
        else:
            title = None
        if not title:
            continue
        details = (
            _get_by_dotted_path(record, details_path)
            if details_path and is_dict
            else None
        )
        url = None
        if is_dict:
            if url_path:
                url = _is_http_url(_get_by_dotted_path(record, url_path))
            if not url:
                url = _url_from_item(record)
        items.append(
            _with_url(
                {
                    "title": title,
                    "snippet": None,
                    "details": str(details).strip() if details else None,
                    "text": _record_text(record),
                },
                url,
            )
        )
    if items:
        return items
    # Non-list / non-JSON result (e.g. a fetched Markdown doc): title the single
    # chip from the leading text when the tool opts in via ``titleFromText``.
    # Only when *no* records were located — if list records were found but
    # yielded no usable title, defer to the generic heuristic (e.g. per-issue
    # references) instead of a bogus text-derived chip.
    if not records and title_from_text:
        title = _first_text_title(response, title_max_chars)
        if title:
            return [
                {
                    "title": title,
                    "snippet": None,
                    "details": None,
                    "text": _all_text_blocks(response),
                }
            ]
    return items


def _extract_mcp_citation_items(
    response: Any,
    *,
    tool_name: str,
    server_name: str | None,
    reference_mapping: dict[str, Any] | None = None,
    fallback_text: str | None = None,
) -> list[dict[str, Any]]:
    """Context for what the tool retrieved: ``{title, snippet, text}`` per item.

    An optional admin ``reference_mapping`` is applied first (deterministic
    destructuring of a list result); when it yields nothing we fall back to the
    generic heuristic: MCP ``resource_link`` names (spec-native) or a best-effort
    JSON-title heuristic over text blocks (for tools like Atlassian that return
    JSON-in-text), or a markdown list that pairs a title with an indented
    http(s) URL. Typed content blocks from an MCP client library are
    normalized to dicts first so a list result is not collapsed to one
    title-less chip. An http(s) link on a record is stored on the row and is
    not copied into the Sources block. Falls back to a single title-less item
    (the runner names it after the tool) when the result carries no
    recognizable title.

    ``text`` is the item's underlying retrieved text (the serialized record, a
    fetched document body, or — for the title-less fallback — ``fallback_text``,
    the whole formatted output). The runner grounds the hallucination check for
    each cited ``[mcpsourceN]`` on it. A ``resource_link`` carries no body, so
    its ``text`` is the link description only.
    """
    if reference_mapping:
        mapped = _extract_with_reference_mapping(response, reference_mapping)
        if mapped:
            return mapped

    content = getattr(response, "content", None) or []
    items: list[dict[str, Any]] = []

    for block in content:
        normalized = _as_content_dict(block)
        if normalized is None:
            continue
        if normalized.get("type") == "resource_link":
            name = (normalized.get("name") or "").strip()
            if name:
                items.append(
                    _with_url(
                        {
                            "title": name,
                            "snippet": _snippet(normalized.get("description")),
                            "text": normalized.get("description") or None,
                        },
                        _is_http_url(normalized.get("uri")),
                    )
                )

    if not items:
        for block in content:
            normalized = _as_content_dict(block)
            if normalized is not None and normalized.get("type") == "text":
                items.extend(_titles_from_json(normalized.get("text") or ""))

    if not items:
        for block in content:
            normalized = _as_content_dict(block)
            if normalized is not None and normalized.get("type") == "text":
                items.extend(_titles_from_markdown_list(normalized.get("text") or ""))

    if not items and fallback_text:
        items.extend(_titles_from_json(fallback_text))
        if not items:
            items.extend(_titles_from_markdown_list(fallback_text))

    if not items:
        # No recognizable title — one chip named after the tool itself.
        items.append({"title": None, "snippet": None, "text": fallback_text})

    return items


def _next_mcp_source_number(entries: list[dict[str, Any]]) -> int:
    numbers = [
        entry["sourceNumber"]
        for entry in entries
        if isinstance(entry.get("sourceNumber"), int)
    ]
    return max(numbers, default=0) + 1


def _read_mcp_refs_seed(seed_path: Path) -> int:
    """Read the persisted chat-wide ``maxSourceNumber`` from the seed file.

    Best-effort: returns ``0`` when the file is absent, unreadable, or malformed
    (never raises), so a missing seed reproduces the pre-seed numbering exactly.
    """
    try:
        raw = seed_path.read_text(encoding="utf-8")
        value = json.loads(raw).get("maxSourceNumber")
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    except (OSError, ValueError, TypeError, AttributeError):
        return 0
    return 0


def _write_mcp_refs_seed(seed_path: Path, value: int) -> None:
    """Persist the chat-wide ``maxSourceNumber`` seed (best-effort, never raises).

    Only writes when ``value`` exceeds the currently persisted seed, so numbers
    never regress across turns.

    The temp file is opened with ``O_NOFOLLOW`` so a symlink pre-planted at the
    predictable temp path cannot redirect the write outside the refs directory
    (defense in depth on top of the per-user workspace sandbox). ``os.replace``
    operates on the directory entry and does not follow a symlink at the target.
    ``O_NOFOLLOW`` is POSIX-only; on platforms lacking it (e.g. Windows) it
    degrades to ``0`` via ``getattr`` rather than raising ``AttributeError`` —
    which, being outside the ``OSError`` handler, would otherwise bubble out of
    ``_annotate_mcp_results_for_citations`` after entries were written and blank
    the Sources block.
    """
    try:
        if value <= _read_mcp_refs_seed(seed_path):
            return
        seed_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = seed_path.with_suffix(seed_path.suffix + ".tmp")
        flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(tmp_path, flags, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps({"maxSourceNumber": value}))
        os.replace(tmp_path, seed_path)
    except OSError as exc:
        _LOGGER.warning("mcp: failed to write refs seed: %s", exc)


def _item_dedup_key(tool_name: str, item: dict[str, Any]) -> str:
    """Dedup by title when present (same item = one chip), else by tool + a short
    content hash of the item's text.

    Two distinct title-less fetches through one tool return different bodies, so
    hashing the text keeps them as separate sources instead of collapsing onto
    one number (identical bodies still merge). NOTE: this intentionally weakens
    the search-then-fetch text-upgrade merge for title-less items only — titled
    items still merge by title as before.
    """
    title = item.get("title")
    if isinstance(title, str) and title.strip():
        return f"title:{tool_name}:{title.strip()}"
    text = (item.get("text") or "")[:_MCP_TEXT_GUARD_CHARS]
    text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    return f"tool:{tool_name}:{text_hash}"


def _item_link_key(tool_name: str, item: dict[str, Any]) -> str | None:
    """Title-and-link key of a linked titled item, or None."""
    title = item.get("title")
    url = item.get("url")
    if isinstance(title, str) and title.strip() and isinstance(url, str) and url:
        return f"link:{tool_name}:{title.strip()}:{url}"
    return None


def _dedup_source_number(
    *,
    key: str,
    link_key: str | None,
    numbers_by_key: dict[str, int],
    entries_by_number: dict[int, dict[str, Any]],
) -> int | None:
    """Source number an item merges onto: same title and link, or same title when
    either side has no link."""
    if link_key is not None and link_key in numbers_by_key:
        return numbers_by_key[link_key]
    number = numbers_by_key.get(key)
    if number is None or link_key is None:
        return number
    stored_url = entries_by_number.get(number, {}).get("url")
    return None if stored_url else number


def _ref_text(item: dict[str, Any]) -> str | None:
    """The item's underlying text for the manifest, up to the runaway guard."""
    text = item.get("text")
    if not isinstance(text, str) or not text:
        return None
    return text[:_MCP_TEXT_GUARD_CHARS]


def _utf8_size(text: str) -> int:
    return len(text.encode("utf-8", errors="surrogatepass"))


def _within_bytes(text: str, room: int) -> str:
    """Longest prefix of ``text`` that fits ``room`` UTF-8 bytes."""
    if room <= 0:
        return ""
    encoded = text.encode("utf-8", errors="surrogatepass")
    if len(encoded) <= room:
        return text
    return encoded[:room].decode("utf-8", errors="ignore")


def _annotate_mcp_results_for_citations(
    response: Any,
    *,
    tool_name: str,
    server_name: str | None,
    refs_log_path: Path | None = None,
    reference_mapping: dict[str, Any] | None = None,
    fallback_text: str | None = None,
) -> list[tuple[int, dict[str, Any]]]:
    """Assign per-turn ``[mcpsourceN]`` numbers to each retrieved item and append
    the refs manifest. Returns ``[(sourceNumber, item)]`` for the Sources block.

    Titled items dedup across the turn by title and link (same item keeps one
    number), or by title alone when either side has no link. A title-less item
    dedups by tool plus a content hash of its (capped) text, so two distinct
    title-less results through one tool get distinct numbers while identical
    bodies still merge (this weakens the search-then-fetch text-upgrade merge for
    title-less items only). Best-effort — returns ``[]`` on any failure
    (the tool result is unaffected; only the citation Sources block is skipped).
    """
    refs_log_path = refs_log_path or workspace_manifest_path(
        _MCP_REFS_LOG_RELATIVE_PATH
    )
    annotated: list[tuple[int, dict[str, Any]]] = []
    try:
        items = _extract_mcp_citation_items(
            response,
            tool_name=tool_name,
            server_name=server_name,
            reference_mapping=reference_mapping,
            fallback_text=fallback_text,
        )
        with _locked_turn_refs_manifest(
            refs_log_path, lock_filename=_MCP_REFS_LOCK_FILENAME
        ):
            entries = _read_turn_refs_manifest(refs_log_path)
            # Chat-wide monotonic seed: the runner wipes ``mcp-refs.jsonl``
            # between turns, so manifest-derived numbering restarts at 1 each
            # turn. The seed file (preserved across the runner's per-turn reset)
            # records the highest number ever assigned in the chat so a fresh
            # number exceeds both the current manifest max AND the chat-wide max.
            seed_path = refs_log_path.parent / _MCP_REFS_SEED_FILENAME
            seed = _read_mcp_refs_seed(seed_path)
            highest_assigned = seed
            numbers_by_key: dict[str, int] = {}
            for entry in entries:
                if isinstance(entry.get("sourceNumber"), int):
                    stored_key = entry.get("dedupKey")
                    stored_tool = entry.get("toolName") or tool_name
                    if not isinstance(stored_key, str):
                        stored_key = _item_dedup_key(stored_tool, entry)
                    numbers_by_key.setdefault(stored_key, entry["sourceNumber"])
                    stored_link_key = _item_link_key(stored_tool, entry)
                    if stored_link_key is not None:
                        numbers_by_key[stored_link_key] = entry["sourceNumber"]
            entries_by_number = {
                entry["sourceNumber"]: entry
                for entry in entries
                if isinstance(entry.get("sourceNumber"), int)
            }
            needs_rewrite = False
            text_room = _MCP_TURN_TEXT_BUDGET_BYTES - sum(
                _utf8_size(entry["text"])
                for entry in entries
                if isinstance(entry.get("text"), str)
            )
            for item in items:
                key = _item_dedup_key(tool_name, item)
                link_key = _item_link_key(tool_name, item)
                source_number = _dedup_source_number(
                    key=key,
                    link_key=link_key,
                    numbers_by_key=numbers_by_key,
                    entries_by_number=entries_by_number,
                )
                if source_number is None:
                    source_number = max(_next_mcp_source_number(entries), seed + 1)
                    full_text = _ref_text(item) or ""
                    entry_text = _within_bytes(full_text, text_room)
                    text_room -= _utf8_size(entry_text)
                    manifest_entry = {
                        "sourceNumber": source_number,
                        "toolName": tool_name,
                        "serverName": server_name,
                        "title": item.get("title"),
                        "snippet": item.get("snippet"),
                        "details": item.get("details"),
                        "text": entry_text or None,
                    }
                    # Budget-cut text no longer hashes to the key, so it is kept.
                    if entry_text != full_text:
                        manifest_entry["dedupKey"] = key
                    item_url = item.get("url")
                    if isinstance(item_url, str) and item_url:
                        manifest_entry["url"] = item_url
                    try:
                        _append_turn_refs_manifest_entry(refs_log_path, manifest_entry)
                    except (UnsafeRefsLogPathError, OSError) as exc:
                        _LOGGER.warning(
                            "mcp: failed to append refs manifest entry: %s", exc
                        )
                        break
                    numbers_by_key.setdefault(key, source_number)
                    if link_key is not None:
                        numbers_by_key[link_key] = source_number
                    entries.append(manifest_entry)
                    entries_by_number[source_number] = manifest_entry
                    highest_assigned = max(highest_assigned, source_number)
                else:
                    # Deduped: a prior call already claimed this source number.
                    # Backfill ``details`` the first call may have lacked (the
                    # runner reads one entry per source number, so enriching it
                    # in place is sufficient) — only when newly extracted.
                    stored = entries_by_number.get(source_number)
                    new_details = item.get("details")
                    if stored is not None and new_details and not stored.get("details"):
                        stored["details"] = new_details
                        needs_rewrite = True
                    new_url = item.get("url")
                    if stored is not None and new_url and not stored.get("url"):
                        stored["url"] = new_url
                        needs_rewrite = True
                        if link_key is not None:
                            numbers_by_key[link_key] = source_number
                    # ``text`` upgrades to the longer capture: the common turn
                    # is a search (small per-record JSON) followed by a full
                    # fetch of the same titled item — the later, richer text is
                    # the better ground truth for the hallucination check.
                    new_text = _ref_text(item)
                    if stored is not None and new_text:
                        stored_text = stored.get("text")
                        stored_len = (
                            len(stored_text) if isinstance(stored_text, str) else 0
                        )
                        growth = _utf8_size(new_text) - (
                            _utf8_size(stored_text)
                            if isinstance(stored_text, str)
                            else 0
                        )
                        if len(new_text) > stored_len and growth <= text_room:
                            text_room -= growth
                            stored["text"] = new_text
                            needs_rewrite = True
                annotated.append((source_number, item))
            if needs_rewrite:
                try:
                    _rewrite_turn_refs_manifest(refs_log_path, entries)
                except (UnsafeRefsLogPathError, OSError) as exc:
                    _LOGGER.warning(
                        "mcp: failed to backfill refs manifest enrichment: %s", exc
                    )
            # Persist the chat-wide max so next turn's numbering continues above
            # it even after the runner wipes ``mcp-refs.jsonl``.
            if highest_assigned > seed:
                _write_mcp_refs_seed(seed_path, highest_assigned)
    except (UnsafeRefsLogPathError, OSError) as exc:
        _LOGGER.warning("mcp: failed to append refs manifest: %s", exc)
        return []
    except Exception as exc:  # noqa: BLE001 — never break the tool call
        _LOGGER.warning("mcp: failed to extract citations: %s", exc)
        return []
    return annotated


@dataclass(frozen=True)
class McpCitationSource:
    """One ``[mcpsourceN]`` line of a Sources block: the number and the label after it."""

    number: int
    label: str


@dataclass(frozen=True)
class McpCitationSources:
    """The Sources block ``record_mcp_citations`` returns, and the source each line names."""

    block: str
    entries: tuple[McpCitationSource, ...]


def _citation_sources_block(sources: tuple[McpCitationSource, ...]) -> str:
    """Tell the agent which marker to cite each retrieved item with.

    Rendered *before* the tool output (leading block, not a trailing footer):
    the agent harness spills oversized tool results to a file wholesale, and a
    partial or programmatic read of that file only reliably sees the head — a
    trailing marker list would be exactly what such reads miss.
    """
    if not sources:
        return ""
    lines = [
        "Sources — MANDATORY: every fact you take from this result MUST be "
        "cited inline with its [mcpsourceN] marker from this list, or it "
        "will not be referenced in the answer:",
    ]
    lines.extend(f"  [mcpsource{source.number}] {source.label}" for source in sources)
    return "\n".join(lines)


def _citation_label(item: dict[str, Any], *, tool_name: str) -> str:
    """Name the ``tool_name`` beside the marker, a stronger anchor than a bare integer:
    ``{title} — {tool_name}``, or ``{tool_name}`` for an item without a title."""
    title = item.get("title")
    if isinstance(title, str) and title.strip():
        return f"{title.strip()} — {tool_name}"
    return tool_name


def _append_mcp_output_manifest(
    name: str,
    text: str,
    *,
    server_name: str | None = None,
    output_path: Path | None = None,
) -> None:
    """Best-effort append of one MCP tool result to the per-turn manifest.

    Never raises: a manifest failure must not change what the agent sees as
    the tool result. The groundedness check simply does not fire for this
    call when the write fails.

    ``output_path`` is the full path of the ``mcp-output.jsonl`` manifest. It
    defaults to ``<workspace root>/.unique/mcp-output.jsonl``; callers outside
    the workspace (e.g. the in-process tools-mode proxy) pass it explicitly.
    """
    try:
        refs_log_path = output_path or workspace_manifest_path(
            _MCP_OUTPUT_LOG_RELATIVE_PATH
        )
        recorded = refs_log_path.stat().st_size if refs_log_path.is_file() else 0
        text = _within_bytes(
            text[:_MCP_TEXT_GUARD_CHARS], _MCP_TURN_TEXT_BUDGET_BYTES - recorded
        )
        if not text:
            _LOGGER.warning("mcp: turn output budget spent, row skipped")
            return
        _append_turn_refs_manifest_entry(
            refs_log_path,
            {
                "toolName": name,
                "serverName": server_name,
                "text": text,
            },
        )
    except (UnsafeRefsLogPathError, OSError) as exc:
        _LOGGER.warning("mcp: failed to append output manifest: %s", exc)


def record_mcp_citations(
    response: Any,
    *,
    tool_name: str,
    server_name: str | None,
    unique_dir: Path,
    formatted_text: str,
    reference_mapping: dict[str, Any] | None = None,
) -> str:
    """Write both per-turn MCP manifests under ``unique_dir`` and return the
    ``[mcpsourceN]`` citation Sources block for the agent.

    Callers must place the block *before* the tool output (leading block, not
    a trailing footer) so the markers survive harness-side spilling/truncation
    of large results (UN-22309). Shared by the ``unique-cli mcp`` skills flow
    (``cmd_mcp``) and the in-process tools-mode proxy in assistants-core, so
    both write identical manifests and blocks. ``unique_dir`` is the workspace
    ``.unique`` directory (its filenames are joined directly here — do not
    pass the workspace root).

    - ``response`` is the raw ``unique_sdk.MCP`` result, used for citation
      extraction (titles from ``resource_link`` names / JSON bodies).
    - ``formatted_text`` is the source text the model actually saw for this
      tool result, recorded as the hallucination groundedness context. It also
      serves as the per-item ``text`` of the title-less fallback chip, so a
      cited ``[mcpsourceN]`` without extractable records still grounds on the
      whole output.

    Best-effort and never raises: the underlying manifest writers swallow their
    own errors, and ``_annotate_mcp_results_for_citations`` owns the per-turn
    file lock — this function must stay lock-free to avoid a same-process flock
    self-deadlock.
    """
    return record_mcp_citation_sources(
        response,
        tool_name=tool_name,
        server_name=server_name,
        unique_dir=unique_dir,
        formatted_text=formatted_text,
        reference_mapping=reference_mapping,
    ).block


def record_mcp_citation_sources(
    response: Any,
    *,
    tool_name: str,
    server_name: str | None,
    unique_dir: Path,
    formatted_text: str,
    reference_mapping: dict[str, Any] | None = None,
) -> McpCitationSources:
    """Write both per-turn MCP manifests under the ``.unique`` directory ``unique_dir``, as ``record_mcp_citations``
    does by calling this, and return the Sources block with the number and label of each source it lists, in order."""
    _append_mcp_output_manifest(
        tool_name,
        formatted_text,
        server_name=server_name,
        output_path=unique_dir / _MCP_OUTPUT_LOG_RELATIVE_PATH.name,
    )
    annotated = _annotate_mcp_results_for_citations(
        response,
        tool_name=tool_name,
        server_name=server_name,
        refs_log_path=unique_dir / _MCP_REFS_LOG_RELATIVE_PATH.name,
        reference_mapping=reference_mapping,
        fallback_text=formatted_text,
    )
    sources = tuple(
        McpCitationSource(number, _citation_label(item, tool_name=tool_name))
        for number, item in annotated
    )
    return McpCitationSources(block=_citation_sources_block(sources), entries=sources)


def _read_payload(
    payload: str | None,
    file: str | None,
    stdin: bool,
) -> str:
    """Resolve the JSON payload from one of the three input sources."""
    sources = sum([payload is not None, file is not None, stdin])
    if sources == 0:
        raise ValueError(
            "No payload provided. Pass a JSON string, use --file, or --stdin."
        )
    if sources > 1:
        raise ValueError(
            "Ambiguous input: provide exactly one of PAYLOAD, --file, or --stdin."
        )

    if stdin:
        return sys.stdin.read()
    if file is not None:
        return Path(file).read_text(encoding="utf-8")
    assert payload is not None
    return payload


def _parse_and_validate(raw: str) -> tuple[str, dict[str, Any]]:
    """Parse JSON and validate the required ``name`` and ``arguments`` fields."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("Payload must be a JSON object.")

    if "name" not in data:
        raise ValueError('Missing required field "name" in JSON payload.')

    name: str = data["name"]
    arguments: dict[str, Any] = data.get("arguments", {})

    if not isinstance(arguments, dict):
        raise ValueError('"arguments" must be a JSON object.')

    return name, arguments


class McpCommandResult(str):
    """Text returned by ``cmd_mcp``, with whether that call failed.

    Subclasses ``str`` so callers can print and search the text. ``failed``
    is set when the process should exit 1: a payload error, any
    ``UniqueError``, or a tool result with ``isError`` set.
    """

    failed: bool

    def __new__(cls, text: str, *, failed: bool) -> McpCommandResult:
        result = str.__new__(cls, text)
        result.failed = failed
        return result


def _response_is_error(response: Any) -> bool:
    """Return whether the tool result itself is marked ``isError``.

    Args:
        response (Any): Raw MCP tool response.

    Returns:
        bool: True when ``isError`` is set. False when it is absent, false,
        or unreadable, so a formatter failure on a successful result still
        exits 0.
    """
    try:
        return bool(getattr(response, "isError", False))
    except Exception:
        return False


def is_error_output(output: str) -> bool:
    """Return whether an MCP command result should exit non-zero.

    Args:
        output (str): Text returned by ``cmd_mcp``.

    Returns:
        bool: True for payload errors, SDK errors, and ``isError`` tool
        results. False when the call succeeded, including when formatting
        that successful result failed and the fallback text was returned.
    """
    failed = getattr(output, "failed", None)
    if isinstance(failed, bool):
        return failed
    if output.startswith(_FORMATTER_ERROR_PREFIX):
        return False
    return output.startswith(MCP_ERROR_PREFIX)


def cmd_mcp(
    state: ShellState,
    chat_id: str,
    message_id: str,
    payload: str | None = None,
    file: str | None = None,
    stdin: bool = False,
) -> McpCommandResult:
    """Call an MCP tool with a JSON payload containing name and arguments.

    Args:
        state (ShellState): CLI session holding the user and company ids.
        chat_id (str): Chat the tool call is attributed to.
        message_id (str): Message the tool call is attributed to.
        payload (str | None): Inline JSON payload.
        file (str | None): Path to a JSON payload file.
        stdin (bool): Read the JSON payload from stdin.

    Returns:
        McpCommandResult: Formatted tool output, or an ``mcp:`` error line.
        ``failed`` is true when the call itself failed.
    """
    try:
        raw = _read_payload(payload, file, stdin)
        name, arguments = _parse_and_validate(raw)

        response = unique_sdk.MCP.call_tool(
            user_id=state.config.user_id,
            company_id=state.config.company_id,
            name=name,
            chatId=chat_id,
            messageId=message_id,
            arguments=arguments,
        )

    except (ValueError, OSError, unique_sdk.UniqueError) as e:
        return McpCommandResult(f"{MCP_ERROR_PREFIX} {e}", failed=True)

    try:
        formatted = format_mcp_response(response, tool_name=name)
    except Exception as fmt_exc:
        try:
            fallback = json.dumps(dict(response), indent=2, default=str)
        except Exception:
            fallback = repr(response)
        formatted = f"{_FORMATTER_ERROR_PREFIX} ({fmt_exc}); raw response:\n{fallback}"
    call_failed = _response_is_error(response)

    server_name = _server_name_from_tool(name) or getattr(response, "mcpServerId", None)
    sources_block = record_mcp_citations(
        response,
        tool_name=name,
        server_name=server_name,
        unique_dir=workspace_unique_dir(),
        formatted_text=formatted,
        reference_mapping=state.mcp_tool_reference_mappings.get(name),
    )
    # Sources block FIRST: large outputs get spilled/truncated tail-first by
    # the agent harness, and a trailing block is what partial reads miss.
    if sources_block:
        formatted = sources_block + "\n\n" + formatted
    return McpCommandResult(formatted, failed=call_failed)
