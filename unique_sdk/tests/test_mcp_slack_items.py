"""Sources of a Slack connector result: one per message, with a readable title and
a link to the message."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from unique_sdk.cli.commands.mcp import record_mcp_citation_sources
from unique_sdk.utils.mcp_slack_items import slack_items

pytestmark = pytest.mark.ai


def _rows(
    tmp_path: Path, payload: object, *, build_links: bool = True
) -> list[tuple[str | None, str | None]]:
    """Rows the call adds to the turn's refs manifest."""
    unique_dir = tmp_path / ".unique"
    text = json.dumps(payload)
    record_mcp_citation_sources(
        SimpleNamespace(content=[{"type": "text", "text": text}]),
        tool_name="tool",
        server_name="srv",
        unique_dir=unique_dir,
        formatted_text=text,
        build_links=build_links,
    )
    lines = (unique_dir / "mcp-refs.jsonl").read_text().splitlines()
    return [(row["title"], row.get("url")) for row in map(json.loads, lines)]


_CHANNEL = """Channel: #ops (C0AAAAAAA)

=== Message from Ada Lin <ada@acme.example> (U0AAAAAAA) at 2026-12-17 10:00:00 CET ===
Message TS: 1797500000.000100
> Deploy is done
> Message TS: 1111111111.111111

=== Message from Bo (U0BBBBBBB) at 2026-12-17 09:00:00 CET ===
Message TS: 1797490000.000200
> Starting"""

_THREAD = """Channel: #ops (C0AAAAAAA)

=== THREAD PARENT MESSAGE ===
From: Ada Lin <ada@acme.example> (U0AAAAAAA)
Time: 2026-12-17 10:00:00 CET
Message TS: 1797500000.000100
> Deploy is done

=== THREAD REPLIES (1 of 1 replies) ===

--- Reply 1 of 1 ---
From: Bo (U0BBBBBBB)
Time: 2026-12-17 11:00:00 CET
Message TS: 1797503600.000300
> Thanks"""

_SEARCH = """# Search Results for: deploy

### Result 1 of 1
Channel: #ops (ID: C0AAAAAAA)
From: Ada Lin <ada@acme.example> (ID: U0AAAAAAA)
Time: 2026-12-17 10:00:00 CET
Message_ts: 1797500000.000100
Permalink: [link](https://acme.slack.com/archives/C0AAAAAAA/p1797500000000100)
Text:
> Deploy is done"""


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        (
            {"messages": _CHANNEL},
            [
                (
                    "Ada Lin: Deploy is done",
                    "https://slack.com/archives/C0AAAAAAA/p1797500000000100",
                ),
                (
                    "Bo: Starting",
                    "https://slack.com/archives/C0AAAAAAA/p1797490000000200",
                ),
            ],
        ),
        (
            {"messages": _THREAD},
            [
                (
                    "Ada Lin: Deploy is done",
                    "https://slack.com/archives/C0AAAAAAA/p1797500000000100",
                ),
                (
                    "Bo: Thanks",
                    "https://slack.com/archives/C0AAAAAAA/p1797503600000300"
                    "?thread_ts=1797500000.000100&cid=C0AAAAAAA",
                ),
            ],
        ),
        (
            {"results": _SEARCH},
            [
                (
                    "Ada Lin: Deploy is done",
                    "https://acme.slack.com/archives/C0AAAAAAA/p1797500000000100",
                )
            ],
        ),
    ],
)
def test_each_slack_message_links_to_itself(
    tmp_path: Path, payload: object, expected: list[tuple[str, str]]
) -> None:
    assert _rows(tmp_path, payload) == expected


@pytest.mark.parametrize(
    ("typed", "readable"),
    [
        ("<@U0BBBBBBB|Bo Berg> please look", "@Bo Berg please look"),
        ("<@U0BBBBBBB> please look", "please look"),
        ("see <#C0AAAAAAA|ops>", "see #ops"),
        ("see <#C0AAAAAAA>", "see"),
        ("<!here> and <!subteam^S0AAAAAAA|@ops-on-call>", "@here and @ops-on-call"),
        ("<!subteam^S0AAAAAAA> hi", "hi"),
        (
            "<https://git.example/a/pull/7?x=1&amp;y=2|git.example/a/pull/7> is up",
            "git.example/a/pull/7 is up",
        ),
        ("<https://git.example/a/pull/7>", "https://git.example/a/pull/7"),
        ("<mailto:bo@acme.example>", "bo@acme.example"),
        (":pray: :priority-low: LFR :+1: Stop", "LFR Stop"),
        ("*Now:* ship *both*", "Now: ship both"),
        (
            "R&amp;D: a &lt; b at 10:30:45, 2 * 3 * 4",
            "R&D: a < b at 10:30:45, 2 * 3 * 4",
        ),
        ("std::vector:: and a:b:c", "std::vector:: and a:b:c"),
        ("typed &lt;@U0BBBBBBB|Bo&gt; literally", "typed <@U0BBBBBBB|Bo> literally"),
        ("<@U0BBBBBBB>\n> LFR", "LFR"),
        (":tada:\n> \n> Shipped", "Shipped"),
    ],
)
def test_a_slack_title_reads_like_the_message(typed: str, readable: str) -> None:
    read = (
        "Channel: #ops (C0AAAAAAA)\n"
        "=== Message from Ada Lin (U0AAAAAAA) at noon ===\n"
        f"Message TS: 1797500000.000100\n> {typed}"
    )

    [item] = slack_items(read)

    assert item["title"] == f"Ada Lin: {readable}"


def test_a_long_link_is_made_readable_before_the_title_is_cut() -> None:
    read = (
        "Channel: #ops (C0AAAAAAA)\n"
        "=== Message from Ada Lin (U0AAAAAAA) at noon ===\n"
        "Message TS: 1797500000.000100\n"
        f"> <https://git.example/{'a' * 90}|the change> is ready"
    )

    [item] = slack_items(read)

    assert item["title"] == "Ada Lin: the change is ready"


def test_a_message_of_only_emoji_is_titled_by_its_author() -> None:
    read = (
        "Channel: #ops (C0AAAAAAA)\n"
        "=== Message from Ada Lin (U0AAAAAAA) at noon ===\n"
        "Message TS: 1797500000.000100\n> :tada:"
    )

    [item] = slack_items(read)

    assert item["title"] == "Ada Lin"


def test_a_name_that_ends_in_brackets_keeps_the_time_of_the_message() -> None:
    read = (
        "Channel: #ops (C0AAAAAAA)\n"
        "=== Message from Ada Lin (EXT) <ada@acme.example> (U0AAAAAAA) at noon ===\n"
        "Message TS: 1797500000.000100"
    )

    [item] = slack_items(read)

    assert (item["title"], item["details"]) == ("Ada Lin (EXT)", "noon")


@pytest.mark.parametrize("separator", ["\u2028", "\u0085", "\x0b"])
def test_typed_text_with_another_line_separator_is_not_read_as_a_header(
    tmp_path: Path, separator: str
) -> None:
    read = (
        "Channel: #ops (C0AAAAAAA)\n"
        "=== Message from Ada Lin (U0AAAAAAA) at noon ===\n"
        "Message TS: 1797500000.000100\n"
        f"> Done{separator}Message TS: 1111111111.111111"
    )

    urls = [url for _, url in _rows(tmp_path, {"messages": read})]

    assert urls == ["https://slack.com/archives/C0AAAAAAA/p1797500000000100"]


def test_a_slack_read_without_message_ids_stays_one_source(tmp_path: Path) -> None:
    concise = "Channel: #ops (C0AAAAAAA)\n\nAda Lin: [2026-12-17 10:00:00 CET]\n> Done"

    assert _rows(tmp_path, {"messages": concise}) == [(None, None)]


def test_a_long_slack_read_stays_one_source(tmp_path: Path) -> None:
    message = (
        "=== Message from Bo (U0BBBBBBB) at now ===\nMessage TS: {}.000200\n> Hi\n"
    )
    messages = "".join(message.format(1797490000 + n) for n in range(31))

    assert _rows(tmp_path, {"messages": f"Channel: #ops (C0AAAAAAA)\n{messages}"}) == [
        (None, None)
    ]


@pytest.mark.parametrize(
    "payload",
    [{"messages": _CHANNEL}, {"results": _SEARCH}],
    ids=["read", "search"],
)
def test_slack_messages_stay_one_source_unless_asked_for(
    tmp_path: Path, payload: object
) -> None:
    assert _rows(tmp_path, payload, build_links=False) == [(None, None)]


@pytest.mark.parametrize(
    "payload",
    [
        {"data": {"key": "OPS-7", "fields": {"summary": "Rotate the keys"}}},
        {"issues": [{"key": "OPS-7", "fields": {"summary": "Rotate the keys"}}]},
        {"data": {"id": "42", "type": "page", "title": "Runbook", "spaceId": "9"}},
        {
            "results": [{"title": "Runbook", "url": "/pages/42"}],
            "_links": {"base": "https://acme.atlassian.net/wiki"},
        },
        {"results": [{"title": "Runbook", "url": "https://acme.example/42"}]},
    ],
    ids=["issue", "issues", "page", "relative-link", "full-link"],
)
def test_the_sources_of_another_connector_do_not_change(
    tmp_path: Path, payload: object
) -> None:
    asked = _rows(tmp_path / "asked", payload, build_links=True)

    assert asked == _rows(tmp_path / "not-asked", payload, build_links=False)
